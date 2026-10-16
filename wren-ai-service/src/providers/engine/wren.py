import asyncio
import base64
import logging
import os
import re
from typing import Any, Dict, Optional, Tuple

import aiohttp
import orjson

from src.config import settings
from src.core.engine import Engine, remove_limit_statement
from src.providers.loader import provider

logger = logging.getLogger("wren-ai-service")


# KDAPT: dialect-rewrite layer. The LLM occasionally emits Presto/Trino or
# MySQL-style functions (DATE_PARSE, STR_TO_DATE, etc.) that wren-engine's
# PostgreSQL/DataFusion-flavored planner rejects with errors like
#   "Invalid function 'date_parse'. Did you mean 'date_part'?"
# Prompt rules forbidding these functions don't always stick -- mini's
# training prior is strong. Defensive fix: if a known offending function
# is present in the outgoing SQL, transpile from `trino` -> `postgres`
# via sqlglot (which handles both function names AND format strings
# like '%Y%m%d' -> 'YYYYMMDD'). Otherwise pass through unchanged.
_PRESTO_OR_MYSQL_FNS = re.compile(
    r"\b(DATE_PARSE|DATE_FORMAT|STR_TO_DATE|FORMAT_DATETIME|PARSE_DATETIME)\s*\(",
    re.IGNORECASE,
)


def kdapt_dialect_rewrite(sql: str) -> str:
    """Defensive Presto/MySQL -> PostgreSQL rewrite. Idempotent; only fires
    when a known offending function pattern is present.

    Returns the rewritten SQL on success, the original SQL on any failure
    (so this can never break a passing query, only fix a failing one)."""
    if not sql or not _PRESTO_OR_MYSQL_FNS.search(sql):
        return sql
    try:
        import sqlglot  # local import; not always needed
        translated = sqlglot.transpile(sql, read="trino", write="postgres", pretty=False)[0]
        if translated and translated != sql:
            logger.info(
                "[KDAPT] dialect rewrite applied (Presto -> PostgreSQL). "
                "Triggered by: %s",
                ", ".join(set(m.group(1).upper() for m in _PRESTO_OR_MYSQL_FNS.finditer(sql))),
            )
            return translated
        return sql
    except Exception as e:  # pragma: no cover -- defensive
        logger.warning(
            "[KDAPT] dialect rewrite failed; sending SQL as-is: %r", e
        )
        return sql


def wren_ui_internal_headers() -> Dict[str, str]:
    # wren-ui (AUTH_REQUIRED=true) rejects calls without a signed-in user;
    # this shared secret identifies the AI service as an internal caller.
    token = os.getenv("INTERNAL_API_TOKEN")
    return {"X-Internal-Token": token} if token else {}


@provider("wren_ui")
class WrenUI(Engine):
    def __init__(
        self,
        endpoint: str = os.getenv("WREN_UI_ENDPOINT"),
        **_,
    ):
        self._endpoint = endpoint

    async def execute_sql(
        self,
        sql: str,
        session: aiohttp.ClientSession,
        project_id: str | None = None,
        dry_run: bool = True,
        timeout: float = settings.engine_timeout,
        limit: int = 500,
        **kwargs,
    ) -> Tuple[bool, Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        clean_sql = kdapt_dialect_rewrite(remove_limit_statement(sql))
        # Pre-send log: show final SQL and limit about to be sent to Wren UI
        try:
            logger.info(
                "Engine pre-send (WrenUI): dry_run=%s limit=%s SQL: %s",
                dry_run,
                1 if dry_run else limit,
                clean_sql,
            )
        except Exception:
            pass

        data = {
            "sql": clean_sql,
            "projectId": project_id,
        }
        if dry_run:
            data["dryRun"] = True

        try:
            async with session.post(
                f"{self._endpoint}/api/graphql",
                json={
                    "query": "mutation PreviewSql($data: PreviewSQLDataInput) { previewSql(data: $data) }",
                    "variables": {"data": data},
                },
                headers=wren_ui_internal_headers(),
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as response:
                res_json = await response.json()
                if res_data := res_json.get("data"):
                    res = res_data.get("previewSql", {}) if res_data else {}
                    # Post-receive: log any planned/dialect SQL returned on success
                    try:
                        planned = (
                            ((res or {}).get("plannedSql"))
                            if isinstance(res, dict)
                            else None
                        )
                        dialect = (
                            ((res or {}).get("dialectSql"))
                            if isinstance(res, dict)
                            else None
                        )
                        if planned or dialect:
                            logger.info(
                                "Engine post-recv (WrenUI): planned/dialect SQL: %s",
                                planned or dialect,
                            )
                    except Exception:
                        pass
                    if dry_run:
                        return (
                            True,
                            res,
                            {
                                "correlation_id": res_json.get("correlationId", ""),
                            },
                        )

                    data = res.get("data", []) if res else []
                    if len(data) > 0:
                        return (
                            True,
                            res,
                            {
                                "correlation_id": res_json.get("correlationId", ""),
                            },
                        )

                    return (
                        False,
                        res,
                        {
                            "correlation_id": res_json.get("correlationId", ""),
                        },
                    )

                error_message = res_json.get("errors", [{}])[0].get(
                    "message", "Unknown error"
                )
                logger.error(f"Error executing SQL: {error_message}")
                dialect_sql = (
                    (
                        (
                            (res_json.get("errors", [{}])[0] or {}).get(
                                "extensions", {}
                            )
                            or {}
                        ).get("other", {})
                        or {}
                    ).get("metadata", {})
                    or {}
                ).get("dialectSql", "") or ""
                planned_sql = (
                    (
                        (
                            (res_json.get("errors", [{}])[0] or {}).get(
                                "extensions", {}
                            )
                            or {}
                        ).get("other", {})
                        or {}
                    ).get("metadata", {})
                    or {}
                ).get("plannedSql", "") or ""
                try:
                    logger.error(
                        "Error SQL (dialect/planned): %s",
                        dialect_sql or planned_sql or remove_limit_statement(sql),
                    )
                except Exception:
                    # best-effort logging only
                    pass

                return (
                    False,
                    {},
                    {
                        "error_message": error_message,
                        "error_sql": dialect_sql or planned_sql or sql,
                        "correlation_id": (
                            (
                                (
                                    (res_json.get("errors", [{}])[0] or {}).get(
                                        "extensions", {}
                                    )
                                    or {}
                                ).get("other", {})
                                or {}
                            ).get("correlationId")
                            or ""
                        ),
                    },
                )
        except asyncio.TimeoutError:
            return (
                False,
                {},
                {"error_message": f"Request timed out: {timeout} seconds"},
            )


@provider("wren_ibis")
class WrenIbis(Engine):
    def __init__(
        self,
        endpoint: str = os.getenv("WREN_IBIS_ENDPOINT"),
        source: str = os.getenv("WREN_IBIS_SOURCE"),
        manifest: str = os.getenv("WREN_IBIS_MANIFEST"),
        connection_info: str = os.getenv("WREN_IBIS_CONNECTION_INFO"),
        **_,
    ):
        self._endpoint = endpoint
        self._source = source
        self._manifest = manifest
        self._connection_info = (
            orjson.loads(base64.b64decode(connection_info)) if connection_info else {}
        )

    async def execute_sql(
        self,
        sql: str,
        session: aiohttp.ClientSession,
        dry_run: bool = True,
        timeout: float = settings.engine_timeout,
        limit: int = 500,
        **kwargs,
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        api_endpoint = f"{self._endpoint}/v3/connector/{self._source}/query"
        if dry_run:
            api_endpoint += "?dryRun=true&limit=1"
        else:
            api_endpoint += f"?limit={limit}"

        clean_sql = kdapt_dialect_rewrite(remove_limit_statement(sql))
        # Pre-send log: show final SQL and limit about to be sent to Ibis connector
        try:
            logger.info(
                "Engine pre-send (WrenIbis): dry_run=%s limit=%s endpoint=%s SQL: %s",
                dry_run,
                1 if dry_run else limit,
                api_endpoint,
                clean_sql,
            )
        except Exception:
            pass

        try:
            async with session.post(
                api_endpoint,
                json={
                    "sql": clean_sql,
                    "manifestStr": self._manifest,
                    "connectionInfo": self._connection_info,
                },
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as response:
                if dry_run:
                    res = await response.text()
                else:
                    res = await response.json()

                if response.status == 200 or response.status == 204:
                    # Post-receive: best-effort log to capture any planned SQL if present
                    try:
                        if isinstance(res, dict):
                            planned = res.get("plannedSql") or res.get("dialectSql")
                            if planned:
                                logger.info(
                                    "Engine post-recv (WrenIbis): planned/dialect SQL: %s",
                                    planned,
                                )
                    except Exception:
                        pass
                    return (
                        True,
                        res,
                        {
                            "correlation_id": "",
                        },
                    )

                return (
                    False,
                    None,
                    {
                        "error_message": res,
                        "correlation_id": "",
                    },
                )
        except asyncio.TimeoutError:
            return False, None, f"Request timed out: {timeout} seconds"

    async def dry_plan(
        self,
        session: aiohttp.ClientSession,
        sql: str,
        data_source: str,
        timeout: float = settings.engine_timeout,
        allow_fallback: bool = True,
        **kwargs,
    ) -> Tuple[bool, str]:
        api_endpoint = f"{self._endpoint}/v3/connector/{data_source}/dry-plan"
        try:
            async with session.post(
                api_endpoint,
                headers={
                    "x-wren-fallback_disable": "false" if allow_fallback else "true",
                },
                json={
                    "sql": sql,
                    "manifestStr": self._manifest,
                },
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as response:
                res = await response.text()

                if response.status != 200:
                    raise Exception(f"Request failed with message: {res}")

                return True, ""
        except asyncio.TimeoutError:
            logger.error(f"Request timed out: {timeout} seconds")
            return False, f"Request timed out: {timeout} seconds"
        except Exception as e:
            logger.exception(f"Unexpected error during dry_plan: {str(e)}")
            return False, f"Unexpected error during dry_plan: {str(e)}"

    async def get_func_list(
        self,
        session: aiohttp.ClientSession,
        data_source: str,
        timeout: float = settings.engine_timeout,
    ) -> list[str]:
        api_endpoint = f"{self._endpoint}/v3/connector/{data_source}/functions"
        try:
            async with session.get(api_endpoint, timeout=timeout) as response:
                res = await response.json()

                if response.status != 200:
                    raise Exception(f"Request failed with message: {res}")

                return res
        except asyncio.TimeoutError:
            logger.error(f"Request timed out: {timeout} seconds")
            return []
        except Exception as e:
            logger.exception(f"Unexpected error during get_func_list: {str(e)}")
            return []


@provider("wren_engine")
class WrenEngine(Engine):
    def __init__(
        self,
        endpoint: str = os.getenv("WREN_ENGINE_ENDPOINT"),
        manifest: str = os.getenv("WREN_ENGINE_MANIFEST"),
        **_,
    ):
        self._endpoint = endpoint
        self._manifest = manifest

    async def execute_sql(
        self,
        sql: str,
        session: aiohttp.ClientSession,
        dry_run: bool = True,
        timeout: float = settings.engine_timeout,
        limit: int = 500,
        **kwargs,
    ) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        api_endpoint = (
            f"{self._endpoint}/v1/mdl/dry-run"
            if dry_run
            else f"{self._endpoint}/v1/mdl/preview"
        )

        clean_sql = kdapt_dialect_rewrite(remove_limit_statement(sql))
        # Pre-send log: show final SQL and limit about to be sent to Wren Engine
        try:
            logger.info(
                "Engine pre-send (WrenEngine): dry_run=%s limit=%s endpoint=%s SQL: %s",
                dry_run,
                1 if dry_run else limit,
                api_endpoint,
                clean_sql,
            )
        except Exception:
            pass

        try:
            async with session.get(
                api_endpoint,
                json={
                    "manifest": orjson.loads(base64.b64decode(self._manifest))
                    if self._manifest
                    else {},
                    "sql": clean_sql,
                },
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as response:
                if dry_run:
                    res = await response.text()
                else:
                    res = await response.json()

                if response.status == 200:
                    # Post-receive: best-effort log to capture any planned SQL if present
                    try:
                        if isinstance(res, dict):
                            planned = res.get("plannedSql") or res.get("dialectSql")
                            if planned:
                                logger.info(
                                    "Engine post-recv (WrenEngine): planned/dialect SQL: %s",
                                    planned,
                                )
                    except Exception:
                        pass
                    return (
                        True,
                        res,
                        {
                            "correlation_id": "",
                        },
                    )

                return (
                    False,
                    None,
                    {
                        "error_message": res,
                        "correlation_id": "",
                    },
                )
        except asyncio.TimeoutError:
            return False, None, f"Request timed out: {timeout} seconds"
