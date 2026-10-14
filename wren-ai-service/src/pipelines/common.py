import logging
import re
from typing import Any, List, Optional, Tuple

from haystack import Document, component

logger = logging.getLogger("wren-ai-service")

# KDAPT multi-model sentinel: prints once when module is loaded. If you
# don't see this line in wren-ai-service startup logs, the new code isn't
# loaded — the hot-mount in docker-compose may not be picking up changes.
# Try `docker-compose restart wren-ai-service` after editing source.
logger.info(
    "[KDAPT-SENTINEL] pipelines/common.py loaded — multi-model "
    "retrieve_metadata fix active (refuses unfiltered scan)."
)


def get_engine_supported_data_type(data_type: str) -> str:
    """
    This function makes sure downstream ai pipeline get column data types in a format that is supported by the data engine.
    """
    match data_type.upper():
        case "BPCHAR" | "NAME" | "UUID" | "INET":
            return "VARCHAR"
        case "OID":
            return "INT"
        case "BIGNUMERIC":
            return "NUMERIC"
        case "BYTES":
            return "BYTEA"
        case "DATETIME":
            return "TIMESTAMP"
        case "FLOAT64":
            return "DOUBLE"
        case "INT64":
            return "BIGINT"
        case _:
            return data_type.upper()


def build_table_ddl(
    content: dict, columns: Optional[set[str]] = None, tables: Optional[set[str]] = None
) -> Tuple[str, bool, bool]:
    columns_ddl = []
    has_calculated_field = False
    has_json_field = False

    for column in content["columns"]:
        if column["type"] == "COLUMN":
            if (
                (not columns or (columns and column["name"] in columns))
                and column["data_type"].lower()
                != "unknown"  # quick fix: filtering out UNKNOWN column type
            ):
                if "This column is a Calculated Field" in column["comment"]:
                    has_calculated_field = True
                if column["data_type"].lower() == "json":
                    has_json_field = True
                column_ddl = f"{column['comment']}{column['name']} {get_engine_supported_data_type(column['data_type'])}"
                if column["is_primary_key"]:
                    column_ddl += " PRIMARY KEY"
                columns_ddl.append(column_ddl)
        elif column["type"] == "FOREIGN_KEY":
            if not tables or (tables and set(column["tables"]).issubset(tables)):
                columns_ddl.append(f"{column['comment']}{column['constraint']}")

    return (
        (
            f"{content['comment']}CREATE TABLE {content['name']} (\n  "
            + ",\n  ".join(columns_ddl)
            + "\n);"
        ),
        has_calculated_field,
        has_json_field,
    )


async def retrieve_metadata(project_id: str, retriever) -> dict[str, Any]:
    # KDAPT multi-model diagnostic: log every call with the project_id so we
    # can verify the request is correctly scoped end-to-end. If you don't
    # see this line in the wren-ai-service logs during an ask, either the
    # container didn't pick up the new code or the ask flow is bypassing
    # this function entirely.
    logger.info(
        f"[KDAPT] retrieve_metadata: project_id={project_id!r} type={type(project_id).__name__}"
    )

    # REFUSE to query without a project_id. The previous behavior was:
    # empty/None project_id → filters=None → retriever returns the first
    # document from ANY project (typically the most-recently-indexed one) →
    # metadata.data_source bleeds across projects → SQL generated for
    # project A picks up project B's schema/data_source. Cross-tenant leak.
    if not project_id:
        logger.warning(
            "[KDAPT] retrieve_metadata called without project_id — refusing "
            "to fall back to unfiltered scan to prevent cross-project leak."
        )
        return {}

    filters = {
        "operator": "AND",
        "conditions": [
            {"field": "project_id", "operator": "==", "value": project_id},
        ],
    }

    result = await retriever.run(query_embedding=[], filters=filters)
    documents = result["documents"]

    # only one document for a project, thus we can return the first one
    if documents:
        doc = documents[0]
        logger.info(
            f"[KDAPT] retrieve_metadata: project_id={project_id!r} → "
            f"returning meta with data_source={doc.meta.get('data_source')!r}"
        )
        return doc.meta
    else:
        logger.warning(
            f"[KDAPT] retrieve_metadata: project_id={project_id!r} → "
            f"NO documents matched. Was this project deployed?"
        )
        return {}


@component
class ScoreFilter:
    @component.output_types(
        documents=List[Document],
    )
    def run(
        self,
        documents: List[Document],
        score: float = 0.9,
        max_size: int = 10,
    ):
        return {
            "documents": sorted(
                filter(lambda document: document.score >= score, documents),
                key=lambda document: document.score,
                reverse=True,
            )[:max_size]
        }


MULTIPLE_NEW_LINE_REGEX = re.compile(r"\n{3,}")


def clean_up_new_lines(text: str) -> str:
    return MULTIPLE_NEW_LINE_REGEX.sub("\n\n\n", text)
