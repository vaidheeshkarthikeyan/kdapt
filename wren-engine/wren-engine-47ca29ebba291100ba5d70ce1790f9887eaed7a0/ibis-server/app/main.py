from collections.abc import AsyncIterator
from collections.abc import Mapping
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import TypedDict
from uuid import uuid4

from asgi_correlation_id import CorrelationIdMiddleware
from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from loguru import logger
from starlette.responses import PlainTextResponse

from app.config import get_config
from app.mdl.java_engine import JavaEngineConnector
from app.middleware import ProcessTimeMiddleware, RequestLogMiddleware
from app.model import ConfigModel, CustomHttpError
from app.query_cache import QueryCacheManager
from app.routers import v2, v3

get_config().init_logger()

# Monkey patch for Ibis Oracle backend Decimal bug
# The Oracle backend returns Decimal objects for precision/scale instead of int
try:
    from ibis.backends import oracle as ibis_oracle
    import ibis.expr.datatypes as dt
    
    _original_metadata_row_to_type = ibis_oracle.metadata_row_to_type

    def patched_metadata_row_to_type(*args, **kwargs):
        """Robust wrapper that:
        - Accepts any args/kwargs shape (function or bound method).
        - Finds the metadata `row` argument (positional or keyword).
        - Coerces Decimal precision/scale to int.
        - Forwards call to original with the same signature.
        """
        # Helper to coerce a mapping-like row
        def _coerce_row(r):
            try:
                if not isinstance(r, Mapping):
                    return r
                precision = r.get("precision")
                scale = r.get("scale")
                if isinstance(precision, Decimal):
                    precision = int(precision) if precision is not None else None
                if isinstance(scale, Decimal):
                    scale = int(scale) if scale is not None else None
                fixed = dict(r)
                if precision is not None:
                    fixed["precision"] = precision
                if scale is not None:
                    fixed["scale"] = scale
                return fixed
            except Exception:
                return r

        # Case 1: row provided via kwargs
        if "row" in kwargs:
            kwargs = dict(kwargs)  # shallow copy
            kwargs["row"] = _coerce_row(kwargs["row"])
            return _original_metadata_row_to_type(*args, **kwargs)

        # Case 2: row is one of the positional args; find mapping-like candidate
        if args:
            arg_list = list(args)
            row_idx = None
            for i, a in enumerate(arg_list):
                # Heuristic: metadata row looks like a mapping with 'precision' or 'scale' keys
                if isinstance(a, Mapping) and ("precision" in a or "scale" in a):
                    row_idx = i
                    break
            if row_idx is not None:
                arg_list[row_idx] = _coerce_row(arg_list[row_idx])
                return _original_metadata_row_to_type(*tuple(arg_list), **kwargs)

        # Fallback: unknown signature; forward untouched
        return _original_metadata_row_to_type(*args, **kwargs)
    
    ibis_oracle.metadata_row_to_type = patched_metadata_row_to_type
    # Note: Logging here causes correlation_id error, but patch is applied successfully
except Exception as e:
    # Patch failed, but continue anyway
    pass


# Define the state of the application
# Use state to store the singleton instance
class State(TypedDict):
    java_engine_connector: JavaEngineConnector
    query_cache_manager: QueryCacheManager


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[State]:
    query_cache_manager = QueryCacheManager()

    async with JavaEngineConnector() as java_engine_connector:
        yield {
            "java_engine_connector": java_engine_connector,
            "query_cache_manager": query_cache_manager,
        }


app = FastAPI(lifespan=lifespan, title="Wren Engine API")
app.include_router(v2.router)
app.include_router(v3.router)
app.add_middleware(RequestLogMiddleware)
app.add_middleware(ProcessTimeMiddleware)
app.add_middleware(
    CorrelationIdMiddleware,
    header_name="X-Correlation-ID",
    generator=lambda: str(uuid4()),
)


@app.get("/")
def root():
    return RedirectResponse(url="/docs")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/config")
def provide_config():
    return get_config()


@app.patch("/config")
def update_config(config_model: ConfigModel):
    config = get_config()
    config.update(diagnose=config_model.diagnose)
    return config


# In Starlette, the Exception is special and is not included in normal exception handlers.
@app.exception_handler(Exception)
def exception_handler(request, exc: Exception):
    return PlainTextResponse(str(exc), status_code=500)


# In Starlette, the exceptions other than the Exception are not raised when call_next in the middleware.
@app.exception_handler(CustomHttpError)
def custom_http_error_handler(request, exc: CustomHttpError):
    with logger.contextualize(correlation_id=request.headers.get("X-Correlation-ID")):
        logger.opt(exception=exc).error("Request failed")
    return PlainTextResponse(str(exc), status_code=exc.status_code)


@app.exception_handler(NotImplementedError)
def not_implemented_error_handler(request, exc: NotImplementedError):
    return PlainTextResponse(str(exc), status_code=501)
