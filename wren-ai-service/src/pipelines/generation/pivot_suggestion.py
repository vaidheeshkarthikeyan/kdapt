from __future__ import annotations

import logging
import sys
from typing import Any, Dict, List, Literal, Optional

import orjson
from hamilton import base
from hamilton.async_driver import AsyncDriver
from haystack.components.builders.prompt_builder import PromptBuilder
from langfuse.decorators import observe
from pydantic import BaseModel, Field

from src.core.pipeline import BasicPipeline
from src.core.provider import LLMProvider
from src.pipelines.common import clean_up_new_lines
from src.pipelines.generation.utils.chart import ChartDataPreprocessor
from src.utils import trace_cost
from src.utils.prompt_loader import load_prompt

logger = logging.getLogger("wren-ai-service")

# Aggregations the UI's S2DataTable + DataTablePivotConfig already accept.
# Keep in sync with smartChartTypes.ts and reportTemplates.ts.
PIVOT_AGGREGATIONS = (
    "sum",
    "avg",
    "min",
    "max",
    "count",
    "countDistinct",
)

# A categorical column whose distinct count exceeds this threshold is a poor
# choice for `cols` — the resulting pivot would have hundreds of column
# headers and become unreadable. The validator drops any cols entry that
# violates this.
COL_DIM_MAX_CARDINALITY = 12

_NUMERIC_TYPE_TOKENS = (
    "int", "uint", "float", "double", "decimal", "numeric", "number",
    "real", "long", "short", "byte",
)


def _is_numeric_type(type_str: str) -> bool:
    if not type_str:
        return False
    t = type_str.lower()
    return any(tok in t for tok in _NUMERIC_TYPE_TOKENS)


_PIVOT_SUGGESTION_SYSTEM_FALLBACK = """
### TASK ###

You are a senior data analyst designing a pivot-table layout for the
KDAPT GenBI app. Given the user's question, the SQL that produced the
result set, the column types, and a sample of rows, choose:

- ROWS: one or more categorical columns to group rows by (outer to inner).
- COLS: zero or more low-cardinality categorical columns to pivot across.
- VALUES: one or more numeric columns each with an aggregation.
- TOTALS: whether to show row/column grand and sub totals.

### REQUIREMENTS ###

- rows MUST contain at least one column. Pick categorical (text-typed)
  columns the user likely groups by based on the question.
- cols is OPTIONAL. Use only when the question implies a cross-tab
  ("by region across quarters"). Each cols entry must have ≤12 distinct
  sample values, otherwise the pivot is unreadable. Skip cols when in
  doubt.
- values MUST contain at least one numeric column with an aggregation.
- aggregation choices: sum (additive measures), avg (rates/ratios),
  min/max ("highest/lowest" wording), count (row tallies), countDistinct
  (unique cardinality).
- All field names MUST appear verbatim in the Column Types section.

### NARRATION ###

- description: 1-2 sentences in the user's language explaining what the
  pivot shows. Shown above the table.
- reasoning: 1 short sentence in the user's language summarizing the
  layout decision. Shown in a tooltip.

### OUTPUT FORMAT ###

Return STRICT JSON in this exact shape (no extra keys, no comments):

{
  "reasoning": "<one sentence>",
  "description": "<1-2 sentences in the user's language>",
  "rows": ["<column>", ...],
  "cols": ["<column>", ...],
  "values": [
    {"field": "<numeric column>", "aggregation": "sum"|"avg"|"min"|"max"|"count"|"countDistinct"}
  ],
  "totals": {
    "row_grand_totals": true|false,
    "row_sub_totals": true|false,
    "col_grand_totals": true|false,
    "col_sub_totals": true|false
  }
}
"""

_PIVOT_SUGGESTION_USER_FALLBACK = """
### INPUT ###

Question:
{{ query }}

SQL:
{{ sql }}

Column Types:
{% for col, type in column_types.items() %}- {{ col }}: {{ type }}
{% endfor %}

Sample Rows:
{{ sample_data }}

Distinct Values per Column (truncated):
{{ sample_column_values }}

User Language: {{ language }}

### YOUR TASK ###

Pick exactly one pivot layout that best answers the question above.
Return strict JSON matching the OUTPUT FORMAT — no extra keys, no
markdown fences.
"""

pivot_suggestion_system_prompt = load_prompt(
    "generation/pivot_suggestion_system.txt",
    fallback=_PIVOT_SUGGESTION_SYSTEM_FALLBACK,
)

pivot_suggestion_user_prompt_template = load_prompt(
    "generation/pivot_suggestion_user.txt",
    fallback=_PIVOT_SUGGESTION_USER_FALLBACK,
)


class PivotSuggestionValue(BaseModel):
    field: str
    aggregation: Literal[
        "sum", "avg", "min", "max", "count", "countDistinct"
    ] = "sum"


class PivotSuggestionTotals(BaseModel):
    row_grand_totals: bool = True
    row_sub_totals: bool = False
    col_grand_totals: bool = True
    col_sub_totals: bool = False


class PivotSuggestion(BaseModel):
    reasoning: str = ""
    description: str = ""
    rows: List[str] = Field(default_factory=list)
    cols: List[str] = Field(default_factory=list)
    values: List[PivotSuggestionValue] = Field(default_factory=list)
    totals: PivotSuggestionTotals = Field(default_factory=PivotSuggestionTotals)


def _validate_pivot(
    raw: Dict[str, Any],
    column_types: Dict[str, str],
    sample_column_values: Dict[str, list],
) -> Dict[str, Any]:
    """Defensive normalization. Even with json_schema constraints the LLM
    can still emit unknown columns or low-quality picks (e.g. a numeric
    column as a row dim, or a column with hundreds of distinct values as
    a cols dim). This function repairs what it can and falls back to
    deterministic defaults so the UI never receives an invalid layout.
    """
    cols_set = set(column_types.keys())
    numeric_cols = [c for c, t in column_types.items() if _is_numeric_type(t)]
    text_cols = [c for c in column_types.keys() if c not in numeric_cols]

    def _cardinality(col: str) -> int:
        vals = sample_column_values.get(col)
        if isinstance(vals, list):
            return len(vals)
        return 0

    rows_in = list(raw.get("rows") or [])
    cols_in = list(raw.get("cols") or [])
    values_in = list(raw.get("values") or [])

    # Drop unknown column names; preserve order.
    rows = [c for c in rows_in if c in cols_set]
    cols = [
        c
        for c in cols_in
        if c in cols_set
        and _cardinality(c) <= COL_DIM_MAX_CARDINALITY
    ]

    # Validate values list: each entry must be a dict with field + agg.
    values: List[Dict[str, Any]] = []
    seen_value_fields: set[str] = set()
    for v in values_in:
        if not isinstance(v, dict):
            continue
        f = v.get("field")
        a = v.get("aggregation") or "sum"
        if not isinstance(f, str) or f not in cols_set:
            continue
        if a not in PIVOT_AGGREGATIONS:
            a = "sum"
        if f in seen_value_fields:
            continue
        seen_value_fields.add(f)
        values.append({"field": f, "aggregation": a})

    # Fallbacks: ensure at least one row + one value so the pivot can render.
    if not rows:
        # Prefer the first text column; if none, use any column.
        if text_cols:
            rows = [text_cols[0]]
        elif column_types:
            rows = [next(iter(column_types.keys()))]
    if not values:
        # Prefer the first numeric column with sum; if none, count the first
        # column.
        if numeric_cols:
            values = [{"field": numeric_cols[0], "aggregation": "sum"}]
        elif column_types:
            values = [
                {
                    "field": next(iter(column_types.keys())),
                    "aggregation": "count",
                }
            ]

    # Don't let a value column also appear in rows or cols.
    value_fields = {v["field"] for v in values}
    rows = [r for r in rows if r not in value_fields]
    cols = [c for c in cols if c not in value_fields]
    if not rows and text_cols:
        # Re-fall-back if filtering wiped rows out.
        candidate = next((c for c in text_cols if c not in value_fields), None)
        if candidate:
            rows = [candidate]

    totals_in = raw.get("totals") or {}
    totals = {
        "row_grand_totals": bool(totals_in.get("row_grand_totals", True)),
        "row_sub_totals": bool(totals_in.get("row_sub_totals", False)),
        "col_grand_totals": bool(totals_in.get("col_grand_totals", True)),
        "col_sub_totals": bool(totals_in.get("col_sub_totals", False)),
    }

    return {
        "reasoning": raw.get("reasoning", "") or "",
        "description": raw.get("description", "") or "",
        "rows": rows,
        "cols": cols,
        "values": values,
        "totals": totals,
    }


@observe(capture_input=False)
def preprocess_data(
    data: Dict[str, Any], chart_data_preprocessor: ChartDataPreprocessor
) -> dict:
    return chart_data_preprocessor.run(data)


@observe(capture_input=False)
def prompt(
    query: str,
    sql: str,
    preprocess_data: dict,
    language: str,
    prompt_builder: PromptBuilder,
) -> dict:
    sample_data = preprocess_data.get("sample_data")
    sample_column_values = preprocess_data.get("sample_column_values")
    column_types = preprocess_data.get("column_types") or {}

    _prompt = prompt_builder.run(
        query=query,
        sql=sql,
        sample_data=sample_data,
        sample_column_values=sample_column_values,
        column_types=column_types,
        language=language,
    )
    return {"prompt": clean_up_new_lines(_prompt.get("prompt"))}


@observe(as_type="generation", capture_input=False)
@trace_cost
async def generate_pivot(
    prompt: dict, generator: Any, generator_name: str
) -> dict:
    return await generator(prompt=prompt.get("prompt")), generator_name


@observe(capture_input=False)
def post_process(generate_pivot: dict, preprocess_data: dict) -> dict:
    column_types = preprocess_data.get("column_types") or {}
    sample_column_values = preprocess_data.get("sample_column_values") or {}
    try:
        replies = generate_pivot.get("replies", [])
        if not replies:
            empty = _validate_pivot({}, column_types, sample_column_values)
            return {"results": empty}

        raw = orjson.loads(replies[0])
        validated = _validate_pivot(raw, column_types, sample_column_values)
        return {"results": validated}
    except Exception as e:
        logger.exception(f"Pivot suggestion JSON deserialization failed: {e}")
        empty = _validate_pivot({}, column_types, sample_column_values)
        return {"results": empty}


PIVOT_SUGGESTION_MODEL_KWARGS = {
    "response_format": {
        "type": "json_schema",
        "json_schema": {
            "name": "pivot_suggestion_schema",
            "schema": PivotSuggestion.model_json_schema(),
        },
    }
}


class PivotSuggestionPipeline(BasicPipeline):
    def __init__(
        self,
        llm_provider: LLMProvider,
        **kwargs,
    ):
        self._components = {
            "prompt_builder": PromptBuilder(
                template=pivot_suggestion_user_prompt_template
            ),
            "generator": llm_provider.get_generator(
                system_prompt=pivot_suggestion_system_prompt,
                generation_kwargs=PIVOT_SUGGESTION_MODEL_KWARGS,
            ),
            "generator_name": llm_provider.get_model(),
            "chart_data_preprocessor": ChartDataPreprocessor(),
        }

        super().__init__(
            AsyncDriver({}, sys.modules[__name__], result_builder=base.DictResult())
        )

    @observe(name="Pivot Suggestion")
    async def run(
        self,
        query: str,
        sql: str,
        data: dict,
        language: str,
    ) -> dict:
        logger.info("Pivot Suggestion pipeline is running...")
        return await self._pipe.execute(
            ["post_process"],
            inputs={
                "query": query,
                "sql": sql,
                "data": data,
                "language": language,
                **self._components,
            },
        )
