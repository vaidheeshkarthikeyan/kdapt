"""
Run the KDAPT supply-planning engine against the demo database.

Usage:
    python run_planning.py                         # KDAPT_AX2014_DB_v3
    python run_planning.py --db KDAPT_AX2014_DB_v3

Edit kdapt_plan.planning_parameter (service level, cover targets, factory
score weights, risk thresholds) and rerun to see the effect.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import psycopg2

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "DBaccess"))
sys.path.insert(0, str(ROOT / "supply-planner"))  # the engine lives with the supply-planner service
from inspect_db import DB_CONFIG  # noqa: E402
from app.planner import run_plan  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--db", default="KDAPT_AX2014_DB_v3")
    args = p.parse_args()
    conn = psycopg2.connect(**{**DB_CONFIG, "dbname": args.db})
    try:
        result = run_plan(conn, triggered_by="cli")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    print(f"Planning run {result.run_id}: {result.sku_count} SKUs in {result.seconds}s {result.timings}")
    print(f"  SKU status : {result.status_counts}")
    print(f"  Risk flags : {result.flag_counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
