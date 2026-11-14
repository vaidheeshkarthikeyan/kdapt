"""
Run the KDAPT supply-planning engine against the demo database (kdapt_demo).

Usage:
    python run_planning.py

Edit kdapt_plan.planning_parameter (service level, cover targets, factory
score weights, risk thresholds) and rerun to see the effect.

Runs as demo_reader (SET ROLE), the same login the Control Tower's planning
runs use, so either can later drop and rebuild the kdapt_plan output tables.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "DBaccess"))
sys.path.insert(0, str(ROOT / "supply-planner"))  # the engine lives with the supply-planner service
from demo_common.db import connect  # noqa: E402
from demo_common.env import setting  # noqa: E402
from app.planner import run_plan  # noqa: E402


def plan() -> dict:
    conn = connect()
    try:
        role = setting("DEMO_PLAN_ROLE", "demo_reader")
        with conn.cursor() as cur:
            cur.execute(f'SET ROLE "{role}"')
        result = run_plan(conn, triggered_by="cli")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    print(f"Planning run {result.run_id}: {result.sku_count} SKUs in {result.seconds}s {result.timings}")
    print(f"  SKU status : {result.status_counts}")
    print(f"  Risk flags : {result.flag_counts}")
    return {"status": result.status_counts, "flags": result.flag_counts}


if __name__ == "__main__":
    plan()
    sys.exit(0)
