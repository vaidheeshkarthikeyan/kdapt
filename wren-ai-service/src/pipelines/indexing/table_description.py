import json
import logging
import os
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from hamilton import base
from hamilton.async_driver import AsyncDriver
from hamilton.function_modifiers import extract_fields
from haystack import Document, component
from haystack.components.writers import DocumentWriter
from haystack.document_stores.types import DuplicatePolicy
from langfuse.decorators import observe
from tqdm import tqdm

from src.core.pipeline import BasicPipeline
from src.core.provider import DocumentStoreProvider, EmbedderProvider
from src.pipelines.indexing import AsyncDocumentWriter, DocumentCleaner, MDLValidator

logger = logging.getLogger("wren-ai-service")


# KDAPT (Batch 3a.5): side-car description fallback.
# Side-car JSON maps `model_name -> business_description`. Used to enrich
# the `table_descriptions` Qdrant collection when the source MDL has empty
# `properties.description` (typical for reverse-engineered schemas like AX2014).
# Path defaults to /app/data/auto_descriptions.json (bind-mounted from
# host's data/ dir). Override with KDAPT_AUTO_DESCRIPTIONS_PATH.
def _load_auto_descriptions() -> Dict[str, str]:
    raw_path = os.environ.get(
        "KDAPT_AUTO_DESCRIPTIONS_PATH", "/app/data/auto_descriptions.json"
    )
    p = Path(raw_path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            logger.warning(
                f"[KDAPT] auto-descriptions at {raw_path} is not a JSON object; ignoring"
            )
            return {}
        # Build a case-insensitive lookup that also handles dotted vs
        # underscore name variants. Indexing convention can drift.
        normalized: Dict[str, str] = {}
        for k, v in data.items():
            if not isinstance(k, str) or not isinstance(v, str):
                continue
            for variant in {k, k.replace(".", "_"), k.replace("_", "."), k.lower(), k.upper()}:
                normalized.setdefault(variant, v)
        logger.info(
            f"[KDAPT] loaded {len(data)} auto-descriptions from {raw_path} "
            f"({len(normalized)} name variants)"
        )
        return normalized
    except Exception as e:
        logger.warning(
            f"[KDAPT] failed to load auto-descriptions from {raw_path}: {e!r}"
        )
        return {}


_AUTO_DESCRIPTIONS = _load_auto_descriptions()


def _resolve_description(model_name: str, mdl_description: str) -> str:
    """Return the MDL description if non-empty; otherwise the auto-description
    side-car entry; otherwise empty string. Tries a few name variants."""
    if mdl_description and mdl_description.strip():
        return mdl_description
    if not _AUTO_DESCRIPTIONS:
        return ""
    for variant in (
        model_name,
        model_name.replace(".", "_"),
        model_name.replace("_", "."),
    ):
        v = _AUTO_DESCRIPTIONS.get(variant)
        if v:
            return v
    return ""


@component
class TableDescriptionChunker:
    @component.output_types(documents=List[Document])
    def run(self, mdl: Dict[str, Any], project_id: Optional[str] = None):
        def _additional_meta() -> Dict[str, Any]:
            return {"project_id": project_id} if project_id else {}

        chunks = [
            {
                "id": str(uuid.uuid4()),
                "meta": {
                    "type": "TABLE_DESCRIPTION",
                    "name": chunk["name"],
                    **_additional_meta(),
                },
                "content": str(chunk),
            }
            for chunk in self._get_table_descriptions(mdl)
        ]

        return {
            "documents": [
                Document(**chunk)
                for chunk in tqdm(
                    chunks,
                    desc=f"Project ID: {project_id}, Chunking table descriptions into documents",
                )
            ]
        }

    def _get_table_descriptions(self, mdl: Dict[str, Any]) -> List[str]:
        def _structure_data(mdl_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
            return {
                "mdl_type": mdl_type,
                "name": payload.get("name"),
                "columns": [column["name"] for column in payload.get("columns", [])],
                "properties": payload.get("properties", {}),
            }

        resources = (
            [_structure_data("MODEL", model) for model in mdl["models"]]
            + [_structure_data("METRIC", metric) for metric in mdl["metrics"]]
            + [_structure_data("VIEW", view) for view in mdl["views"]]
        )

        return [
            {
                "name": resource["name"],
                # KDAPT (Batch 3a.5): fall back to side-car when MDL description
                # is empty. See _load_auto_descriptions above.
                "description": _resolve_description(
                    resource["name"],
                    resource["properties"].get("description", ""),
                ),
                "columns": ", ".join(resource["columns"]),
            }
            for resource in resources
            if resource["name"] is not None
        ]


## Start of Pipeline
@observe(capture_input=False, capture_output=False)
@extract_fields(dict(mdl=Dict[str, Any]))
def validate_mdl(mdl_str: str, validator: MDLValidator) -> Dict[str, Any]:
    res = validator.run(mdl=mdl_str)
    return dict(mdl=res["mdl"])


@observe(capture_input=False)
def chunk(
    mdl: Dict[str, Any],
    chunker: TableDescriptionChunker,
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    return chunker.run(mdl=mdl, project_id=project_id)


@observe(capture_input=False, capture_output=False)
async def embedding(chunk: Dict[str, Any], embedder: Any) -> Dict[str, Any]:
    return await embedder.run(documents=chunk["documents"])


@observe(capture_input=False, capture_output=False)
async def clean(
    embedding: Dict[str, Any],
    cleaner: DocumentCleaner,
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    await cleaner.run(project_id=project_id)
    return embedding


@observe(capture_input=False)
async def write(clean: Dict[str, Any], writer: DocumentWriter) -> None:
    return await writer.run(documents=clean["documents"])


## End of Pipeline


class TableDescription(BasicPipeline):
    def __init__(
        self,
        embedder_provider: EmbedderProvider,
        document_store_provider: DocumentStoreProvider,
        **kwargs,
    ) -> None:
        table_description_store = document_store_provider.get_store(
            dataset_name="table_descriptions"
        )

        self._components = {
            "cleaner": DocumentCleaner([table_description_store]),
            "validator": MDLValidator(),
            "embedder": embedder_provider.get_document_embedder(),
            "chunker": TableDescriptionChunker(),
            "writer": AsyncDocumentWriter(
                document_store=table_description_store,
                policy=DuplicatePolicy.OVERWRITE,
            ),
        }
        self._configs = {}
        self._final = "write"

        super().__init__(
            AsyncDriver({}, sys.modules[__name__], result_builder=base.DictResult())
        )

    @observe(name="Table Description Indexing")
    async def run(
        self, mdl_str: str, project_id: Optional[str] = None
    ) -> Dict[str, Any]:
        logger.info(
            f"Project ID: {project_id}, Table Description Indexing pipeline is running..."
        )
        return await self._pipe.execute(
            [self._final],
            inputs={
                "mdl_str": mdl_str,
                "project_id": project_id,
                **self._components,
                **self._configs,
            },
        )

    @observe(name="Clean Documents for Table Description")
    async def clean(self, project_id: Optional[str] = None) -> None:
        await clean(
            embedding={"documents": []},
            cleaner=self._components["cleaner"],
            project_id=project_id,
        )
