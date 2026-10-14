import logging
import sys
from typing import List, Optional

import aiohttp
from cachetools import TTLCache
from hamilton import base
from hamilton.async_driver import AsyncDriver
from langfuse.decorators import observe

from src.core.engine import Engine
from src.core.pipeline import BasicPipeline
from src.core.provider import DocumentStoreProvider
from src.pipelines.common import retrieve_metadata
from src.providers.engine.wren import WrenIbis

logger = logging.getLogger("wren-ai-service")


class SqlFunction:
    _expr: str = None

    def __init__(self, definition: dict):
        def _extract() -> tuple[str, list, str]:
            return (
                definition.get("name", "").upper(),
                definition.get("function_type", ""),
                definition.get("description", ""),
            )

        name, function_type, description = _extract()

        self._expr = f"type: {function_type}, name: {name}, description: {description}"

    @classmethod
    def empty(cls, definition: dict):
        return (
            not definition.get("name", "")
            or not definition.get("function_type", "")
            or not definition.get("description", "")
        )

    def __str__(self):
        return self._expr

    def __repr__(self):
        return self._expr


## Start of Pipeline
@observe(capture_input=False)
async def get_functions(
    engine: WrenIbis,
    data_source: str,
) -> List[SqlFunction]:
    async with aiohttp.ClientSession() as session:
        func_list = await engine.get_func_list(
            session=session,
            data_source=data_source,
        )

        return [
            SqlFunction(definition=func)
            for func in func_list
            if not SqlFunction.empty(func)
        ]


@observe(capture_input=False)
def cache(
    data_source: str,
    get_functions: List[SqlFunction],
    ttl_cache: TTLCache,
    cache_key: tuple = None,
) -> List[SqlFunction]:
    # KDAPT multi-model: key by (project_id, data_source) tuple. Falls back
    # to data_source-only when caller didn't supply cache_key (legacy path).
    key = cache_key if cache_key is not None else data_source
    ttl_cache[key] = get_functions
    return get_functions


## End of Pipeline


class SqlFunctions(BasicPipeline):
    def __init__(
        self,
        engine: Engine,
        document_store_provider: DocumentStoreProvider,
        ttl: int = 60 * 60 * 24,
        **kwargs,
    ) -> None:
        self._retriever = document_store_provider.get_retriever(
            document_store_provider.get_store("project_meta")
        )
        self._cache = TTLCache(maxsize=100, ttl=ttl)
        self._components = {
            "engine": engine,
            "ttl_cache": self._cache,
        }

        super().__init__(
            AsyncDriver({}, sys.modules[__name__], result_builder=base.DictResult())
        )

    @observe(name="SQL Functions Retrieval")
    async def run(
        self,
        project_id: Optional[str] = None,
    ) -> List[SqlFunction]:
        logger.info(
            f"Project ID: {project_id} SQL Functions Retrieval pipeline is running..."
        )

        # KDAPT multi-model: pass project_id through (no `or ""`).
        # Empty string would cross-leak metadata from another project.
        metadata = await retrieve_metadata(project_id, self._retriever)
        _data_source = metadata.get("data_source", "local_file")

        # KDAPT multi-model: cache by (project_id, data_source). Previously
        # the cache key was just data_source, so two different projects
        # sharing the same data source name (e.g. both "local_file") would
        # serve each other's cached SQL functions — another cross-tenant
        # leak.
        cache_key = (project_id or "__no_project__", _data_source)
        if cache_key in self._cache:
            logger.info(
                f"Hit cache of SQL Functions for project_id={project_id} "
                f"data_source={_data_source}"
            )
            return self._cache[cache_key]

        input = {
            "data_source": _data_source,
            "project_id": project_id,
            "cache_key": cache_key,
            **self._components,
        }
        result = await self._pipe.execute(["cache"], inputs=input)
        return result["cache"]
