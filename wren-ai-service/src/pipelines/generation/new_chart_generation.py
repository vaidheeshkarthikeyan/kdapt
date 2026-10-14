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
from src.pipelines.generation.utils.chart import ChartDataPreprocessor
from src.utils import trace_cost
from src.utils.prompt_loader import load_prompt

logger = logging.getLogger("wren-ai-service")

# ── Style + aggregation enums (must stay in lockstep with the UI's
# SmartChartStyle and SmartChartAggregation enums in
# wren-ui/src/components/charts/smartChartTypes.ts) ─────────────────────────
SMART_CHART_STYLES = (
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
)

SERIES_REQUIRED_STYLES = {"BAR_GROUPED", "BAR_STACKED", "LINE_GROUPED"}

SMART_CHART_AGGREGATIONS = (
    "sum",
    "avg",
    "min",
    "max",
    "count",
    "countDistinct",
)

_NEW_CHART_GENERATION_SYSTEM_FALLBACK = """
### TASK ###

You are a data-visualization analyst designing a chart for the Ant Design
Plots renderer. Given the user's question, the SQL that produced the
result, the column types, and a sample of rows, choose the best chart
shape AND map every required field to a real column from the data.

### REQUIREMENTS ###

- Pick exactly ONE style from this list:
  BAR, BAR_HORIZONTAL, BAR_GROUPED, BAR_STACKED,
  LINE, LINE_GROUPED, AREA,
  PIE, DONUT, SCATTER,
  GEO_POINT, CHOROPLETH.
- x_axis and y_axis MUST be column names that exist in the data.
- For BAR_GROUPED, BAR_STACKED, and LINE_GROUPED, series_field is
  required and must be a categorical column distinct from x_axis and
  y_axis.
- aggregation must be one of: sum, avg, min, max, count, countDistinct.
  Pick sum for additive measures (revenue, units), avg for rates
  (response time, ratios), count for row tallies, max/min when the
  question implies "highest/lowest", countDistinct for cardinality.
- Pick PIE/DONUT only when the question is about composition AND the
  category column has 6 or fewer distinct values.
- Pick CHOROPLETH only when a column clearly identifies countries; pick
  GEO_POINT only when the data has lat/lng coordinates.
- description: 1-2 sentences in the user's language explaining what the
  chart shows. Shown above the chart.
- reasoning: 1 short sentence explaining why this style/agg/series
  combo. Shown in a tooltip.
- Include geo_mapping when style is CHOROPLETH and the source values
  need normalization to country keys (ISO_A3 preferred).

### OUTPUT FORMAT ###

{
  "reasoning": "<one sentence>",
  "description": "<1-2 sentences in the user's language>",
  "style": "<one of the 12 styles>",
  "x_axis": "<column name>",
  "y_axis": "<column name>",
  "aggregation": "sum" | "avg" | "min" | "max" | "count" | "countDistinct",
  "series_field": "<column name or null>",
  "geo_mapping": {
    "source_field": "<column name>",
    "target_key_type": "country_name" | "iso_a2" | "iso_a3",
    "mappings": [{"source": "<raw>", "target": "<normalized>", "confidence": 0.0}],
    "unresolved": ["<unmapped values>"]
  }
}
"""

_NEW_CHART_GENERATION_USER_FALLBACK = """
### INPUT ###
Question: {{ query }}
SQL: {{ sql }}

Column Types:
{% for col, type in column_types.items() %}- {{ col }}: {{ type }}
{% endfor %}

Sample Data: {{ sample_data }}
Sample Column Values: {{ sample_column_values }}
Language: {{ language }}
Custom Instruction: {{ custom_instruction }}

Please think step by step and return ONE chart design that would best
answer the question.
"""

new_chart_generation_system_prompt = load_prompt(
    "generation/new_chart_generation_system.txt",
    fallback=_NEW_CHART_GENERATION_SYSTEM_FALLBACK,
)

new_chart_generation_user_prompt_template = load_prompt(
    "generation/new_chart_generation_user.txt",
    fallback=_NEW_CHART_GENERATION_USER_FALLBACK,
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


class ChartDesign(BaseModel):
    """Design recommendation consumed by the AntD-Plots renderer.

    Maps 1:1 to the props of AntDesignSmartChart.tsx in wren-ui. Keep the
    `style` and `aggregation` Literal members in sync with
    SMART_CHART_STYLES and SMART_CHART_AGGREGATIONS at the top of this file
    (and with the matching enums in wren-ui/src/components/charts/smartChartTypes.ts).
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
    # Optional color override. CSS color string ("#FF4D4F", "red",
    # "rgb(255,77,79)"). Applied to bars / lines / area fill / pie base
    # color. For grouped/stacked variants the renderer falls back to its
    # default palette, since multiple series need multiple colors.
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
    preprocess_data: dict,
    language: str,
    custom_instruction: str,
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
        custom_instruction=custom_instruction,
    )
    return {"prompt": clean_up_new_lines(_prompt.get("prompt"))}


@observe(as_type="generation", capture_input=False)
@trace_cost
async def generate_chart(prompt: dict, generator: Any, generator_name: str) -> dict:
    return await generator(prompt=prompt.get("prompt")), generator_name


import re

# Accepts "#RGB", "#RRGGBB", "#RRGGBBAA" hex; rgb()/rgba() functional
# notation; or a short list of CSS color keywords the LLM commonly emits.
# Anything else is dropped to None so we don't pass a malformed string into
# the canvas renderer (which would crash).
_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_RGB_COLOR_RE = re.compile(r"^rgba?\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*(?:,\s*[\d.]+\s*)?\)$")
_NAMED_COLORS = {
    "red", "blue", "green", "yellow", "orange", "purple", "pink",
    "brown", "black", "white", "gray", "grey", "cyan", "magenta",
    "lime", "navy", "teal", "olive", "maroon", "silver", "gold",
    "indigo", "violet", "coral", "salmon", "khaki", "tan", "crimson",
    "turquoise",
}


def _normalize_color(value: Optional[str]) -> Optional[str]:
    if not value or not isinstance(value, str):
        return None
    s = value.strip()
    if not s:
        return None
    if _HEX_COLOR_RE.match(s):
        return s
    if _RGB_COLOR_RE.match(s):
        return s
    if s.lower() in _NAMED_COLORS:
        return s.lower()
    return None


# Map our SmartChart style enum down to the legacy Literal that
# `ChartResult.chart_type` in services/chart.py still enforces. The UI no
# longer reads chart_type for the new pipeline (it reads chart_schema.style),
# but we have to emit a value the Pydantic model accepts or response
# construction throws and the service returns 500.
_LEGACY_CHART_TYPE_BY_STYLE: Dict[str, str] = {
    "BAR": "bar",
    "BAR_HORIZONTAL": "bar",
    "BAR_GROUPED": "grouped_bar",
    "BAR_STACKED": "stacked_bar",
    "LINE": "line",
    "LINE_GROUPED": "multi_line",
    "AREA": "area",
    "PIE": "pie",
    "DONUT": "pie",
    "SCATTER": "",       # no legacy equivalent
    "GEO_POINT": "",
    "CHOROPLETH": "",
}


def to_legacy_chart_type(style: str) -> str:
    """Translate a SmartChart style → the value `ChartResult.chart_type`
    expects. Empty string is the legitimate fallback for styles that have
    no legacy equivalent (scatter, geo, choropleth)."""
    return _LEGACY_CHART_TYPE_BY_STYLE.get(style, "")


def _validate_design(
    design: Dict[str, Any], available_columns: list[str]
) -> Dict[str, Any]:
    """Defensive normalization: even with json_schema constraints, the LLM
    can still hallucinate column names or pick a series_field that doesn't
    exist. Repair what we can; otherwise fall back to deterministic
    defaults so the UI never receives an invalid design.
    """
    cols = set(available_columns)
    style = design.get("style") or "BAR"
    if style not in SMART_CHART_STYLES:
        style = "BAR"

    x_axis = design.get("x_axis") or ""
    y_axis = design.get("y_axis") or ""
    series_field = design.get("series_field") or None

    if x_axis not in cols and available_columns:
        x_axis = available_columns[0]
    if y_axis not in cols and available_columns:
        # Prefer a column distinct from x_axis.
        y_axis = next(
            (c for c in available_columns if c != x_axis), available_columns[0]
        )
    if series_field is not None and series_field not in cols:
        series_field = None
    # Series is required for grouped/stacked variants — drop the variant
    # back to the plain version if we couldn't supply one.
    if style in SERIES_REQUIRED_STYLES and not series_field:
        downgrade = {
            "BAR_GROUPED": "BAR",
            "BAR_STACKED": "BAR",
            "LINE_GROUPED": "LINE",
        }
        style = downgrade.get(style, style)

    aggregation = design.get("aggregation") or "sum"
    if aggregation not in SMART_CHART_AGGREGATIONS:
        aggregation = "sum"

    return {
        "reasoning": design.get("reasoning", "") or "",
        "description": design.get("description", "") or "",
        "style": style,
        "x_axis": x_axis,
        "y_axis": y_axis,
        "aggregation": aggregation,
        "series_field": series_field,
        "color": _normalize_color(design.get("color")),
        "geo_mapping": design.get("geo_mapping"),
    }


@observe(capture_input=False)
def post_process(generate_chart: dict, preprocess_data: dict) -> dict:
    available_columns = list(
        (preprocess_data.get("column_types") or {}).keys()
    )
    try:
        replies = generate_chart.get("replies", [])
        if not replies:
            empty = _validate_design({}, available_columns)
            return {
                "results": {
                    # chart_schema is the JSON column the GraphQL layer
                    # already persists. We reuse it to carry the new
                    # ChartDesign so we don't need a DB migration.
                    "chart_schema": empty,
                    "reasoning": "",
                    # chart_type must satisfy ChartResult.chart_type's narrow
                    # legacy Literal. Map our SmartChart style to the closest
                    # legacy value (the UI reads chart_schema.style anyway).
                    "chart_type": to_legacy_chart_type(empty["style"]),
                }
            }

        raw = orjson.loads(replies[0])
        validated = _validate_design(raw, available_columns)
        # Re-emit the validated design as the chart_schema. UI side reads
        # `style/x_axis/y_axis/aggregation/series_field` directly from this
        # JSON.
        return {
            "results": {
                "chart_schema": validated,
                "reasoning": validated["reasoning"],
                "chart_type": to_legacy_chart_type(validated["style"]),
            }
        }
    except Exception as e:
        logger.exception(f"New chart JSON deserialization failed: {e}")
        empty = _validate_design({}, available_columns)
        return {
            "results": {
                "chart_schema": empty,
                "reasoning": "",
                "chart_type": to_legacy_chart_type(empty["style"]),
            }
        }


NEW_CHART_GENERATION_MODEL_KWARGS = {
    "response_format": {
        "type": "json_schema",
        "json_schema": {
            "name": "new_chart_generation_schema",
            "schema": ChartDesign.model_json_schema(),
        },
    }
}


class NewChartGeneration(BasicPipeline):
    def __init__(
        self,
        llm_provider: LLMProvider,
        **kwargs,
    ):
        self._components = {
            "prompt_builder": PromptBuilder(
                template=new_chart_generation_user_prompt_template
            ),
            "generator": llm_provider.get_generator(
                system_prompt=new_chart_generation_system_prompt,
                generation_kwargs=NEW_CHART_GENERATION_MODEL_KWARGS,
            ),
            "generator_name": llm_provider.get_model(),
            "chart_data_preprocessor": ChartDataPreprocessor(),
        }

        super().__init__(
            AsyncDriver({}, sys.modules[__name__], result_builder=base.DictResult())
        )

    @observe(name="New Chart Generation")
    async def run(
        self,
        query: str,
        sql: str,
        data: dict,
        language: str,
        remove_data_from_chart_schema: bool = True,
        custom_instruction: Optional[str] = None,
    ) -> dict:
        logger.info("New Chart Generation pipeline is running...")
        return await self._pipe.execute(
            ["post_process"],
            inputs={
                "query": query,
                "sql": sql,
                "data": data,
                "language": language,
                "custom_instruction": custom_instruction or "",
                **self._components,
            },
        )
