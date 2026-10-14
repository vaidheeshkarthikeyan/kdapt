import ast
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Optional

import orjson
import tiktoken
from hamilton import base
from hamilton.async_driver import AsyncDriver
from haystack import Document
from haystack.components.builders.prompt_builder import PromptBuilder
from langfuse.decorators import observe
from pydantic import BaseModel

from src.core.pipeline import BasicPipeline
from src.core.provider import DocumentStoreProvider, EmbedderProvider, LLMProvider
from src.pipelines.common import (
    build_table_ddl,
    clean_up_new_lines,
    get_engine_supported_data_type,
)
from src.utils import trace_cost
from src.web.v1.services.ask import AskHistory

logger = logging.getLogger("wren-ai-service")


# KDAPT (Batch 3b): FK-graph expansion adjacency. Side-car JSON maps a
# deployed table name to its likely-joined neighbor tables, distilled from
# the SAME_NAME-overlap analysis at index time (see
# DBaccess/generate_fk_adjacency.py). Used to surface FK-isolate tables
# that dense retrieval misses but that are structurally adjacent to tables
# we did retrieve.
#
# Path defaults to /app/data/fk_adjacency.json (bind-mounted from host's
# data/ dir). Override with KDAPT_FK_ADJACENCY_PATH.
def _load_fk_adjacency() -> dict[str, list[str]]:
    raw_path = os.environ.get(
        "KDAPT_FK_ADJACENCY_PATH", "/app/data/fk_adjacency.json"
    )
    p = Path(raw_path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            logger.warning(
                f"[KDAPT] fk_adjacency at {raw_path} is not a JSON object; ignoring"
            )
            return {}
        # Normalize values to lists of strings
        adj: dict[str, list[str]] = {}
        for k, v in data.items():
            if not isinstance(k, str) or not isinstance(v, list):
                continue
            adj[k] = [n for n in v if isinstance(n, str)]
        total_edges = sum(len(v) for v in adj.values())
        logger.info(
            f"[KDAPT] loaded FK adjacency for {len(adj)} tables "
            f"({total_edges} directed edges) from {raw_path}"
        )
        return adj
    except Exception as e:
        logger.warning(
            f"[KDAPT] failed to load fk_adjacency from {raw_path}: {e!r}"
        )
        return {}


_FK_ADJACENCY = _load_fk_adjacency()
_FK_EXPANSION_CAP = 30  # max neighbors added per query


table_columns_selection_system_prompt = """
### TASK ###
You are a highly skilled data analyst. Your goal is to examine the provided database schema, interpret the posed question, and identify the specific tables and columns required to construct an accurate SQL query.

The database schema includes tables, columns, primary keys, foreign keys, relationships, and any relevant constraints.

### INSTRUCTIONS ###
1. Carefully analyze the schema and identify the essential tables and columns needed to answer the question.
2. For each table, provide a clear and concise reasoning for why specific columns are selected.
3. List each reason as part of a step-by-step chain of thought, justifying the inclusion of each column.
4. If a "." is included in columns, put the name before the first dot into chosen columns.
5. The number of columns chosen must match the number of reasoning.
6. Final chosen columns must be only column names, don't prefix it with table names.
7. If the chosen column is a child column of a STRUCT type column, choose the parent column instead of the child column.

### FINAL ANSWER FORMAT ###
Please provide your response as a JSON object, structured as follows:

{
    "results": [
        {
            "table_selection_reason": "Reason for selecting tablename1",
            "table_contents": {
              "chain_of_thought_reasoning": [
                  "Reason 1 for selecting column1",
                  "Reason 2 for selecting column2",
                  ...
              ],
              "columns": ["column1", "column2", ...]
            },
            "table_name":"tablename1",
        },
        {
            "table_selection_reason": "Reason for selecting tablename2",
            "table_contents":
            {
              "chain_of_thought_reasoning": [
                  "Reason 1 for selecting column1",
                  "Reason 2 for selecting column2",
                  ...
              ],
              "columns": ["column1", "column2", ...]
            },
            "table_name":"tablename2"
        },
        ...
    ]
}

### ADDITIONAL NOTES ###
- Each table key must list only the columns relevant to answering the question.
- Provide a reasoning list (`chain_of_thought_reasoning`) for each table, explaining why each column is necessary.
- Provide the reason of selecting the table in (`table_selection_reason`) for each table.
- Be logical, concise, and ensure the output strictly follows the required JSON format.
- Use table name used in the "Create Table" statement, don't use "alias".
- Match Column names with the definition in the "Create Table" statement.
- Match Table names with the definition in the "Create Table" statement.

Good luck!

"""

table_columns_selection_user_prompt_template = """
### Database Schema ###

{% for db_schema in db_schemas %}
    {{ db_schema }}
{% endfor %}

### INPUT ###
{{ question }}
"""


# KDAPT (Batch 3a): lightweight table-selector prompts. Sits between Qdrant
# table_retrieval (top-50 candidates) and dbschema_retrieval (column-level
# DDL fetch). Input is just table names + brief descriptions + column hints
# -- a few thousand tokens, well within any TPM. Lets a more selective
# downstream column-pruner work on a sane subset.
table_selection_system_prompt = """### TASK ###
You are a database schema analyst. Given a user question and a list of
candidate tables (each with a brief description and a few column names),
select EVERY table whose data the SQL answer would need to reference.

### INSTRUCTIONS ###
1. Read each candidate's description carefully -- it tells you what the
   table represents in business terms. Trust the description over name
   guesses; descriptions are written by people who know the data.
2. For NARROW questions (one fact, one aggregate, one entity), select
   only the tables strictly needed.
3. For BROAD or MULTI-ENTITY questions (uses "and", commas, "every kind
   of", "including", "plus", "along with", "for each", "all",
   "comprehensive", "complete", "full", "360", "dashboard", "report"),
   select EVERY table whose description matches an entity, transaction
   type, or domain the user enumerated. If the user names N distinct
   things, your answer should include at least N tables. Under-picking on
   a broad question is a hallucination, not an optimization.
4. SIBLING TABLES. If the user references a family ("header and lines",
   "every kind of X", "all transactions"), include every sibling whose
   description fits that family -- including header/line pairs, open vs.
   settled, journal vs. line, etc. Read the descriptions to identify
   siblings; do not rely on naming conventions.
5. Include lookup / join tables when their description indicates they
   classify or relate the chosen entities (groups, payment terms,
   calendars, tax setup) and the question references them.
6. Do NOT include a table whose description is unrelated to the question.
7. Use the EXACT table name strings from the candidates list. Do not
   invent names that aren't in the list.

### OUTPUT FORMAT ###
Respond with valid JSON only:
{
  "selected_tables": ["TableName1", "TableName2", ...]
}
"""


table_selection_user_prompt_template = """
### Question ###
{{ query }}

### Candidate Tables ###
{% for c in candidates %}
- {{ c.name }} -- {{ c.description }}{% if c.columns %} [columns: {{ c.columns }}]{% endif %}
{% endfor %}
"""


def _build_metric_ddl(content: dict) -> str:
    columns_ddl = [
        f"{column['comment']}{column['name']} {get_engine_supported_data_type(column['data_type'])}"
        for column in content["columns"]
        if column["data_type"].lower()
        != "unknown"  # quick fix: filtering out UNKNOWN column type
    ]

    return (
        f"{content['comment']}CREATE TABLE {content['name']} (\n  "
        + ",\n  ".join(columns_ddl)
        + "\n);"
    )


def _build_view_ddl(content: dict) -> str:
    return (
        f"{content['comment']}CREATE VIEW {content['name']}\nAS {content['statement']}"
    )


## Start of Pipeline
@observe(capture_input=False, capture_output=False)
async def embedding(query: str, embedder: Any, histories: list[AskHistory]) -> dict:
    if query:
        if histories:
            previous_query_summaries = [history.question for history in histories]
        else:
            previous_query_summaries = []

        query = "\n".join(previous_query_summaries) + "\n" + query

        return await embedder.run(query)
    else:
        return {}


@observe(capture_input=False)
async def table_retrieval(
    embedding: dict, project_id: str, tables: list[str], table_retriever: Any
) -> dict:
    # KDAPT multi-model: REFUSE to retrieve without a project_id. The
    # legacy `if project_id: append filter` pattern silently dropped the
    # project filter when project_id was None/empty, returning TABLE_DESC
    # chunks from EVERY project mixed together — the LLM then "saw" all
    # projects' tables. Fail-loud instead.
    import logging
    _logger = logging.getLogger("wren-ai-service")
    _logger.info(
        f"[KDAPT] db_schema table_retrieval: project_id={project_id!r}"
    )
    if not project_id:
        _logger.warning(
            "[KDAPT] db_schema table_retrieval called without project_id "
            "— returning empty (would otherwise leak all projects' tables)."
        )
        return {"documents": []}

    filters = {
        "operator": "AND",
        "conditions": [
            {"field": "type", "operator": "==", "value": "TABLE_DESCRIPTION"},
            {"field": "project_id", "operator": "==", "value": project_id},
        ],
    }

    if embedding:
        return await table_retriever.run(
            query_embedding=embedding.get("embedding"),
            filters=filters,
        )
    else:
        filters["conditions"].append(
            {"field": "name", "operator": "in", "value": tables}
        )

        return await table_retriever.run(
            query_embedding=[],
            filters=filters,
        )


@observe(capture_input=False)
async def fk_expansion(
    table_retrieval: dict,
    project_id: str,
    enable_fk_expansion: bool,
    table_retriever: Any,
) -> dict:
    """KDAPT (Batch 3b): augment dense top-K with FK-adjacent tables.

    Some required tables are FK-isolates from the perspective of dense
    embedding retrieval -- their description doesn't lexically match the
    question and they're outvoted by the dominant FK component. But they
    *are* structurally close to tables we did retrieve. This node looks at
    each retrieved table's likely-joined neighbors (from the side-car
    adjacency map distilled at index time) and pulls in those neighbor
    documents from Qdrant so the selector can consider them.

    Pass-through when the flag is off, when there's no project_id (multi-
    tenant safety), when there's no adjacency loaded, or when nothing new
    would be added.
    """
    documents = table_retrieval.get("documents", [])

    if not enable_fk_expansion or not project_id or not _FK_ADJACENCY or not documents:
        return {"documents": documents}

    # Tables already in the candidate set
    already: set[str] = set()
    for doc in documents:
        try:
            content = ast.literal_eval(doc.content)
        except Exception:
            continue
        n = content.get("name")
        if n:
            already.add(n)

    if not already:
        return {"documents": documents}

    # 1-hop FK neighbors not already present, deduplicated, capped
    neighbors_to_fetch: list[str] = []
    seen: set[str] = set()
    for name in already:
        for nbr in _FK_ADJACENCY.get(name, ()):
            if nbr in already or nbr in seen:
                continue
            seen.add(nbr)
            neighbors_to_fetch.append(nbr)
            if len(neighbors_to_fetch) >= _FK_EXPANSION_CAP:
                break
        if len(neighbors_to_fetch) >= _FK_EXPANSION_CAP:
            break

    if not neighbors_to_fetch:
        logger.info("[KDAPT] fk_expansion: no FK-adjacent neighbors outside the candidate set")
        return {"documents": documents}

    # Pull those neighbors' TABLE_DESCRIPTION docs from Qdrant.
    filters = {
        "operator": "AND",
        "conditions": [
            {"field": "type", "operator": "==", "value": "TABLE_DESCRIPTION"},
            {"field": "project_id", "operator": "==", "value": project_id},
            {"field": "name", "operator": "in", "value": neighbors_to_fetch},
        ],
    }
    try:
        result = await table_retriever.run(query_embedding=[], filters=filters)
        extra_docs = result.get("documents", []) or []
    except Exception as e:
        logger.warning(
            f"[KDAPT] fk_expansion: Qdrant fetch failed; passing through: {e!r}"
        )
        return {"documents": documents}

    if not extra_docs:
        logger.info(
            f"[KDAPT] fk_expansion: requested {len(neighbors_to_fetch)} neighbors "
            "but Qdrant returned none (they may not exist for this project)"
        )
        return {"documents": documents}

    logger.info(
        f"[KDAPT] fk_expansion: {len(already)} retrieved + {len(extra_docs)} FK neighbors "
        f"= {len(documents) + len(extra_docs)} candidates "
        f"(neighbors: {', '.join(n.replace('AX_DB_', '') for n in neighbors_to_fetch[:6])}"
        f"{f', +{len(neighbors_to_fetch) - 6}' if len(neighbors_to_fetch) > 6 else ''})"
    )
    return {"documents": documents + extra_docs}


@observe(capture_input=False)
async def table_selection(
    fk_expansion: dict,
    query: str,
    histories: list[AskHistory],
    enable_table_selection: bool,
    table_selection_generator: Any,
    table_selection_prompt_builder: PromptBuilder,
) -> dict:
    """KDAPT (Batch 3a): lightweight LLM table-selector between
    `table_retrieval` and `dbschema_retrieval`.

    Reduces the top-K candidates from Qdrant down to just the tables the
    question actually references. Input is small (names + descriptions +
    column hints), so it fits in any TPM. Returns the SAME shape as
    `table_retrieval` so downstream nodes don't change.

    Pass-through (returns input verbatim) when:
      - the flag is off
      - there are no candidates
      - the LLM call fails
      - the LLM emits zero or all-unmatched table names
    """
    documents = fk_expansion.get("documents", [])

    if not enable_table_selection or not documents:
        return {"documents": documents}

    # Build compact (name, description, columns) candidates from the
    # table_description payloads stored in Qdrant.
    candidates = []
    for doc in documents:
        try:
            content = ast.literal_eval(doc.content)
        except Exception:
            continue
        name = content.get("name")
        if not name:
            continue
        candidates.append({
            "name": name,
            "description": (content.get("description") or "").strip()[:300],
            "columns": (content.get("columns") or "")[:200],
        })

    if not candidates:
        return {"documents": documents}

    # Combine recent history with the current query so follow-ups still pick
    # the right table family.
    user_query = query
    if histories:
        prior = " ".join(getattr(h, "question", "") for h in histories[-3:] if getattr(h, "question", ""))
        if prior:
            user_query = f"{prior}\n{query}".strip()

    logger.info(
        f"[KDAPT] table_selection invoking LLM on {len(candidates)} candidates"
    )

    try:
        prompt = table_selection_prompt_builder.run(
            query=user_query,
            candidates=candidates,
        )
        result = await table_selection_generator(prompt=prompt.get("prompt"))
        reply = result["replies"][0]
        parsed = orjson.loads(reply)
        selected_names = {n for n in parsed.get("selected_tables", []) if isinstance(n, str)}
    except Exception as e:
        logger.warning(
            f"[KDAPT] table_selection LLM call failed; passing all candidates through: {e!r}"
        )
        return {"documents": documents}

    if not selected_names:
        logger.warning(
            "[KDAPT] table_selection returned empty selection; passing all candidates through"
        )
        return {"documents": documents}

    filtered = []
    for doc in documents:
        try:
            content = ast.literal_eval(doc.content)
        except Exception:
            continue
        if content.get("name") in selected_names:
            filtered.append(doc)

    if not filtered:
        logger.warning(
            "[KDAPT] table_selection produced no matches against candidates; passing all through"
        )
        return {"documents": documents}

    logger.info(
        f"[KDAPT] table_selection narrowed {len(documents)} -> {len(filtered)} tables"
    )
    return {"documents": filtered}


@observe(capture_input=False)
async def dbschema_retrieval(
    table_selection: dict, project_id: str, dbschema_retriever: Any
) -> list[Document]:
    # KDAPT multi-model: same fail-loud pattern as table_retrieval above —
    # return empty rather than scan TABLE_SCHEMA chunks across all
    # projects when project_id is missing.
    import logging
    _logger = logging.getLogger("wren-ai-service")
    _logger.info(
        f"[KDAPT] db_schema dbschema_retrieval: project_id={project_id!r} "
        f"input_table_count={len(table_selection.get('documents', []))}"
    )
    if not project_id:
        _logger.warning(
            "[KDAPT] db_schema dbschema_retrieval called without project_id "
            "— returning empty (would otherwise leak all projects' schemas)."
        )
        return []

    tables = table_selection.get("documents", [])
    table_names = []
    for table in tables:
        content = ast.literal_eval(table.content)
        table_names.append(content["name"])

    table_name_conditions = [
        {"field": "name", "operator": "==", "value": table_name}
        for table_name in table_names
    ]

    if table_name_conditions:
        filters = {
            "operator": "AND",
            "conditions": [
                {"field": "type", "operator": "==", "value": "TABLE_SCHEMA"},
                {"operator": "OR", "conditions": table_name_conditions},
                {"field": "project_id", "operator": "==", "value": project_id},
            ],
        }

        results = await dbschema_retriever.run(query_embedding=[], filters=filters)
        _logger.info(
            f"[KDAPT] db_schema dbschema_retrieval: project_id={project_id!r} "
            f"→ returned {len(results.get('documents', []))} docs"
        )
        return results["documents"]

    return []


@observe()
def construct_db_schemas(dbschema_retrieval: list[Document]) -> list[dict]:
    db_schemas = {}
    for document in dbschema_retrieval:
        content = ast.literal_eval(document.content)
        if content["type"] == "TABLE":
            if document.meta["name"] not in db_schemas:
                db_schemas[document.meta["name"]] = content
            else:
                db_schemas[document.meta["name"]] = {
                    **content,
                    "columns": db_schemas[document.meta["name"]].get("columns", []),
                }
        elif content["type"] == "TABLE_COLUMNS":
            if document.meta["name"] not in db_schemas:
                db_schemas[document.meta["name"]] = {"columns": content["columns"]}
            else:
                if "columns" not in db_schemas[document.meta["name"]]:
                    db_schemas[document.meta["name"]]["columns"] = content["columns"]
                else:
                    db_schemas[document.meta["name"]]["columns"] += content["columns"]

    # remove incomplete schemas
    db_schemas = {k: v for k, v in db_schemas.items() if "type" in v and "columns" in v}

    return list(db_schemas.values())


@observe(capture_input=False)
def check_using_db_schemas_without_pruning(
    construct_db_schemas: list[dict],
    dbschema_retrieval: list[Document],
    encoding: tiktoken.Encoding,
    enable_column_pruning: bool,
    context_window_size: int,
) -> dict:
    retrieval_results = []
    has_calculated_field = False
    has_metric = False
    has_json_field = False

    for table_schema in construct_db_schemas:
        if table_schema["type"] == "TABLE":
            ddl, _has_calculated_field, _has_json_field = build_table_ddl(table_schema)
            retrieval_results.append(
                {
                    "table_name": table_schema["name"],
                    "table_ddl": ddl,
                }
            )
            if _has_calculated_field:
                has_calculated_field = True
            if _has_json_field:
                has_json_field = True

    for document in dbschema_retrieval:
        content = ast.literal_eval(document.content)

        if content["type"] == "METRIC":
            retrieval_results.append(
                {
                    "table_name": content["name"],
                    "table_ddl": _build_metric_ddl(content),
                }
            )
            has_metric = True
        elif content["type"] == "VIEW":
            retrieval_results.append(
                {
                    "table_name": content["name"],
                    "table_ddl": _build_view_ddl(content),
                }
            )

    table_ddls = [
        retrieval_result["table_ddl"] for retrieval_result in retrieval_results
    ]
    _token_count = len(encoding.encode(" ".join(table_ddls)))
    if _token_count > context_window_size or enable_column_pruning:
        return {
            "db_schemas": [],
            "tokens": _token_count,
            "has_calculated_field": has_calculated_field,
            "has_metric": has_metric,
            "has_json_field": has_json_field,
        }

    return {
        "db_schemas": retrieval_results,
        "tokens": _token_count,
        "has_calculated_field": has_calculated_field,
        "has_metric": has_metric,
        "has_json_field": has_json_field,
    }


@observe(capture_input=False)
def prompt(
    query: str,
    construct_db_schemas: list[dict],
    prompt_builder: PromptBuilder,
    check_using_db_schemas_without_pruning: dict,
    histories: list[AskHistory],
) -> dict:
    if not check_using_db_schemas_without_pruning["db_schemas"]:
        db_schemas = [
            build_table_ddl(construct_db_schema)[0]
            for construct_db_schema in construct_db_schemas
        ]

        previous_query_summaries = (
            [history.question for history in histories] if histories else []
        )

        query = "\n".join(previous_query_summaries) + "\n" + query

        _prompt = prompt_builder.run(question=query, db_schemas=db_schemas)
        return {"prompt": clean_up_new_lines(_prompt.get("prompt"))}
    else:
        return {}


@observe(as_type="generation", capture_input=False)
@trace_cost
async def filter_columns_in_tables(
    prompt: dict, table_columns_selection_generator: Any, generator_name: str
) -> dict:
    if prompt:
        return await table_columns_selection_generator(
            prompt=prompt.get("prompt")
        ), generator_name
    else:
        return {}, generator_name


@observe()
def construct_retrieval_results(
    check_using_db_schemas_without_pruning: dict,
    filter_columns_in_tables: dict,
    construct_db_schemas: list[dict],
    dbschema_retrieval: list[Document],
) -> dict[str, Any]:
    if filter_columns_in_tables:
        columns_and_tables_needed = orjson.loads(
            filter_columns_in_tables["replies"][0]
        )["results"]

        # we need to change the below code to match the new schema of structured output
        # the objective of this loop is to change the structure of JSON to match the needed format
        #
        # KDAPT: defensive parsing. With larger table_retrieval_size (e.g. 50)
        # the cheap-tier pruner LLM occasionally emits entries missing
        # `table_name` or `table_contents`. Skip those rather than KeyError
        # the entire request. Original loop assumed every entry was well-formed.
        reformated_json = {}
        for table in columns_and_tables_needed:
            if not isinstance(table, dict):
                continue
            name = table.get("table_name")
            contents = table.get("table_contents")
            if not name or contents is None:
                continue
            reformated_json[name] = contents
        columns_and_tables_needed = reformated_json
        tables = set(columns_and_tables_needed.keys())

        # KDAPT: the indexer stores TABLE-content names as the *quoted* physical
        # form (e.g. '"AX_DB_CustTable"' -- literal double-quotes baked into the
        # string by db_schema.py:_physical_table_name). The pruner LLM, reading
        # the DDL, emits the *unquoted* form ("AX_DB_CustTable"). Without
        # normalization, every `name in tables` check below fails and the
        # pruning path silently produces zero retrieval_results -> NO_RELEVANT_DATA.
        # Strip surrounding double-quotes when matching.
        def _strip_q(s):
            if isinstance(s, str) and len(s) >= 2 and s[0] == '"' and s[-1] == '"':
                return s[1:-1]
            return s

        retrieval_results = []
        has_calculated_field = False
        has_metric = False
        has_json_field = False

        for table_schema in construct_db_schemas:
            schema_name_canonical = _strip_q(table_schema["name"])
            if table_schema["type"] == "TABLE" and schema_name_canonical in tables:
                ddl, _has_calculated_field, _has_json_field = build_table_ddl(
                    table_schema,
                    columns=set(
                        columns_and_tables_needed[schema_name_canonical]["columns"]
                    ),
                    tables=tables,
                )
                if _has_calculated_field:
                    has_calculated_field = True
                if _has_json_field:
                    has_json_field = True

                retrieval_results.append(
                    {
                        "table_name": table_schema["name"],
                        "table_ddl": ddl,
                    }
                )

        for document in dbschema_retrieval:
            if document.meta["name"] in columns_and_tables_needed:
                content = ast.literal_eval(document.content)

                if content["type"] == "METRIC":
                    retrieval_results.append(
                        {
                            "table_name": content["name"],
                            "table_ddl": _build_metric_ddl(content),
                        }
                    )
                    has_metric = True
                elif content["type"] == "VIEW":
                    retrieval_results.append(
                        {
                            "table_name": content["name"],
                            "table_ddl": _build_view_ddl(content),
                        }
                    )

        return {
            "retrieval_results": retrieval_results,
            "has_calculated_field": has_calculated_field,
            "has_metric": has_metric,
            "has_json_field": has_json_field,
        }
    else:
        retrieval_results = check_using_db_schemas_without_pruning["db_schemas"]

        return {
            "retrieval_results": retrieval_results,
            "has_calculated_field": check_using_db_schemas_without_pruning[
                "has_calculated_field"
            ],
            "has_metric": check_using_db_schemas_without_pruning["has_metric"],
            "has_json_field": check_using_db_schemas_without_pruning["has_json_field"],
        }


## End of Pipeline
class MatchingTableContents(BaseModel):
    chain_of_thought_reasoning: list[str]
    columns: list[str]


class MatchingTable(BaseModel):
    table_name: str
    table_contents: MatchingTableContents
    table_selection_reason: str


class RetrievalResults(BaseModel):
    results: list[MatchingTable]


RETRIEVAL_MODEL_KWARGS = {
    "response_format": {
        "type": "json_schema",
        "json_schema": {
            "name": "retrieval_schema",
            "schema": RetrievalResults.model_json_schema(),
        },
    }
}


# KDAPT (Batch 3a): structured output for the table-selection stage.
class TableSelectionResult(BaseModel):
    selected_tables: list[str]


TABLE_SELECTION_MODEL_KWARGS = {
    "response_format": {
        "type": "json_schema",
        "json_schema": {
            "name": "table_selection_schema",
            "schema": TableSelectionResult.model_json_schema(),
        },
    }
}


class DbSchemaRetrieval(BasicPipeline):
    def __init__(
        self,
        llm_provider: LLMProvider,
        embedder_provider: EmbedderProvider,
        document_store_provider: DocumentStoreProvider,
        table_retrieval_size: int = 10,
        table_column_retrieval_size: int = 100,
        **kwargs,
    ):
        self._components = {
            "embedder": embedder_provider.get_text_embedder(),
            "table_retriever": document_store_provider.get_retriever(
                document_store_provider.get_store(dataset_name="table_descriptions"),
                top_k=table_retrieval_size,
            ),
            "dbschema_retriever": document_store_provider.get_retriever(
                document_store_provider.get_store(),
                top_k=table_column_retrieval_size,
            ),
            "table_columns_selection_generator": llm_provider.get_generator(
                system_prompt=table_columns_selection_system_prompt,
                generation_kwargs=RETRIEVAL_MODEL_KWARGS,
            ),
            "generator_name": llm_provider.get_model(),
            "prompt_builder": PromptBuilder(
                template=table_columns_selection_user_prompt_template
            ),
            # KDAPT (Batch 3a): table-selector components.
            "table_selection_generator": llm_provider.get_generator(
                system_prompt=table_selection_system_prompt,
                generation_kwargs=TABLE_SELECTION_MODEL_KWARGS,
            ),
            "table_selection_prompt_builder": PromptBuilder(
                template=table_selection_user_prompt_template
            ),
        }

        # for the first time, we need to load the encodings
        _model = llm_provider.get_model()
        if "gpt-4o" in _model or "gpt-4o-mini" in _model:
            _encoding = tiktoken.get_encoding("o200k_base")
        else:
            _encoding = tiktoken.get_encoding("cl100k_base")

        self._configs = {
            "encoding": _encoding,
            "context_window_size": llm_provider.get_context_window_size(),
        }

        super().__init__(
            AsyncDriver({}, sys.modules[__name__], result_builder=base.DictResult())
        )

    @observe(name="Ask Retrieval")
    async def run(
        self,
        query: str = "",
        tables: Optional[list[str]] = None,
        project_id: Optional[str] = None,
        histories: Optional[list[AskHistory]] = None,
        enable_column_pruning: bool = False,
        enable_table_selection: bool = False,
        enable_fk_expansion: bool = False,
    ):
        logger.info("Ask Retrieval pipeline is running...")
        return await self._pipe.execute(
            ["construct_retrieval_results"],
            inputs={
                "query": query,
                "tables": tables,
                "project_id": project_id or "",
                "histories": histories or [],
                "enable_column_pruning": enable_column_pruning,
                "enable_table_selection": enable_table_selection,
                "enable_fk_expansion": enable_fk_expansion,
                **self._components,
                **self._configs,
            },
        )
