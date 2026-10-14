import re
from typing import Annotated

import duckdb
import sqlglot
from sqlglot import exp
from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import ORJSONResponse
from loguru import logger
from opentelemetry import trace
from starlette.datastructures import Headers

from app.config import get_config
from app.dependencies import (
    X_CACHE_CREATE_AT,
    X_CACHE_HIT,
    X_CACHE_OVERRIDE,
    X_CACHE_OVERRIDE_AT,
    X_WREN_FALLBACK_DISABLE,
    get_wren_headers,
    is_backward_compatible,
    verify_query_dto,
)
from app.mdl.core import get_session_context
from app.mdl.java_engine import JavaEngineConnector
from app.mdl.rewriter import Rewriter
from app.mdl.substitute import ModelSubstitute
from app.model import (
    DryPlanDTO,
    QueryDTO,
    TranspileDTO,
    ValidateDTO,
)
from app.model.connector import Connector
from app.model.data_source import DataSource
from app.model.error import DatabaseTimeoutError
from app.model.validator import Validator
from app.query_cache import QueryCacheManager
from app.routers import v2
from app.routers.v2.connector import get_java_engine_connector, get_query_cache_manager
from app.util import (
    append_fallback_context,
    build_context,
    execute_dry_run_with_timeout,
    execute_query_with_timeout,
    execute_validate_with_timeout,
    pushdown_limit,
    safe_strtobool,
    set_attribute,
    to_json,
    update_response_headers,
)

# KDAPT (2026-05-13): defensive Presto/MySQL -> PostgreSQL dialect rewrite.
# The LLM occasionally emits functions like DATE_PARSE that wren-engine's
# DataFusion planner rejects with "Invalid function 'date_parse'". A hook
# on the wren-ai-service side catches AI-generated SQL, but wren-ui talks
# to ibis-server directly for SQL preview/run, so we also gate here.
# Idempotent; only fires when a known offending function is present;
# passes SQL through unchanged on any sqlglot error.
_KDAPT_OFFENDING_FNS = re.compile(
    r"\b(DATE_PARSE|DATE_FORMAT|STR_TO_DATE|FORMAT_DATETIME|PARSE_DATETIME)\s*\(",
    re.IGNORECASE,
)


def _kdapt_dialect_rewrite(sql: str) -> str:
    if not sql or not _KDAPT_OFFENDING_FNS.search(sql):
        return sql
    try:
        out = sqlglot.transpile(sql, read="trino", write="postgres", pretty=False)[0]
        if out and out != sql:
            triggers = ", ".join(
                {m.group(1).upper() for m in _KDAPT_OFFENDING_FNS.finditer(sql)}
            )
            logger.info(
                f"[KDAPT] ibis-server dialect rewrite applied "
                f"(Presto/MySQL -> PostgreSQL). Triggered by: {triggers}"
            )
            return out
        return sql
    except Exception as e:
        logger.warning(
            f"[KDAPT] ibis-server dialect rewrite failed; "
            f"passing SQL through unchanged: {e!r}"
        )
        return sql


# KDAPT (2026-05-13): wren-engine's Rust pushdown_limit wraps the query in
# `SELECT outer_cols FROM (inner) LIMIT N` -- but (a) the subquery has no
# alias (PostgreSQL rejects) and (b) the outer_cols reference inner-table
# aliases (e.g. `r."Year"`) that aren't visible at the outer level even
# with an alias added. Both bugs together make the wrapper unfixable in
# post-processing. Cheapest workaround: skip the Rust pushdown_limit and
# just append LIMIT to the original SQL ourselves. Less query-plan
# optimization than the Rust version theoretically offered, but correct.
def _kdapt_simple_append_limit(sql: str, limit: int | None) -> str:
    if not sql:
        return sql
    s = sql.rstrip().rstrip(";").rstrip()
    # Strip any existing trailing LIMIT [OFFSET] clause
    s = re.sub(
        r"\s+LIMIT\s+\d+\s*(\s+OFFSET\s+\d+)?\s*$", "", s, flags=re.IGNORECASE
    )
    if limit is None or limit <= 0:
        return s
    return f"{s} LIMIT {limit}"


# KDAPT (2026-05-13): post-Rewriter unwrap. wren-engine's MDL Rewriter
# sometimes emits SQL of the form
#   SELECT cols FROM (inner_select_with_aliases) LIMIT N
# where the outer `(...)` has no alias AND the outer col refs use inner
# table aliases (which aren't visible at the outer level). Both are
# broken; PostgreSQL rejects the SQL. The inner SELECT is already valid
# on its own. Easiest fix: detect this outer-wrapper-without-alias and
# return the inner SELECT (with outer LIMIT/OFFSET reattached).
def _kdapt_unwrap_broken_outer(sql: str) -> str:
    if not sql:
        return sql
    try:
        ast = sqlglot.parse_one(sql, read="postgres")
    except Exception as e:
        logger.warning(
            f"[KDAPT] unwrap-broken-outer parse failed; passing through: {e!r}"
        )
        return sql
    if not isinstance(ast, exp.Select):
        return sql
    from_node = ast.args.get("from")
    if not from_node:
        return sql
    src = from_node.this if hasattr(from_node, "this") else None
    if not isinstance(src, exp.Subquery):
        return sql
    if src.alias:
        return sql  # already aliased; nothing wrong
    inner = src.this
    if not isinstance(inner, exp.Select):
        return sql
    # Carry over outer LIMIT / OFFSET to inner so we don't drop them.
    outer_limit = ast.args.get("limit")
    outer_offset = ast.args.get("offset")
    inner_copy = inner.copy()
    if outer_limit and not inner_copy.args.get("limit"):
        inner_copy.set("limit", outer_limit.copy())
    if outer_offset and not inner_copy.args.get("offset"):
        inner_copy.set("offset", outer_offset.copy())
    try:
        out = inner_copy.sql(dialect="postgres", pretty=False)
    except Exception as e:
        logger.warning(
            f"[KDAPT] unwrap-broken-outer regenerate failed; passing through: {e!r}"
        )
        return sql
    logger.info(
        "[KDAPT] unwrapped broken outer FROM (wren-engine Rewriter post-fix)"
    )
    return out


# KDAPT (2026-05-13): wren-engine MDL-rewriter bug workaround.
# When the OUTERMOST SELECT references both a custom CTE and an MDL base
# table (FROM cte AS x JOIN AX_DB_Table AS y), the rewriter inlines the
# CTE as a derived subquery and drops the alias `AS x`, producing SQL
# that PostgreSQL rejects with "subquery in FROM must have an alias".
# Fix: detect the pattern and INLINE the CTE reference here, before the
# rewriter sees it. The resulting SQL has `FROM (SELECT ...) AS x`
# explicitly, which the rewriter cannot strip.
def _kdapt_inline_outer_cte_refs(sql: str) -> str:
    if not sql or "WITH" not in sql.upper():
        return sql
    try:
        ast = sqlglot.parse_one(sql, read="postgres")
    except Exception as e:
        logger.warning(
            f"[KDAPT] CTE-inline parse failed; passing through: {e!r}"
        )
        return sql
    if not isinstance(ast, exp.Select):
        return sql
    with_node = ast.args.get("with")
    if not with_node or not with_node.expressions:
        return sql

    cte_map = {}
    for cte in with_node.expressions:
        a = cte.alias_or_name
        if a:
            cte_map[a.lower()] = cte

    has_cte = False
    has_base = False
    outer_cte_refs = []
    from_node = ast.args.get("from")
    joins = ast.args.get("joins") or []
    sources = []
    if from_node:
        sources.extend(from_node.find_all(exp.Table))
    for j in joins:
        sources.extend(j.find_all(exp.Table))
    for t in sources:
        name = (t.name or "").lower()
        if name in cte_map:
            has_cte = True
            outer_cte_refs.append((t, name))
        else:
            has_base = True

    if not (has_cte and has_base):
        return sql  # not the trigger pattern

    try:
        for table_expr, cte_name in outer_cte_refs:
            cte_node = cte_map[cte_name]
            cte_body = cte_node.this.copy()
            alias = table_expr.alias_or_name
            sub = exp.Subquery(this=cte_body)
            sub.set(
                "alias",
                exp.TableAlias(this=exp.Identifier(this=alias, quoted=True)),
            )
            table_expr.replace(sub)
        out = ast.sql(dialect="postgres", pretty=False)
        names = ", ".join(n for _, n in outer_cte_refs)
        logger.info(
            f"[KDAPT] ibis-server CTE-inline applied "
            f"(wren-engine alias-loss workaround). Inlined: {names}"
        )
        return out
    except Exception as e:
        logger.warning(
            f"[KDAPT] CTE-inline transform failed; passing SQL through: {e!r}"
        )
        return sql


router = APIRouter(prefix="/connector", tags=["connector"])
tracer = trace.get_tracer(__name__)


@router.post(
    "/{data_source}/query",
    dependencies=[Depends(verify_query_dto)],
    description="query the specified data source",
)
async def query(
    data_source: DataSource,
    dto: QueryDTO,
    dry_run: Annotated[
        bool,
        Query(alias="dryRun", description="enable dryRun mode for validating SQL only"),
    ] = False,
    cache_enable: Annotated[
        bool, Query(alias="cacheEnable", description="enable query cache mode")
    ] = False,
    override_cache: Annotated[
        bool, Query(alias="overrideCache", description="ovrride the exist cache")
    ] = False,
    limit: int | None = Query(None, description="limit the number of rows returned"),
    headers: Annotated[Headers, Depends(get_wren_headers)] = None,
    java_engine_connector: JavaEngineConnector = Depends(get_java_engine_connector),
    query_cache_manager: QueryCacheManager = Depends(get_query_cache_manager),
) -> Response:
    # KDAPT (2026-05-13): two-pass defensive rewrites before downstream
    # processing. (1) dialect translation (DATE_PARSE -> TO_TIMESTAMP etc.);
    # (2) inline custom CTEs referenced in outer JOINs with base tables, to
    # work around the wren-engine MDL-rewriter alias-loss bug. Both are
    # idempotent and pass through SQL unchanged on any error.
    dto.sql = _kdapt_dialect_rewrite(dto.sql)
    dto.sql = _kdapt_inline_outer_cte_refs(dto.sql)

    span_name = f"v3_query_{data_source}"
    if dry_run:
        span_name += "_dry_run"
    if cache_enable:
        span_name += "_cache_enable"

    with tracer.start_as_current_span(
        name=span_name, kind=trace.SpanKind.SERVER, context=build_context(headers)
    ) as span:
        set_attribute(headers, span)
        connection_info = data_source.get_connection_info(
            dto.connection_info, dict(headers)
        )
        # Convert headers to dict for cache manager
        headers_dict = dict(headers) if headers else None

        try:
            if dry_run:
                # KDAPT: bypass Rust pushdown_limit (see _kdapt_simple_append_limit comment).
                sql = _kdapt_simple_append_limit(dto.sql, limit)
                rewritten_sql = await Rewriter(
                    dto.manifest_str,
                    data_source=data_source,
                    experiment=True,
                    properties=dict(headers),
                ).rewrite(sql)
                # KDAPT: post-Rewriter unwrap of broken outer wrapping
                rewritten_sql = _kdapt_unwrap_broken_outer(rewritten_sql)
                connector = Connector(data_source, connection_info)
                await execute_dry_run_with_timeout(
                    connector,
                    rewritten_sql,
                )
                return Response(status_code=204)

            # Not a dry run
            # Check if the query is cached
            cached_result = None
            cache_hit = False

            if cache_enable:
                cached_result = query_cache_manager.get(
                    data_source, dto.sql, connection_info, headers_dict
                )
                cache_hit = cached_result is not None

            cache_headers = {}
            # case 1: cache hit read
            if cache_enable and cache_hit and not override_cache:
                span.add_event("cache hit")
                result = cached_result
                cache_headers[X_CACHE_HIT] = "true"
                cache_headers[X_CACHE_CREATE_AT] = str(
                    query_cache_manager.get_cache_file_timestamp(
                        data_source, dto.sql, connection_info, headers_dict
                    )
                )
            # all other cases require rewriting + connecting
            else:
                # KDAPT: bypass Rust pushdown_limit (see _kdapt_simple_append_limit comment).
                sql = _kdapt_simple_append_limit(dto.sql, limit)
                rewritten_sql = await Rewriter(
                    dto.manifest_str,
                    data_source=data_source,
                    experiment=True,
                    properties=dict(headers),
                ).rewrite(sql)
                # KDAPT: post-Rewriter unwrap of broken outer wrapping
                rewritten_sql = _kdapt_unwrap_broken_outer(rewritten_sql)
                connector = Connector(data_source, connection_info)
                result = await execute_query_with_timeout(
                    connector,
                    rewritten_sql,
                )

                # headers for all non-hit cases
                cache_headers[X_CACHE_HIT] = "false"

                match (cache_enable, cache_hit, override_cache):
                    # case 2: override existing cache
                    case (True, True, True):
                        cache_headers[X_CACHE_CREATE_AT] = str(
                            query_cache_manager.get_cache_file_timestamp(
                                data_source, dto.sql, connection_info, headers_dict
                            )
                        )
                        query_cache_manager.set(
                            data_source, dto.sql, result, connection_info, headers_dict
                        )

                        cache_headers[X_CACHE_OVERRIDE] = "true"
                        cache_headers[X_CACHE_OVERRIDE_AT] = str(
                            query_cache_manager.get_cache_file_timestamp(
                                data_source, dto.sql, connection_info, headers_dict
                            )
                        )
                    # case 3/4: cache miss but enabled (need to create cache)
                    # no matter the cache override or not, we need to create cache
                    case (True, False, _):
                        query_cache_manager.set(
                            data_source, dto.sql, result, connection_info, headers_dict
                        )
                    # case 5~8 Other cases (cache is not enabled)
                    case (False, _, _):
                        pass

            response = ORJSONResponse(to_json(result, headers, data_source=data_source))
            update_response_headers(response, cache_headers)
            return response
        except DatabaseTimeoutError:
            # won't fallback to v2 if timeout
            raise
        except Exception as e:
            is_fallback_disable = bool(
                headers.get(X_WREN_FALLBACK_DISABLE)
                and safe_strtobool(headers.get(X_WREN_FALLBACK_DISABLE, "false"))
            )
            # because the v2 API doesn't support row-level access control,
            # we don't fallback to v2 if the header include row-level access control properties.
            if (
                java_engine_connector.client is None
                or is_fallback_disable
                or not is_backward_compatible(dto.manifest_str)
            ):
                raise e

            logger.warning(
                "Failed to execute v3 query, try to fallback to v2: {}\n", str(e)
            )
            headers = append_fallback_context(headers, span)
            try:
                return await v2.connector.query(
                    data_source=data_source,
                    dto=dto,
                    dry_run=dry_run,
                    limit=limit,
                    java_engine_connector=java_engine_connector,
                    headers=headers,
                    is_fallback=True,
                    cache_enable=cache_enable,
                    override_cache=override_cache,
                    query_cache_manager=query_cache_manager,
                )
            except Exception as ve:
                # ignore v2 error messages in fallback, return v3 error instead.
                logger.debug(
                    "v2 fallback failed for v3 query; suppressing v2 error: %s", ve
                )
                raise e from None


@router.post("/dry-plan", description="get the planned WrenSQL")
async def dry_plan(
    headers: Annotated[Headers, Depends(get_wren_headers)],
    dto: DryPlanDTO,
    java_engine_connector: JavaEngineConnector = Depends(get_java_engine_connector),
) -> str:
    with tracer.start_as_current_span(
        name="dry_plan", kind=trace.SpanKind.SERVER, context=build_context(headers)
    ) as span:
        set_attribute(headers, span)
        try:
            return await Rewriter(
                dto.manifest_str, experiment=True, properties=dict(headers)
            ).rewrite(dto.sql)
        except Exception as e:
            is_fallback_disable = bool(
                headers.get(X_WREN_FALLBACK_DISABLE)
                and safe_strtobool(headers.get(X_WREN_FALLBACK_DISABLE, "false"))
            )
            # because the v2 API doesn't support row-level access control,
            # we don't fallback to v2 if the header include row-level access control properties.
            if (
                java_engine_connector.client is None
                or is_fallback_disable
                or not is_backward_compatible(dto.manifest_str)
            ):
                raise e

            logger.warning(
                "Failed to execute v3 dry-plan, try to fallback to v2: {}", str(e)
            )
            headers = append_fallback_context(headers, span)
            try:
                return await v2.connector.dry_plan(
                    dto=dto,
                    java_engine_connector=java_engine_connector,
                    headers=headers,
                    is_fallback=True,
                )
            except Exception as ve:
                # ignore v2 error messages in fallback, return v3 error instead.
                logger.debug(
                    "v2 fallback failed for v3 dry-plan; suppressing v2 error: %s", ve
                )
                raise e from None


@router.post(
    "/{data_source}/dry-plan",
    description="get the dialect SQL for the specified data source",
)
async def dry_plan_for_data_source(
    headers: Annotated[Headers, Depends(get_wren_headers)],
    data_source: DataSource,
    dto: DryPlanDTO,
    java_engine_connector: JavaEngineConnector = Depends(get_java_engine_connector),
) -> str:
    span_name = f"v3_dry_plan_{data_source}"
    with tracer.start_as_current_span(
        name=span_name, kind=trace.SpanKind.SERVER, context=build_context(headers)
    ) as span:
        set_attribute(headers, span)
        try:
            return await Rewriter(
                dto.manifest_str,
                data_source=data_source,
                experiment=True,
                properties=dict(headers),
            ).rewrite(dto.sql)
        except Exception as e:
            is_fallback_disable = bool(
                headers.get(X_WREN_FALLBACK_DISABLE)
                and safe_strtobool(headers.get(X_WREN_FALLBACK_DISABLE, "false"))
            )
            # because the v2 API doesn't support row-level access control,
            # we don't fallback to v2 if the header include row-level access control properties.
            if (
                java_engine_connector.client is None
                or is_fallback_disable
                or not is_backward_compatible(dto.manifest_str)
            ):
                raise e

            logger.warning(
                "Failed to execute v3 dry-plan, try to fallback to v2: {}",
                str(e),
            )
            headers = append_fallback_context(headers, span)
            try:
                return await v2.connector.dry_plan_for_data_source(
                    data_source=data_source,
                    dto=dto,
                    java_engine_connector=java_engine_connector,
                    headers=headers,
                    is_fallback=True,
                )
            except Exception as ve:
                # ignore v2 error messages in fallback, return v3 error instead.
                logger.debug(
                    "v2 fallback failed for v3 dry-plan; suppressing v2 error: %s", ve
                )
                raise e from None


@router.post(
    "/{data_source}/validate/{rule_name}", description="validate the specified rule"
)
async def validate(
    headers: Annotated[Headers, Depends(get_wren_headers)],
    data_source: DataSource,
    rule_name: str,
    dto: ValidateDTO,
    java_engine_connector: JavaEngineConnector = Depends(get_java_engine_connector),
) -> Response:
    span_name = f"v3_validate_{data_source}"
    with tracer.start_as_current_span(
        name=span_name, kind=trace.SpanKind.SERVER, context=build_context(headers)
    ) as span:
        set_attribute(headers, span)
        connection_info = data_source.get_connection_info(
            dto.connection_info, dict(headers)
        )
        try:
            validator = Validator(
                Connector(data_source, connection_info),
                Rewriter(
                    dto.manifest_str,
                    data_source=data_source,
                    experiment=True,
                    properties=dict(headers),
                ),
            )
            await execute_validate_with_timeout(
                validator,
                rule_name,
                dto.parameters,
                dto.manifest_str,
            )
            return Response(status_code=204)
        except DatabaseTimeoutError:
            # won't fallback to v2 if timeout
            raise
        except Exception as e:
            is_fallback_disable = bool(
                headers.get(X_WREN_FALLBACK_DISABLE)
                and safe_strtobool(headers.get(X_WREN_FALLBACK_DISABLE, "false"))
            )
            # because the v2 API doesn't support row-level access control,
            # we don't fallback to v2 if the header include row-level access control properties.
            if (
                java_engine_connector.client is None
                or is_fallback_disable
                or not is_backward_compatible(dto.manifest_str)
            ):
                raise e

            logger.warning(
                "Failed to execute v3 validate, try to fallback to v2: {}",
                str(e),
            )
            headers = append_fallback_context(headers, span)
            try:
                return await v2.connector.validate(
                    data_source=data_source,
                    rule_name=rule_name,
                    dto=dto,
                    java_engine_connector=java_engine_connector,
                    headers=headers,
                    is_fallback=True,
                )
            except Exception as ve:
                # ignore v2 error messages in fallback, return v3 error instead.
                logger.debug(
                    "v2 fallback failed for v3 validate; suppressing v2 error: %s", ve
                )
                raise e from None


@router.get(
    "/{data_source}/functions",
    description="get the available function list of the specified data source",
)
def functions(
    data_source: DataSource,
    headers: Annotated[Headers, Depends(get_wren_headers)] = None,
) -> Response:
    span_name = f"v3_functions_{data_source}"
    with tracer.start_as_current_span(
        name=span_name, kind=trace.SpanKind.SERVER, context=build_context(headers)
    ):
        file_path = get_config().get_remote_function_list_path(data_source)
        white_function_list_path = get_config().get_remote_white_function_list_path(
            data_source
        )
        is_white_list = get_config().get_data_source_is_white_list(data_source)
        session_context = get_session_context(None, file_path)
        if is_white_list:
            func_list = (
                duckdb.read_csv(
                    white_function_list_path,
                    header=True,
                )
                .to_df()
                .to_dict("records")
            )
        else:
            func_list = [f.to_dict() for f in session_context.get_available_functions()]
        return ORJSONResponse(func_list)


@router.post(
    "/{data_source}/model-substitute",
    description="get the SQL which table name is substituted",
)
async def model_substitute(
    data_source: DataSource,
    dto: TranspileDTO,
    headers: Annotated[Headers, Depends(get_wren_headers)],
    java_engine_connector: JavaEngineConnector = Depends(get_java_engine_connector),
) -> str:
    span_name = f"v3_model-substitute_{data_source}"
    with tracer.start_as_current_span(
        name=span_name, kind=trace.SpanKind.SERVER, context=build_context(headers)
    ) as span:
        set_attribute(headers, span)
        connection_info = data_source.get_connection_info(
            dto.connection_info, dict(headers)
        )
        try:
            sql = ModelSubstitute(data_source, dto.manifest_str, headers).substitute(
                dto.sql
            )
            connector = Connector(data_source, connection_info)
            rewritten_sql = await Rewriter(
                dto.manifest_str,
                data_source=data_source,
                java_engine_connector=java_engine_connector,
            ).rewrite(sql)
            await execute_dry_run_with_timeout(
                connector,
                rewritten_sql,
            )
            return sql
        except DatabaseTimeoutError:
            # won't fallback to v2 if timeout
            raise
        except Exception as e:
            is_fallback_disable = bool(
                headers.get(X_WREN_FALLBACK_DISABLE)
                and safe_strtobool(headers.get(X_WREN_FALLBACK_DISABLE, "false"))
            )
            if (
                java_engine_connector.client is None
                or is_fallback_disable
                or not is_backward_compatible(dto.manifest_str)
            ):
                raise e

            logger.warning(
                "Failed to execute v3 model-substitute, try to fallback to v2: {}",
                str(e),
            )
            headers = append_fallback_context(headers, span)
            try:
                return await v2.connector.model_substitute(
                    data_source=data_source,
                    dto=dto,
                    headers=headers,
                    java_engine_connector=java_engine_connector,
                    is_fallback=True,
                )
            except Exception as ve:
                # ignore v2 error messages in fallback, return v3 error instead.
                logger.debug(
                    "v2 fallback failed for v3 model-substitute; suppressing v2 error: %s",
                    ve,
                )
                raise e from None
