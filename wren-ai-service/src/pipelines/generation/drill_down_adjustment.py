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
from src.pipelines.generation.pivot_suggestion import (
    PIVOT_AGGREGATIONS,
    _validate_pivot,
)
from src.pipelines.generation.utils.chart import ChartDataPreprocessor
from src.utils import trace_cost
from src.utils.prompt_loader import load_prompt

logger = logging.getLogger("wren-ai-service")


_DRILL_DOWN_ADJUSTMENT_SYSTEM_FALLBACK = """
### TASK ###

You are a senior data analyst refining an existing pivot-table layout for
KDAPT's Drill Down view. You receive:

- The user's original question and SQL.
- The CURRENT pivot config (rows, cols, values, totals).
- A free-form natural-language hint from the user describing what to
  change ("summarize by Region and Quarter", "average instead of sum",
  "top 5 categories", "drop the Region row").
- The column types + sample rows for context.

Return the NEW pivot config, applying ONLY the changes the user asked for
and preserving every other field. Never invent column names. Every field
in rows, cols, and values.field MUST appear verbatim in the Column Types
section.

### REQUIREMENTS ###

- rows MUST contain at least one column.
- cols entries must be low-cardinality (≤12 distinct sample values).
- values MUST contain at least one entry with a numeric column.
- aggregation must be one of: sum, avg, min, max, count, countDistinct.
- A column may appear in rows OR cols OR values.field, not multiple.

### NARRATION ###

- description: 1-2 sentences in the user's language explaining what the
  refined pivot now shows.
- reasoning: 1 short sentence summarizing what changed (e.g. "Swapped
  sum for average on Revenue").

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

_DRILL_DOWN_ADJUSTMENT_USER_FALLBACK = """
### CURRENT PIVOT ###
{{ prior_pivot_config }}

### USER REFINEMENT ###
{{ hint }}

### CONTEXT ###
Original Question: {{ query }}
Original SQL: {{ sql }}

Column Types:
{% for col, type in column_types.items() %}- {{ col }}: {{ type }}
{% endfor %}

Sample Rows: {{ sample_data }}
Distinct Values per Column (truncated): {{ sample_column_values }}
User Language: {{ language }}

### YOUR TASK ###

Apply the refinement to the current pivot. Preserve every field the user
did not ask to change. Return the new pivot as strict JSON.
"""

drill_down_adjustment_system_prompt = load_prompt(
    "generation/drill_down_adjustment_system.txt",
    fallback=_DRILL_DOWN_ADJUSTMENT_SYSTEM_FALLBACK,
)

drill_down_adjustment_user_prompt_template = load_prompt(
    "generation/drill_down_adjustment_user.txt",
    fallback=_DRILL_DOWN_ADJUSTMENT_USER_FALLBACK,
)


class DrillDownAdjustmentValue(BaseModel):
    field: str
    aggregation: Literal[
        "sum", "avg", "min", "max", "count", "countDistinct"
    ] = "sum"


class DrillDownAdjustmentTotals(BaseModel):
    row_grand_totals: bool = True
    row_sub_totals: bool = False
    col_grand_totals: bool = True
    col_sub_totals: bool = False


class DrillDownAdjustment(BaseModel):
    """Same shape as PivotSuggestion in pivot_suggestion.py. Duplicated as a
    distinct class so the json_schema name on the adjustment endpoint is
    unique (some LLM providers cache by schema name).
    """

    reasoning: str = ""
    description: str = ""
    rows: List[str] = Field(default_factory=list)
    cols: List[str] = Field(default_factory=list)
    values: List[DrillDownAdjustmentValue] = Field(default_factory=list)
    totals: DrillDownAdjustmentTotals = Field(
        default_factory=DrillDownAdjustmentTotals
    )


@observe(capture_input=False)
def preprocess_data(
    data: Dict[str, Any], chart_data_preprocessor: ChartDataPreprocessor
) -> dict:
    return chart_data_preprocessor.run(data)


@observe(capture_input=False)
def prompt(
    query: str,
    sql: str,
    prior_pivot_config: dict,
    hint: str,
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
        prior_pivot_config=prior_pivot_config or {},
        hint=(hint or "").strip(),
        sample_data=sample_data,
        sample_column_values=sample_column_values,
        column_types=column_types,
        language=language,
    )
    return {"prompt": clean_up_new_lines(_prompt.get("prompt"))}


@observe(as_type="generation", capture_input=False)
@trace_cost
async def generate_drill_down_adjustment(
    prompt: dict,
    generator: Any,
    generator_name: str,
) -> dict:
    return await generator(prompt=prompt.get("prompt")), generator_name


@observe(capture_input=False)
def post_process(
    generate_drill_down_adjustment: dict, preprocess_data: dict
) -> dict:
    column_types = preprocess_data.get("column_types") or {}
    sample_column_values = preprocess_data.get("sample_column_values") or {}
    try:
        replies = generate_drill_down_adjustment.get("replies", [])
        if not replies:
            empty = _validate_pivot({}, column_types, sample_column_values)
            return {"results": empty}

        raw = orjson.loads(replies[0])
        validated = _validate_pivot(raw, column_types, sample_column_values)
        return {"results": validated}
    except Exception as e:
        logger.exception(f"Drill down adjustment JSON deserialization failed: {e}")
        empty = _validate_pivot({}, column_types, sample_column_values)
        return {"results": empty}


DRILL_DOWN_ADJUSTMENT_MODEL_KWARGS = {
    "response_format": {
        "type": "json_schema",
        "json_schema": {
            "name": "drill_down_adjustment_schema",
            "schema": DrillDownAdjustment.model_json_schema(),
        },
    }
}


class DrillDownAdjustmentPipeline(BasicPipeline):
    def __init__(
        self,
        llm_provider: LLMProvider,
        **kwargs,
    ):
        self._components = {
            "prompt_builder": PromptBuilder(
                template=drill_down_adjustment_user_prompt_template
            ),
            "generator": llm_provider.get_generator(
                system_prompt=drill_down_adjustment_system_prompt,
                generation_kwargs=DRILL_DOWN_ADJUSTMENT_MODEL_KWARGS,
            ),
            "generator_name": llm_provider.get_model(),
            "chart_data_preprocessor": ChartDataPreprocessor(),
        }

        super().__init__(
            AsyncDriver({}, sys.modules[__name__], result_builder=base.DictResult())
        )

    @observe(name="Drill Down Adjustment")
    async def run(
        self,
        query: str,
        sql: str,
        prior_pivot_config: dict,
        hint: str,
        data: dict,
        language: str,
    ) -> dict:
        logger.info("Drill Down Adjustment pipeline is running...")
        return await self._pipe.execute(
            ["post_process"],
            inputs={
                "query": query,
                "sql": sql,
                "prior_pivot_config": prior_pivot_config,
                "hint": hint,
                "data": data,
                "language": language,
                **self._components,
            },
        )
