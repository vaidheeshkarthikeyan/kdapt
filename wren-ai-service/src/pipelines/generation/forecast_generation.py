"""
ForecastGeneration pipeline.

Takes tabular time-series data (already executed via the sql_executor pipeline)
and calls the darts-prediction FastAPI container to produce a probabilistic
forecast plus an HTML fan chart.

No LLM in this pipeline — pure orchestration over an external HTTP service.
"""

from __future__ import annotations

import logging
import sys
from typing import Any, Dict, List, Optional

import aiohttp
import pandas as pd
from hamilton import base
from hamilton.async_driver import AsyncDriver
from langfuse.decorators import observe

from src.core.pipeline import BasicPipeline

logger = logging.getLogger("wren-ai-service")


# Pandas frequency string → period truncation rule.
#
# darts re-indexes the input series to the requested frequency; if the
# input has multiple rows per period (e.g. one row per transaction within
# the same month for a "monthly" forecast), the reindex blows up with
# "cannot reindex on an axis with duplicate labels". We pre-bucket the
# date column to the frequency boundary so each period appears once,
# summing the target value within each bucket.
#
# Aliases pandas understands: D, W, W-MON, MS, QS, AS / YS, H. Defaults
# to day-truncation for anything unrecognised.
def _truncate_to_frequency_period(dt: pd.Timestamp, frequency: str) -> str:
    f = (frequency or "").upper()
    if f.startswith("H"):
        return dt.strftime("%Y-%m-%d %H:00:00")
    if f.startswith("W"):
        # Week starting Monday (pandas' default).
        start = dt - pd.Timedelta(days=int(dt.weekday()))
        return start.strftime("%Y-%m-%d")
    if f.startswith("MS") or f == "M":
        return dt.strftime("%Y-%m-01")
    if f.startswith("QS") or f == "Q":
        q_start_month = ((dt.month - 1) // 3) * 3 + 1
        return f"{dt.year:04d}-{q_start_month:02d}-01"
    if f.startswith("AS") or f.startswith("YS") or f in ("A", "Y"):
        return f"{dt.year:04d}-01-01"
    # D and unknown — group at the day level.
    return dt.strftime("%Y-%m-%d")


def _shape_timeseries(
    data: Dict[str, Any],
    date_column: str,
    target_column: str,
    frequency: str = "D",
) -> List[Dict[str, Any]]:
    """
    Convert sql_executor output ({columns: [...], data: [[...], ...]}) into
    the [{date, value}, ...] shape the darts-prediction API expects.

    Each input row is bucketed to the requested forecast frequency
    (month-start for MS, week-start for W, day for D, etc.) and the
    target column is SUMMED within each bucket. This serves two
    purposes:
      1. darts' TimeSeries.from_dataframe requires a unique index at
         the chosen frequency. Without bucketing, a query that returns
         multiple rows per period (one row per transaction within the
         same month for an "MS" forecast) fails with "cannot reindex
         on an axis with duplicate labels".
      2. Source SQL is unpredictable — sometimes already aggregated,
         sometimes raw transactions. Pre-bucketing here means the
         forecast pipeline tolerates either input shape.

    SUM is correct for additive metrics (revenue, units, counts) — the
    common case. For rates/averages aggregate in the SQL (AVG ... GROUP
    BY date_trunc(...)) before hitting the forecast endpoint.
    """
    if not data:
        return []

    columns = data.get("columns") or []
    rows = data.get("data") or []

    if not columns or not rows:
        return []

    col_names = [c["name"] if isinstance(c, dict) else c for c in columns]
    try:
        date_idx = col_names.index(date_column)
        target_idx = col_names.index(target_column)
    except ValueError as exc:
        raise ValueError(
            f"date_column='{date_column}' or target_column='{target_column}' "
            f"not found in result columns {col_names}"
        ) from exc

    # First pass: parse each row, truncate the date to the forecast
    # frequency boundary, and accumulate (bucket, value) pairs.
    pairs: List[tuple[str, float]] = []
    parse_failures = 0
    for row in rows:
        if row is None or len(row) <= max(date_idx, target_idx):
            continue
        raw_val = row[target_idx]
        if raw_val is None:
            continue
        raw_date = row[date_idx]
        if raw_date is None:
            continue
        try:
            value = float(raw_val)
        except (TypeError, ValueError):
            continue
        try:
            ts = pd.to_datetime(raw_date, errors="raise")
        except (ValueError, TypeError):
            parse_failures += 1
            continue
        if pd.isna(ts):
            parse_failures += 1
            continue
        bucket = _truncate_to_frequency_period(ts, frequency)
        pairs.append((bucket, value))

    if parse_failures > 0:
        logger.warning(
            "_shape_timeseries: %d input rows had unparseable dates and were skipped",
            parse_failures,
        )

    if not pairs:
        return []

    # Second pass: sum within each frequency bucket. Use a sorted dict
    # by parsing the bucket keys back to timestamps so downstream darts
    # sees the series in chronological order.
    aggregated: Dict[str, float] = {}
    collapsed_count = 0
    for d, v in pairs:
        if d in aggregated:
            collapsed_count += 1
        aggregated[d] = aggregated.get(d, 0.0) + v

    sorted_buckets = sorted(
        aggregated.keys(),
        key=lambda s: pd.to_datetime(s, errors="coerce"),
    )

    if collapsed_count > 0:
        logger.info(
            "_shape_timeseries: bucketed %d input rows into %d %s periods "
            "(SUM aggregation; %d duplicates collapsed within periods). "
            "If your target column is a rate/average rather than an additive "
            "measure, aggregate in the SQL instead.",
            len(pairs),
            len(aggregated),
            frequency,
            collapsed_count,
        )

    return [{"date": d, "value": aggregated[d]} for d in sorted_buckets]


## Start of Pipeline
@observe(capture_input=False)
async def prepare_payload(
    data: Dict[str, Any],
    date_column: str,
    target_column: str,
    periods: int,
    frequency: str,
    models: List[str],
    train_split: float,
    num_samples: int,
    title: str,
) -> Dict[str, Any]:
    series = _shape_timeseries(data, date_column, target_column, frequency)
    return {
        "data": series,
        "periods": periods,
        "frequency": frequency,
        "models": models,
        "train_split": train_split,
        "num_samples": num_samples,
        "title": title,
    }


@observe(capture_input=False)
async def call_darts(
    prepare_payload: Dict[str, Any],
    darts_endpoint: str,
    timeout: float,
) -> Dict[str, Any]:
    if not prepare_payload["data"]:
        return {
            "status": "failed",
            "error": "No valid time-series points found in the query result.",
            "plotly_html": None,
            "results": None,
        }

    url = f"{darts_endpoint.rstrip('/')}/forecast"
    client_timeout = aiohttp.ClientTimeout(total=timeout)
    try:
        async with aiohttp.ClientSession(timeout=client_timeout) as session:
            async with session.post(url, json=prepare_payload) as resp:
                if resp.status >= 400:
                    body = await resp.text()
                    logger.error(
                        "darts-prediction returned %s: %s", resp.status, body
                    )
                    return {
                        "status": "failed",
                        "error": f"darts-prediction HTTP {resp.status}: {body}",
                        "plotly_html": None,
                        "results": None,
                    }
                return await resp.json()
    except aiohttp.ClientError as exc:
        logger.exception("darts-prediction call failed")
        return {
            "status": "failed",
            "error": f"darts-prediction unreachable: {exc}",
            "plotly_html": None,
            "results": None,
        }
    except Exception as exc:
        logger.exception("darts-prediction call raised")
        return {
            "status": "failed",
            "error": f"darts-prediction error: {exc}",
            "plotly_html": None,
            "results": None,
        }


@observe(capture_input=False)
async def post_process(call_darts: Dict[str, Any]) -> Dict[str, Any]:
    return {"results": call_darts}


## End of Pipeline


class ForecastGeneration(BasicPipeline):
    """Orchestration-only pipeline that calls the darts-prediction container."""

    def __init__(
        self,
        darts_endpoint: str = "http://darts-prediction:8100",
        timeout: float = 180.0,
        **kwargs,
    ):
        self._darts_endpoint = darts_endpoint
        self._timeout = timeout
        self._components: Dict[str, Any] = {}
        super().__init__(
            AsyncDriver({}, sys.modules[__name__], result_builder=base.DictResult())
        )

    @observe(name="Forecast Generation")
    async def run(
        self,
        data: Dict[str, Any],
        date_column: str,
        target_column: str,
        periods: int = 12,
        frequency: str = "MS",
        models: Optional[List[str]] = None,
        train_split: float = 0.85,
        num_samples: int = 200,
        title: str = "Forecast",
    ) -> dict:
        logger.info("Forecast Generation pipeline is running...")
        return await self._pipe.execute(
            ["post_process"],
            inputs={
                "data": data,
                "date_column": date_column,
                "target_column": target_column,
                "periods": periods,
                "frequency": frequency,
                "models": models or ["exponential_smoothing", "arima", "prophet"],
                "train_split": train_split,
                "num_samples": num_samples,
                "title": title,
                "darts_endpoint": self._darts_endpoint,
                "timeout": self._timeout,
            },
        )
