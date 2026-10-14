"""
supply-planner: KDAPT supply-planning service.

Internal-only (compose network). wren-ui passes the active ModelSet's
connection URL with every request, so the service holds no credentials.

  POST /v1/dashboard            Control Tower data
  POST /v1/sku                  one SKU's detail (forecast, projection, factory options)
  POST /v1/parameters           list planning parameters
  POST /v1/parameters/update    change parameters  {"updates": {"service_level": 0.98}}
  POST /v1/run                  run the planning engine
  GET  /health
"""

from __future__ import annotations

import logging
import threading
from contextlib import contextmanager

import psycopg2
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app import dashboard as dash
from app.planner import run_plan

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("supply-planner")
app = FastAPI(title="KDAPT supply-planner")
_run_lock = threading.Lock()


class ConnRequest(BaseModel):
    connectionUrl: str


class SkuRequest(ConnRequest):
    itemId: int


class ParamUpdate(ConnRequest):
    updates: dict[str, float]


@contextmanager
def connect(url: str):
    conn = psycopg2.connect(url.rstrip("?"), connect_timeout=15)
    try:
        yield conn
    finally:
        conn.close()


def _missing_schema(err: Exception) -> bool:
    return isinstance(err, psycopg2.errors.UndefinedTable)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/v1/dashboard")
def get_dashboard(req: ConnRequest):
    try:
        with connect(req.connectionUrl) as conn:
            return dash.dashboard(conn)
    except psycopg2.Error as e:
        if _missing_schema(e):
            return {"ready": False, "reason": "This ModelSet's database has no supply-chain (sage) tables."}
        logger.exception("dashboard failed")
        raise HTTPException(500, str(e).splitlines()[0])


@app.post("/v1/sku")
def get_sku(req: SkuRequest):
    with connect(req.connectionUrl) as conn:
        out = dash.sku_detail(conn, req.itemId)
    if not out:
        raise HTTPException(404, f"SKU {req.itemId} not found in the plan")
    return out


@app.post("/v1/parameters")
def get_parameters(req: ConnRequest):
    with connect(req.connectionUrl) as conn:
        return dash.parameters(conn)


@app.post("/v1/parameters/update")
def put_parameters(req: ParamUpdate):
    try:
        with connect(req.connectionUrl) as conn:
            return dash.update_parameters(conn, req.updates)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/v1/run")
def run(req: ConnRequest):
    if not _run_lock.acquire(blocking=False):
        raise HTTPException(409, "A planning run is already in progress")
    try:
        with connect(req.connectionUrl) as conn:
            result = run_plan(conn, triggered_by="control-tower")
        logger.info("planning run %s: %s SKUs in %ss", result.run_id, result.sku_count, result.seconds)
        return result.__dict__
    finally:
        _run_lock.release()
