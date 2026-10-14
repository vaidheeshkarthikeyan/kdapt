"""
SQL Expression generator pipeline.

Given a plain-English description, the columns of a source model, and the
project's data source, produce a single SQL value-expression suitable for
storing as a calculated field's customExpression in the WrenAI MDL.
"""
import logging
import sys
from typing import Any, List

import orjson
from hamilton import base
from hamilton.async_driver import AsyncDriver
from haystack.components.builders.prompt_builder import PromptBuilder
from langfuse.decorators import observe
from pydantic import BaseModel

from src.core.pipeline import BasicPipeline
from src.core.provider import LLMProvider
from src.pipelines.common import clean_up_new_lines
from src.utils import trace_cost
from src.utils.prompt_loader import load_prompt

logger = logging.getLogger("wren-ai-service")


_SQL_EXPRESSION_SYSTEM_FALLBACK = """
You are a SQL expression assistant. Given a description and a column list,
produce a single SQL value-expression. Output ONLY a JSON object:
{"expression": "<sql>"}
"""

sql_expression_system_prompt = load_prompt(
    "generation/sql_expression_system.txt",
    fallback=_SQL_EXPRESSION_SYSTEM_FALLBACK,
)

_DIALECT_NOTES = {
    "postgres": (
        "Target dialect: PostgreSQL.\n"
        "Allowed and encouraged: LOWER, UPPER, TRIM, INITCAP, SPLIT_PART, POSITION,\n"
        "REGEXP_REPLACE(col, pattern, repl, 'g'), REGEXP_MATCH(col, pattern),\n"
        "DATE_TRUNC('month', col), EXTRACT(YEAR FROM col), `col::numeric`,\n"
        "CASE WHEN, COALESCE, NULLIF, GREATEST, LEAST, jsonb operators ->/->>/#>>.\n"
    ),
    "mysql": (
        "Target dialect: MySQL.\n"
        "Use UPPER, LOWER, TRIM, SUBSTRING_INDEX, REGEXP_REPLACE, DATE_FORMAT,\n"
        "YEAR(), MONTH(), DAY(), CAST(col AS UNSIGNED|SIGNED|DECIMAL|DATE).\n"
        "Avoid Postgres-only operators (`::cast`, jsonb, generate_series).\n"
    ),
    "oracle": (
        "Target dialect: Oracle.\n"
        "Use UPPER, LOWER, TRIM, SUBSTR, INSTR, REGEXP_REPLACE, REGEXP_SUBSTR,\n"
        "TO_CHAR(date, 'YYYY-MM-DD'), TO_DATE, TO_NUMBER, EXTRACT(YEAR FROM col),\n"
        "TRUNC(col, 'MM'). Use single quotes for strings; do not use ILIKE; do\n"
        "not use `::cast` syntax.\n"
    ),
    "bigquery": (
        "Target dialect: BigQuery (Google Standard SQL).\n"
        "Use LOWER, UPPER, TRIM, REGEXP_REPLACE, REGEXP_EXTRACT, SAFE_CAST,\n"
        "FORMAT_DATE, EXTRACT(YEAR FROM col), DATE_TRUNC(col, MONTH).\n"
        "Avoid Postgres-only operators (`::cast`, jsonb, ILIKE).\n"
    ),
    "snowflake": (
        "Target dialect: Snowflake.\n"
        "Use LOWER, UPPER, TRIM, IFF, IFNULL, COALESCE, REGEXP_REPLACE,\n"
        "DATE_TRUNC('month', col), EXTRACT, TRY_CAST, TRY_TO_NUMBER, etc.\n"
    ),
    "duckdb": (
        "Target dialect: DuckDB. PostgreSQL-style is mostly compatible.\n"
        "Use LOWER, UPPER, TRIM, REGEXP_REPLACE, EXTRACT, DATE_TRUNC, CASE WHEN.\n"
    ),
    "trino": (
        "Target dialect: Trino / Presto.\n"
        "Use LOWER, UPPER, TRIM, REGEXP_REPLACE, REGEXP_EXTRACT, DATE_FORMAT,\n"
        "EXTRACT(YEAR FROM col), DATE_TRUNC('month', col), TRY_CAST.\n"
    ),
    "sqlserver": (
        "Target dialect: Microsoft SQL Server.\n"
        "Use UPPER, LOWER, LTRIM, RTRIM, CHARINDEX, SUBSTRING, REPLACE,\n"
        "DATEPART(YEAR, col), CAST/TRY_CAST, ISNULL, COALESCE.\n"
    ),
}


def _dialect_note(name: str) -> str:
    key = (name or "").strip().lower().replace("-", "").replace("_", "")
    aliases = {
        "postgres": "postgres",
        "postgresql": "postgres",
        "pg": "postgres",
        "mysql": "mysql",
        "mariadb": "mysql",
        "oracle": "oracle",
        "ora": "oracle",
        "bigquery": "bigquery",
        "bq": "bigquery",
        "snowflake": "snowflake",
        "duckdb": "duckdb",
        "trino": "trino",
        "presto": "trino",
        "sqlserver": "sqlserver",
        "mssql": "sqlserver",
    }
    return _DIALECT_NOTES.get(
        aliases.get(key, key),
        f"Target dialect: {name}. Use ANSI-SQL idioms unless you know the dialect supports more.",
    )


sql_expression_user_prompt_template = """
### TARGET DIALECT ###
{{ dialect_note }}

### AVAILABLE COLUMNS ###
{% for c in columns %}- "{{ c.name }}" {{ c.type }}{% if c.description %}  -- {{ c.description }}{% endif %}
{% endfor %}

### MODEL ###
Owning model name: {{ model_name }}

### USER'S DESCRIPTION ###
{{ description }}

Return one JSON object with a single SQL value-expression.
"""


## Start of Pipeline
@observe(capture_input=False)
def prompt(
    description: str,
    columns: List[dict],
    model_name: str,
    data_source: str,
    prompt_builder: PromptBuilder,
) -> dict:
    _prompt = prompt_builder.run(
        description=description,
        columns=columns,
        model_name=model_name,
        dialect_note=_dialect_note(data_source),
    )
    return {"prompt": clean_up_new_lines(_prompt.get("prompt"))}


@observe(as_type="generation", capture_input=False)
@trace_cost
async def generate_sql_expression(
    prompt: dict, generator: Any, generator_name: str
) -> dict:
    return await generator(prompt=prompt.get("prompt")), generator_name


@observe(capture_input=False)
def post_process(generate_sql_expression: dict) -> dict:
    raw = generate_sql_expression.get("replies")[0]
    try:
        parsed = orjson.loads(raw)
    except Exception:
        # Try to recover: strip code fences / whitespace and retry.
        cleaned = raw.strip().strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
        parsed = orjson.loads(cleaned)
    return {
        "expression": (parsed.get("expression") or "").strip(),
        "reason": parsed.get("reason"),
    }


## End of Pipeline


class SQLExpressionResult(BaseModel):
    expression: str
    reason: str | None = None


SQL_EXPRESSION_MODEL_KWARGS = {
    "response_format": {
        "type": "json_schema",
        "json_schema": {
            "name": "sql_expression_result",
            "schema": SQLExpressionResult.model_json_schema(),
        },
    }
}


class SQLExpression(BasicPipeline):
    def __init__(
        self,
        llm_provider: LLMProvider,
        **_,
    ):
        # Render the system prompt with the data_source variable resolved at
        # call time, by using the user template only — the system prompt
        # contains the {{data_source}} placeholder so it must be templated too.
        self._components = {
            "generator": llm_provider.get_generator(
                system_prompt=sql_expression_system_prompt,
                generation_kwargs=SQL_EXPRESSION_MODEL_KWARGS,
            ),
            "generator_name": llm_provider.get_model(),
            "prompt_builder": PromptBuilder(
                template=sql_expression_user_prompt_template,
            ),
        }

        super().__init__(
            AsyncDriver({}, sys.modules[__name__], result_builder=base.DictResult())
        )

    @observe(name="SQL Expression Generation")
    async def run(
        self,
        description: str,
        columns: List[dict],
        model_name: str,
        data_source: str,
    ):
        logger.info(
            "SQL Expression pipeline running for model=%s, data_source=%s",
            model_name,
            data_source,
        )
        return await self._pipe.execute(
            ["post_process"],
            inputs={
                "description": description,
                "columns": columns,
                "model_name": model_name,
                "data_source": data_source,
                **self._components,
            },
        )
