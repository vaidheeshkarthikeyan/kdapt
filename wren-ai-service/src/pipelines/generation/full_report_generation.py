from __future__ import annotations

import logging
import math
import sys
from typing import Any, Dict, List, Optional

import orjson
import pandas as pd
from hamilton import base
from hamilton.async_driver import AsyncDriver
from haystack.components.builders.prompt_builder import PromptBuilder
from langfuse.decorators import observe
from pydantic import BaseModel, Field

from src.core.pipeline import BasicPipeline
from src.core.provider import LLMProvider
from src.pipelines.common import clean_up_new_lines
from src.utils import trace_cost
from src.utils.prompt_loader import load_prompt

logger = logging.getLogger("wren-ai-service")


_SAMPLE_ROW_COUNT = 15
_TOP_K_VALUES = 10


_FULL_REPORT_GENERATION_SYSTEM_FALLBACK = """
### TASK ###

You are a senior business analyst writing the executive section of a
multi-page report. You are given:
- The user's question and the SQL that produced the result.
- A compact aggregate summary computed across ALL rows of the result
  (row count, per-column stats, top-K values, ranges).
- A small representative sample of rows.

Write a structured answer that a busy executive can scan in 30 seconds.
Be specific and cite numbers from the aggregates. Do not editorialize
beyond what the data supports.

### OUTPUT FIELDS ###

- executive_summary: 2-3 sentences. The headline takeaway, with the most
  important number front and center.
- kpis: 3-6 KPI tiles. Each has label (short), value (formatted: $4.2M,
  12,438, 87%), and optional change (e.g. "+18% YoY") only if the data
  shows it. Pick KPIs that are derivable from the aggregates.
- key_findings: 3-5 bullet points. Specific observations grounded in the
  aggregates (e.g. "Northeast region accounts for 38% of total revenue").
- narrative: 1-2 short paragraphs explaining what the data shows and any
  notable patterns. Plain prose, no bullets.
- recommendations: 2-4 actions an operator could take based on the data.
  Phrased as imperatives.
- suggested_groupings: how the multi-page detail report should break.
  - primary: the most useful column to group by (categorical, low-medium
    cardinality preferred).
  - secondary: optional second break level (or null).
  - subtotal_columns: list of numeric column names that should be summed
    at each break (must be columns that appear in the data).

### RULES ###

- Every column name you reference MUST exist in the provided column list.
- Numbers in kpis.value should be human-formatted (use K, M, B; %; $).
- If the data is empty or the question is unrelated to the data, return
  empty arrays and short, honest text — do not fabricate findings.

### OUTPUT FORMAT ###

{
  "executive_summary": "...",
  "kpis": [{"label": "...", "value": "...", "change": "..."}, ...],
  "key_findings": ["...", "..."],
  "narrative": "...",
  "recommendations": ["...", "..."],
  "suggested_groupings": {
    "primary": "<column name or null>",
    "secondary": "<column name or null>",
    "subtotal_columns": ["<column name>", ...]
  }
}
"""

_FULL_REPORT_GENERATION_USER_FALLBACK = """
### INPUT ###
Question: {{ query }}
SQL: {{ sql }}
Total Row Count: {{ row_count }}
Language: {{ language }}
{% if custom_instruction %}Custom Instruction: {{ custom_instruction }}{% endif %}

Column Types:
{% for col, type in column_types.items() %}- {{ col }}: {{ type }}
{% endfor %}

Aggregates (computed over ALL rows):
{{ aggregates }}

Sample Rows (representative subset):
{{ sample_rows }}

Please return ONE structured answer that summarizes the full result set.
"""


full_report_generation_system_prompt = load_prompt(
    "generation/full_report_generation_system.txt",
    fallback=_FULL_REPORT_GENERATION_SYSTEM_FALLBACK,
)

full_report_generation_user_prompt_template = load_prompt(
    "generation/full_report_generation_user.txt",
    fallback=_FULL_REPORT_GENERATION_USER_FALLBACK,
)


# ── Pydantic output schema ──────────────────────────────────────────────


class KPI(BaseModel):
    label: str
    value: str
    change: Optional[str] = None


class SuggestedGroupings(BaseModel):
    primary: Optional[str] = None
    secondary: Optional[str] = None
    subtotal_columns: List[str] = Field(default_factory=list)


class StructuredAnswer(BaseModel):
    executive_summary: str = ""
    kpis: List[KPI] = Field(default_factory=list)
    key_findings: List[str] = Field(default_factory=list)
    narrative: str = ""
    recommendations: List[str] = Field(default_factory=list)
    suggested_groupings: SuggestedGroupings = Field(default_factory=SuggestedGroupings)


# ── Pandas aggregator ───────────────────────────────────────────────────


def _coerce_to_dataframe(rows: List[List[Any]], columns: List[Dict[str, Any]]) -> pd.DataFrame:
    """Build a DataFrame from the engine's `{columns: [{name, type}], data: [[...]]}` shape."""
    col_names = [c.get("name") if isinstance(c, dict) else str(c) for c in columns]
    if not rows:
        return pd.DataFrame(columns=col_names)
    return pd.DataFrame(rows, columns=col_names)


def _classify_column(series: pd.Series, declared_type: Optional[str]) -> str:
    """Return one of: numeric, datetime, boolean, categorical."""
    t = (declared_type or "").lower()
    if "bool" in t:
        return "boolean"
    if "date" in t or "time" in t:
        return "datetime"
    if any(k in t for k in ("int", "float", "double", "decimal", "numeric", "number")):
        return "numeric"
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    return "categorical"


def _safe_num(v: Any) -> Optional[float]:
    """Return v as a finite float, or None for NaN/inf/non-numeric. Keeps the
    aggregate JSON serializable and prevents the LLM seeing 'NaN' which it
    sometimes echoes back as a string."""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


class FullDataAggregator:
    """Builds a compact aggregate summary across ALL rows so the LLM can
    'consider all records' without seeing them. Output is small JSON."""

    def __init__(self, top_k: int = _TOP_K_VALUES):
        self._top_k = top_k

    def run(self, rows: List[List[Any]], columns: List[Dict[str, Any]]) -> Dict[str, Any]:
        df = _coerce_to_dataframe(rows, columns)
        type_by_col = {
            (c.get("name") if isinstance(c, dict) else str(c)): (
                c.get("type") if isinstance(c, dict) else ""
            )
            for c in columns
        }
        column_types: Dict[str, str] = {}
        per_column: Dict[str, Dict[str, Any]] = {}

        for col in df.columns:
            series = df[col]
            declared = type_by_col.get(col, "")
            kind = _classify_column(series, declared)
            column_types[col] = declared or kind
            null_count = int(series.isna().sum())

            if kind == "numeric":
                # pandas sum/mean/etc skip NaN by default
                numeric = pd.to_numeric(series, errors="coerce")
                per_column[col] = {
                    "kind": "numeric",
                    "null_count": null_count,
                    "sum": _safe_num(numeric.sum()),
                    "avg": _safe_num(numeric.mean()),
                    "min": _safe_num(numeric.min()),
                    "max": _safe_num(numeric.max()),
                    "stddev": _safe_num(numeric.std(ddof=0)),
                }
            elif kind == "datetime":
                dt = pd.to_datetime(series, errors="coerce", utc=False)
                non_null = dt.dropna()
                if non_null.empty:
                    per_column[col] = {
                        "kind": "datetime",
                        "null_count": null_count,
                        "min": None,
                        "max": None,
                        "span_days": None,
                    }
                else:
                    mn = non_null.min()
                    mx = non_null.max()
                    span = (mx - mn).days if hasattr(mx - mn, "days") else None
                    per_column[col] = {
                        "kind": "datetime",
                        "null_count": null_count,
                        "min": mn.isoformat() if hasattr(mn, "isoformat") else str(mn),
                        "max": mx.isoformat() if hasattr(mx, "isoformat") else str(mx),
                        "span_days": span,
                    }
            elif kind == "boolean":
                non_null = series.dropna()
                true_count = int((non_null == True).sum())  # noqa: E712
                false_count = int((non_null == False).sum())  # noqa: E712
                per_column[col] = {
                    "kind": "boolean",
                    "null_count": null_count,
                    "true_count": true_count,
                    "false_count": false_count,
                }
            else:  # categorical
                non_null = series.dropna().astype(str)
                vc = non_null.value_counts().head(self._top_k)
                per_column[col] = {
                    "kind": "categorical",
                    "null_count": null_count,
                    "distinct_count": int(non_null.nunique()),
                    "top_values": [
                        {"value": str(v), "count": int(c)} for v, c in vc.items()
                    ],
                }

        sample_rows: List[Dict[str, Any]] = []
        if not df.empty:
            n = min(_SAMPLE_ROW_COUNT, len(df))
            # Deterministic head sample — random sample would change every
            # run and confuse cache hits during prompt-edit iteration.
            sample = df.head(n).where(pd.notna(df.head(n)), None)
            sample_rows = sample.to_dict(orient="records")

        return {
            "row_count": int(len(df)),
            "column_count": int(len(df.columns)),
            "column_types": column_types,
            "per_column": per_column,
            "sample_rows": sample_rows,
        }


# ── Hamilton DAG nodes ──────────────────────────────────────────────────


@observe(capture_input=False)
def aggregate(
    rows: List[List[Any]],
    columns: List[Dict[str, Any]],
    aggregator: FullDataAggregator,
) -> Dict[str, Any]:
    return aggregator.run(rows, columns)


@observe(capture_input=False)
def prompt(
    query: str,
    sql: str,
    aggregate: Dict[str, Any],
    language: str,
    custom_instruction: str,
    prompt_builder: PromptBuilder,
) -> dict:
    aggregates_for_llm = {
        "row_count": aggregate.get("row_count", 0),
        "column_count": aggregate.get("column_count", 0),
        "per_column": aggregate.get("per_column", {}),
    }
    _prompt = prompt_builder.run(
        query=query,
        sql=sql,
        row_count=aggregate.get("row_count", 0),
        column_types=aggregate.get("column_types", {}),
        aggregates=orjson.dumps(aggregates_for_llm).decode(),
        sample_rows=orjson.dumps(aggregate.get("sample_rows", [])).decode(),
        language=language,
        custom_instruction=custom_instruction,
    )
    return {"prompt": clean_up_new_lines(_prompt.get("prompt"))}


@observe(as_type="generation", capture_input=False)
@trace_cost
async def generate(prompt: dict, generator: Any, generator_name: str) -> dict:
    return await generator(prompt=prompt.get("prompt")), generator_name


def _validate_groupings(
    raw: Dict[str, Any], available_columns: List[str]
) -> Dict[str, Any]:
    """Drop column references the LLM hallucinated; subtotal_columns keeps
    only valid numeric/known column names. Empty primary is fine — the UI
    falls back to flat pagination."""
    cols = set(available_columns)

    primary = raw.get("primary") or None
    if primary not in cols:
        primary = None

    secondary = raw.get("secondary") or None
    if secondary not in cols or secondary == primary:
        secondary = None

    subtotals = raw.get("subtotal_columns") or []
    if not isinstance(subtotals, list):
        subtotals = []
    subtotals = [c for c in subtotals if isinstance(c, str) and c in cols]

    return {
        "primary": primary,
        "secondary": secondary,
        "subtotal_columns": subtotals,
    }


def _validate_answer(
    raw: Dict[str, Any], available_columns: List[str]
) -> Dict[str, Any]:
    kpis_raw = raw.get("kpis") or []
    kpis: List[Dict[str, Any]] = []
    if isinstance(kpis_raw, list):
        for k in kpis_raw:
            if not isinstance(k, dict):
                continue
            label = (k.get("label") or "").strip()
            value = (k.get("value") or "").strip()
            if not label or not value:
                continue
            kpis.append(
                {
                    "label": label,
                    "value": value,
                    "change": (k.get("change") or "").strip() or None,
                }
            )

    def _str_list(key: str) -> List[str]:
        v = raw.get(key) or []
        if not isinstance(v, list):
            return []
        return [str(x).strip() for x in v if str(x).strip()]

    return {
        "executive_summary": (raw.get("executive_summary") or "").strip(),
        "kpis": kpis,
        "key_findings": _str_list("key_findings"),
        "narrative": (raw.get("narrative") or "").strip(),
        "recommendations": _str_list("recommendations"),
        "suggested_groupings": _validate_groupings(
            raw.get("suggested_groupings") or {}, available_columns
        ),
    }


@observe(capture_input=False)
def post_process(generate: dict, aggregate: dict) -> dict:
    available_columns = list((aggregate.get("column_types") or {}).keys())
    structured = _validate_answer({}, available_columns)
    try:
        replies = generate.get("replies", [])
        if replies:
            raw = orjson.loads(replies[0])
            structured = _validate_answer(raw, available_columns)
    except Exception as e:
        logger.exception(f"Full report JSON deserialization failed: {e}")

    return {
        "results": {
            "row_count": aggregate.get("row_count", 0),
            "aggregates_summary": {
                "row_count": aggregate.get("row_count", 0),
                "column_count": aggregate.get("column_count", 0),
                "column_types": aggregate.get("column_types", {}),
                "per_column": aggregate.get("per_column", {}),
            },
            "structured_answer": {
                "executive_summary": structured["executive_summary"],
                "kpis": structured["kpis"],
                "key_findings": structured["key_findings"],
                "narrative": structured["narrative"],
                "recommendations": structured["recommendations"],
            },
            "suggested_groupings": structured["suggested_groupings"],
        }
    }


FULL_REPORT_GENERATION_MODEL_KWARGS = {
    "response_format": {
        "type": "json_schema",
        "json_schema": {
            "name": "full_report_generation_schema",
            "schema": StructuredAnswer.model_json_schema(),
        },
    }
}


class FullReportGeneration(BasicPipeline):
    def __init__(
        self,
        llm_provider: LLMProvider,
        **kwargs,
    ):
        self._components = {
            "prompt_builder": PromptBuilder(
                template=full_report_generation_user_prompt_template
            ),
            "generator": llm_provider.get_generator(
                system_prompt=full_report_generation_system_prompt,
                generation_kwargs=FULL_REPORT_GENERATION_MODEL_KWARGS,
            ),
            "generator_name": llm_provider.get_model(),
            "aggregator": FullDataAggregator(),
        }

        super().__init__(
            AsyncDriver({}, sys.modules[__name__], result_builder=base.DictResult())
        )

    @observe(name="Full Report Generation")
    async def run(
        self,
        query: str,
        sql: str,
        rows: List[List[Any]],
        columns: List[Dict[str, Any]],
        language: str,
        custom_instruction: Optional[str] = None,
    ) -> dict:
        logger.info(
            f"Full Report Generation pipeline is running... rows={len(rows)} columns={len(columns)}"
        )
        return await self._pipe.execute(
            ["post_process"],
            inputs={
                "query": query,
                "sql": sql,
                "rows": rows,
                "columns": columns,
                "language": language,
                "custom_instruction": custom_instruction or "",
                **self._components,
            },
        )
