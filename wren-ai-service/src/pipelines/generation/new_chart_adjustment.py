from __future__ import annotations

import logging
import sys
from typing import Any, Dict, Literal, Optional

import orjson
from hamilton import base
from hamilton.async_driver import AsyncDriver
from haystack.components.builders.prompt_builder import PromptBuilder
from langfuse.decorators import observe
from pydantic import BaseModel, Field

from src.core.pipeline import BasicPipeline
from src.core.provider import LLMProvider
from src.pipelines.common import clean_up_new_lines
from src.pipelines.generation.new_chart_generation import (
    SMART_CHART_AGGREGATIONS,
    SMART_CHART_STYLES,
    SERIES_REQUIRED_STYLES,
    _validate_design,
    to_legacy_chart_type,
)
from src.pipelines.generation.utils.chart import ChartDataPreprocessor
from src.utils import trace_cost
from src.utils.prompt_loader import load_prompt
from src.web.v1.services.chart_adjustment import ChartAdjustmentOption

logger = logging.getLogger("wren-ai-service")


_NEW_CHART_ADJUSTMENT_SYSTEM_FALLBACK = """
### TASK ###

You are a senior data-visualization analyst refining an existing chart
design for the Ant Design Plots renderer. The user has either typed a
free-form hint ("show as donut, average instead of sum") OR picked
specific structural changes (chart_type, x_axis, etc). You are given:

- The user's original question and SQL.
- The current chart design (style, x_axis, y_axis, aggregation,
  series_field).
- The data sample + column types.
- An optional natural-language hint.
- Optional structured adjustment fields.

Return the NEW chart design, applying ONLY the changes the user asked for
and preserving every other field. If the hint and the structured fields
conflict, prefer the hint (it's what the user just typed).

### STYLE GUIDE ###

(Same enums as the generation prompt — kept short here.)

styles: BAR, BAR_HORIZONTAL, BAR_GROUPED, BAR_STACKED, LINE, LINE_GROUPED,
        AREA, PIE, DONUT, SCATTER, GEO_POINT, CHOROPLETH

aggregations: sum, avg, min, max, count, countDistinct

Rules unchanged from generation:
- x_axis / y_axis must be real column names from the Column Types section.
- series_field is required for *_GROUPED and *_STACKED, ignored otherwise.
- Pie/Donut prefer ≤6 distinct categories.

### NARRATION ###

- description: 1-2 sentences in the user's language describing what the
  refined chart shows.
- reasoning: 1 short sentence explaining what changed and why.

### OUTPUT FORMAT ###

Return strict JSON in this exact shape (no extra keys, no comments):

{
  "reasoning": "<one sentence>",
  "description": "<1-2 sentences in user's language>",
  "style": "<one of the 12 styles>",
  "x_axis": "<column name>",
  "y_axis": "<column name>",
  "aggregation": "sum" | "avg" | "min" | "max" | "count" | "countDistinct",
  "series_field": "<column name or null>",
  "geo_mapping": null | {<see generation prompt>}
}
"""

_NEW_CHART_ADJUSTMENT_USER_FALLBACK = """
### CURRENT DESIGN ###
{{ current_design }}

### USER REFINEMENT ###
{% if user_hint %}Free-form hint: {{ user_hint }}
{% endif %}{% if adjustment_option %}Structured adjustments: {{ adjustment_option }}
{% endif %}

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

Apply the refinement to the current design. Preserve every field the user
did not ask to change. Return the new design as strict JSON.
"""

new_chart_adjustment_system_prompt = load_prompt(
    "generation/new_chart_adjustment_system.txt",
    fallback=_NEW_CHART_ADJUSTMENT_SYSTEM_FALLBACK,
)

new_chart_adjustment_user_prompt_template = load_prompt(
    "generation/new_chart_adjustment_user.txt",
    fallback=_NEW_CHART_ADJUSTMENT_USER_FALLBACK,
)


class GeoMappingEntry(BaseModel):
    source: str
    target: str
    confidence: float = 0.0


class GeoMapping(BaseModel):
    source_field: Optional[str] = None
    target_key_type: Literal["country_name", "iso_a2", "iso_a3"] = "iso_a3"
    mappings: list[GeoMappingEntry] = Field(default_factory=list)
    unresolved: list[str] = Field(default_factory=list)


class ChartDesignAdjusted(BaseModel):
    """Same shape as ChartDesign in new_chart_generation.py. Duplicated as a
    distinct class so the json_schema name on the adjustment endpoint is
    unique (some LLM providers cache by schema name).
    """

    reasoning: str
    description: str = ""
    style: Literal[
        "BAR",
        "BAR_HORIZONTAL",
        "BAR_GROUPED",
        "BAR_STACKED",
        "LINE",
        "LINE_GROUPED",
        "AREA",
        "PIE",
        "DONUT",
        "SCATTER",
        "GEO_POINT",
        "CHOROPLETH",
    ] = "BAR"
    x_axis: str = ""
    y_axis: str = ""
    aggregation: Literal[
        "sum", "avg", "min", "max", "count", "countDistinct"
    ] = "sum"
    series_field: Optional[str] = None
    color: Optional[str] = None
    geo_mapping: Optional[GeoMapping] = None


@observe(capture_input=False)
def preprocess_data(
    data: Dict[str, Any], chart_data_preprocessor: ChartDataPreprocessor
) -> dict:
    return chart_data_preprocessor.run(data)


@observe(capture_input=False)
def prompt(
    query: str,
    sql: str,
    adjustment_option: ChartAdjustmentOption,
    chart_schema: dict,
    preprocess_data: dict,
    language: str,
    prompt_builder: PromptBuilder,
) -> dict:
    sample_data = preprocess_data.get("sample_data")
    sample_column_values = preprocess_data.get("sample_column_values")
    column_types = preprocess_data.get("column_types") or {}

    # The chart_schema column on threadResponse.newChartDetail now holds
    # a ChartDesign blob (style/x_axis/y_axis/aggregation/series_field/
    # geo_mapping), not an ECharts option. Older saved blobs may still be
    # the old ECharts-shaped object, in which case the LLM will mostly
    # ignore them and fall back to the hint + question.
    current_design = chart_schema or {}

    # Pull the free-form hint out of adjustment_option so the prompt can
    # reference it without re-rendering an option struct that's mostly
    # null.
    user_hint = ""
    structured_adjustments = None
    if adjustment_option is not None:
        try:
            user_hint = (adjustment_option.hint or "").strip()
        except AttributeError:
            user_hint = ""
        # Only pass structured adjustments when the caller actually set
        # them — otherwise the prompt gets a mostly-empty struct.
        try:
            opts = adjustment_option.model_dump(exclude_none=True)
        except AttributeError:
            opts = {}
        opts.pop("hint", None)
        if opts:
            structured_adjustments = opts

    _prompt = prompt_builder.run(
        query=query,
        sql=sql,
        current_design=current_design,
        user_hint=user_hint,
        adjustment_option=structured_adjustments,
        sample_data=sample_data,
        sample_column_values=sample_column_values,
        column_types=column_types,
        language=language,
    )
    return {"prompt": clean_up_new_lines(_prompt.get("prompt"))}


@observe(as_type="generation", capture_input=False)
@trace_cost
async def generate_chart_adjustment(
    prompt: dict,
    generator: Any,
    generator_name: str,
) -> dict:
    return await generator(prompt=prompt.get("prompt")), generator_name


@observe(capture_input=False)
def post_process(generate_chart_adjustment: dict, preprocess_data: dict) -> dict:
    available_columns = list(
        (preprocess_data.get("column_types") or {}).keys()
    )
    try:
        replies = generate_chart_adjustment.get("replies", [])
        if not replies:
            empty = _validate_design({}, available_columns)
            return {
                "results": {
                    "chart_schema": empty,
                    "reasoning": "",
                    "chart_type": to_legacy_chart_type(empty["style"]),
                }
            }

        raw = orjson.loads(replies[0])
        validated = _validate_design(raw, available_columns)
        return {
            "results": {
                "chart_schema": validated,
                "reasoning": validated["reasoning"],
                "chart_type": to_legacy_chart_type(validated["style"]),
            }
        }
    except Exception as e:
        logger.exception(f"New chart adjustment JSON deserialization failed: {e}")
        empty = _validate_design({}, available_columns)
        return {
            "results": {
                "chart_schema": empty,
                "reasoning": "",
                "chart_type": to_legacy_chart_type(empty["style"]),
            }
        }


NEW_CHART_ADJUSTMENT_MODEL_KWARGS = {
    "response_format": {
        "type": "json_schema",
        "json_schema": {
            "name": "new_chart_adjustment_schema",
            "schema": ChartDesignAdjusted.model_json_schema(),
        },
    }
}


class NewChartAdjustment(BasicPipeline):
    def __init__(
        self,
        llm_provider: LLMProvider,
        **kwargs,
    ):
        self._components = {
            "prompt_builder": PromptBuilder(
                template=new_chart_adjustment_user_prompt_template
            ),
            "generator": llm_provider.get_generator(
                system_prompt=new_chart_adjustment_system_prompt,
                generation_kwargs=NEW_CHART_ADJUSTMENT_MODEL_KWARGS,
            ),
            "generator_name": llm_provider.get_model(),
            "chart_data_preprocessor": ChartDataPreprocessor(),
        }

        super().__init__(
            AsyncDriver({}, sys.modules[__name__], result_builder=base.DictResult())
        )

    @observe(name="New Chart Adjustment")
    async def run(
        self,
        query: str,
        sql: str,
        adjustment_option: ChartAdjustmentOption,
        chart_schema: dict,
        data: dict,
        language: str,
    ) -> dict:
        logger.info("New Chart Adjustment pipeline is running...")

        return await self._pipe.execute(
            ["post_process"],
            inputs={
                "query": query,
                "sql": sql,
                "adjustment_option": adjustment_option,
                "chart_schema": chart_schema,
                "data": data,
                "language": language,
                **self._components,
            },
        )
