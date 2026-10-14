"""
supply-planner: KDAPT supply-planning service.

Internal-only (compose network). wren-ui passes the active ModelSet's
connection URL with every request, so the service holds no credentials.

  POST /v1/dashboard            Control Tower data (cached per planning run)
  POST /v1/sku                  one SKU's detail (forecast, projection, factory options)
  POST /v1/parameters           list planning parameters
  POST /v1/parameters/update    change parameters  {"updates": {"service_level": 0.98}}
  POST /v1/run                  run the planning engine
  GET  /health

The database link is slow to connect (~2.5 s) and ~0.5 s per round trip, so
connections are pooled per URL and the dashboard payload is cached until the
next planning run.
"""

from __future__ import annotations

import hashlib
import logging
import threading
from contextlib import contextmanager

import psycopg2
from fastapi import FastAPI, HTTPException
from psycopg2.pool import ThreadedConnectionPool
from pydantic import BaseModel

from app import dashboard as dash
from app.planner import run_plan

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("supply-planner")
app = FastAPI(title="KDAPT supply-planner")

_run_lock = threading.Lock()
_pools: dict[str, ThreadedConnectionPool] = {}
_pools_lock = threading.Lock()
_dashboard_cache: dict[str, tuple[int, dict]] = {}  # url key -> (run_id, payload)


class ConnRequest(BaseModel):
    connectionUrl: str


class SkuRequest(ConnRequest):
    itemId: int


class ParamUpdate(ConnRequest):
    updates: dict[str, float]


def _key(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()


def _pool(url: str) -> ThreadedConnectionPool:
    k = _key(url)
    with _pools_lock:
        if k not in _pools:
            _pools[k] = ThreadedConnectionPool(1, 4, url.rstrip("?"), connect_timeout=15,
                                               keepalives=1, keepalives_idle=30)
        return _pools[k]


@contextmanager
def connect(url: str):
    """Pooled connection in autocommit mode (reads need no transaction round trips)."""
    pool = _pool(url)
    conn = pool.getconn()
    broken = False
    try:
        if not conn.autocommit:
            conn.rollback()
            conn.autocommit = True
        yield conn
    except (psycopg2.OperationalError, psycopg2.InterfaceError):
        broken = True
        raise
    finally:
        pool.putconn(conn, close=broken or conn.closed != 0)


def _with_retry(url: str, fn):
    """Run fn(conn); retry once on a dropped connection (the LAN link drops idle SSL sessions)."""
    try:
        with connect(url) as conn:
            return fn(conn)
    except (psycopg2.OperationalError, psycopg2.InterfaceError):
        logger.warning("database connection dropped; retrying once")
        with connect(url) as conn:
            return fn(conn)


@app.get("/health")
def health():
    return {"ok": True}


def _dashboard(conn, url: str) -> dict:
    run_id = dash.latest_run_id(conn)  # one round trip; None when there is no plan
    if run_id is None:
        return {"ready": False, "reason": "No supply plan in this ModelSet's database yet."}
    cached = _dashboard_cache.get(_key(url))
    if cached and cached[0] == run_id:
        return cached[1]
    payload = dash.dashboard(conn)
    _dashboard_cache[_key(url)] = (run_id, payload)
    return payload


@app.post("/v1/dashboard")
def get_dashboard(req: ConnRequest):
    try:
        return _with_retry(req.connectionUrl, lambda conn: _dashboard(conn, req.connectionUrl))
    except psycopg2.errors.UndefinedTable:
        return {"ready": False, "reason": "This ModelSet's database has no supply-chain (sage) tables."}
    except psycopg2.Error as e:
        logger.exception("dashboard failed")
        raise HTTPException(500, str(e).splitlines()[0])


@app.post("/v1/sku")
def get_sku(req: SkuRequest):
    out = _with_retry(req.connectionUrl, lambda conn: dash.sku_detail(conn, req.itemId))
    if not out:
        raise HTTPException(404, f"SKU {req.itemId} not found in the plan")
    return out


@app.post("/v1/parameters")
def get_parameters(req: ConnRequest):
    return _with_retry(req.connectionUrl, dash.parameters)


@app.post("/v1/parameters/update")
def put_parameters(req: ParamUpdate):
    try:
        return _with_retry(req.connectionUrl, lambda conn: dash.update_parameters(conn, req.updates))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/v1/run")
def run(req: ConnRequest):
    if not _run_lock.acquire(blocking=False):
        raise HTTPException(409, "A planning run is already in progress")
    def plan(conn):
        conn.autocommit = False  # the planner swaps all output tables in one transaction
        try:
            return run_plan(conn, triggered_by="control-tower")
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.autocommit = True

    try:
        result = _with_retry(req.connectionUrl, plan)
        _dashboard_cache.pop(_key(req.connectionUrl), None)
        # warm the cache now: the caller is already waiting on the run, viewers then load instantly
        _with_retry(req.connectionUrl, lambda conn: _dashboard(conn, req.connectionUrl))
        logger.info("planning run %s: %s SKUs in %ss", result.run_id, result.sku_count, result.seconds)
        return result.__dict__
    finally:
        _run_lock.release()
