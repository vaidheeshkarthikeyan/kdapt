"""
FastAPI wrapper around the darts-prediction-library.

Exposes a single POST /forecast endpoint that accepts a time series and
returns a probabilistic forecast, a Plotly HTML fan chart, and the full
results payload. Used by wren-ai-service's ForecastService.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from predictor.darts_predictor import DartsPredictor
from predictor.fan_chart import create_fan_chart_plotly

logging.basicConfig(
    level=os.getenv("DARTS_LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("darts-prediction")

app = FastAPI(
    title="darts-prediction",
    description="Probabilistic time-series forecasting service backed by Unit8 Darts.",
    version="0.1.0",
)


class DataPoint(BaseModel):
    date: str
    value: float


class ForecastRequest(BaseModel):
    data: List[DataPoint] = Field(..., min_length=6)
    periods: int = Field(12, ge=1, le=120)
    frequency: str = Field("MS", description="Pandas/darts freq alias, e.g. 'MS', 'D', 'W'.")
    models: List[str] = Field(
        default_factory=lambda: ["exponential_smoothing", "arima", "prophet"]
    )
    train_split: float = Field(0.85, gt=0.0, lt=1.0)
    num_samples: int = Field(200, ge=10, le=2000)
    title: str = Field("Forecast")


class ForecastResponse(BaseModel):
    status: str
    plotly_html: Optional[str] = None
    results: Optional[Dict[str, Any]] = None
    execution_time_ms: float
    error: Optional[str] = None


class DetectRequest(BaseModel):
    data: List[DataPoint] = Field(..., min_length=2)


class DetectResponse(BaseModel):
    frequency: str
    frequency_label: str
    suggested_periods: int
    n_points: int
    recommended_models: List[str]
    warning: Optional[str] = None


def _detect_frequency(dates: List[str]):
    """
    Analyse a list of date strings and return the most likely pandas frequency alias.
    Returns (frequency_alias, label, median_gap_days).
    """
    parsed = sorted(pd.to_datetime(dates, errors="coerce").dropna())
    if len(parsed) < 2:
        return "MS", "Monthly", None

    gaps = [(parsed[i + 1] - parsed[i]).days for i in range(len(parsed) - 1)]
    median_gap = float(pd.Series(gaps).median())

    if median_gap <= 1.5:
        return "D", "Daily", median_gap
    elif median_gap <= 9:
        return "W", "Weekly", median_gap
    elif median_gap <= 35:
        return "MS", "Monthly", median_gap
    elif median_gap <= 100:
        return "QS", "Quarterly", median_gap
    else:
        return "AS", "Annual", median_gap


def _recommend_for_frequency(freq: str, n: int):
    """Return (suggested_periods, recommended_models, warning)."""
    min_points = {
        "D": 14,   # 2 weeks minimum for weekly seasonality
        "W": 104,  # 2 years minimum for annual seasonality
        "MS": 24,  # 2 years monthly
        "QS": 8,
        "AS": 4,
    }
    default_periods = {
        "D": 30,
        "W": 12,
        "MS": 12,
        "QS": 8,
        "AS": 3,
    }

    suggested_periods = default_periods.get(freq, 12)

    # For weekly data with seasonal_periods=52, need a lot of history
    # Reduce to a less demanding set of models if data is short
    min_req = min_points.get(freq, 24)
    warning = None

    if n < min_req:
        # Short series: use simpler models only
        recommended_models = ["arima", "linear_regression"]
        warning = (
            f"Only {n} data points detected. For {freq} frequency, at least "
            f"{min_req} points are recommended for ExponentialSmoothing and Prophet. "
            f"ARIMA and LinearRegression are used instead."
        )
    elif freq in ("W",) and n < 52 * 2:
        # Weekly but < 2 years: skip ES (needs seasonal_periods=52 * 2 data pts)
        recommended_models = ["arima", "prophet", "linear_regression"]
        warning = (
            f"Weekly frequency with {n} points: ExponentialSmoothing requires "
            f"≥104 weekly points for reliable annual seasonality modelling. "
            f"Using ARIMA, Prophet, and LinearRegression instead."
        )
    else:
        recommended_models = ["exponential_smoothing", "arima", "prophet"]

    return suggested_periods, recommended_models, warning


@app.post("/detect", response_model=DetectResponse)
def detect(req: DetectRequest) -> DetectResponse:
    """
    Analyse a set of {date, value} points and return recommended
    frequency, forecast horizon, and model list.
    """
    dates = [p.date for p in req.data]
    n = len(dates)

    freq, label, _ = _detect_frequency(dates)
    suggested_periods, recommended_models, warning = _recommend_for_frequency(freq, n)

    return DetectResponse(
        frequency=freq,
        frequency_label=label,
        n_points=n,
        suggested_periods=suggested_periods,
        recommended_models=recommended_models,
        warning=warning,
    )


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "darts-prediction",
        "supported_models": DartsPredictor.SUPPORTED_MODELS,
    }


@app.post("/forecast", response_model=ForecastResponse)
def forecast(req: ForecastRequest) -> ForecastResponse:
    t0 = time.perf_counter()

    unknown = [m for m in req.models if m not in DartsPredictor.SUPPORTED_MODELS]
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported models: {unknown}. Supported: {DartsPredictor.SUPPORTED_MODELS}",
        )

    try:
        df = pd.DataFrame([{"date": p.date, "value": p.value} for p in req.data])

        predictor = DartsPredictor(
            models=req.models,
            forecast_horizon=req.periods,
            frequency=req.frequency,
            num_samples=req.num_samples,
        )
        predictor.load_data(df, date_col="date", target_col="value")
        predictor.fit(train_split=req.train_split)
        results = predictor.predict_with_backtest()

        fig = create_fan_chart_plotly(
            predictor._series,
            results,
            title=req.title,
            output_path=None,
            show=False,
        )
        plotly_html = fig.to_html(include_plotlyjs="inline", full_html=True)

        payload = predictor.to_dict(results)
        elapsed_ms = (time.perf_counter() - t0) * 1000
        logger.info(
            "forecast ok: %d points, models=%s, %.0f ms",
            len(req.data), req.models, elapsed_ms,
        )
        return ForecastResponse(
            status="finished",
            plotly_html=plotly_html,
            results=payload,
            execution_time_ms=round(elapsed_ms, 1),
        )
    except HTTPException:
        raise
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000
        logger.exception("forecast failed")
        return ForecastResponse(
            status="failed",
            error=str(exc),
            execution_time_ms=round(elapsed_ms, 1),
        )
