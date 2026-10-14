"""
Database inspector for the KDAPT AX Postgres database.

Connects to the configured database, enumerates every user table, gathers
column metadata, counts rows, and writes two output artifacts under ./output:

  1. schema.mdl.json     - Wren-style MDL JSON (catalog/schema/models/columns)
  2. schema_report.txt   - Human-readable per-table summary with row counts

Credentials are taken from environment variables when present, otherwise the
defaults provided for the AX2014 database are used. Override any of:
    DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME

Usage:
    python inspect_db.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
from psycopg2.extras import RealDictCursor


def _load_local_env() -> None:
    """Load KEY=VALUE lines from the repo-root .env (gitignored) so DB
    credentials need not be typed per shell. Variables already set in the
    environment win."""
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


_load_local_env()


DB_CONFIG = {
    "host":     os.getenv("DB_HOST",     "192.168.3.251"),
    "port":     int(os.getenv("DB_PORT", "7432")),
    "user":     os.getenv("DB_USER",     "wrenai"),
    "password": os.getenv("DB_PASSWORD"),
    "dbname":   os.getenv("DB_NAME",     "KDAPT_AX2014_DB"),
}

OUTPUT_DIR = Path(__file__).parent / "output"


# ---------------------------------------------------------------------------
# Catalog queries
# ---------------------------------------------------------------------------

def fetch_tables(conn):
    """Return a list of (schema, table) tuples for every base user table."""
    sql = """
        SELECT table_schema, table_name
        FROM   information_schema.tables
        WHERE  table_type = 'BASE TABLE'
          AND  table_schema NOT IN ('pg_catalog', 'information_schema')
        ORDER  BY table_schema, table_name
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def fetch_columns(conn, schema, table):
    sql = """
        SELECT column_name,
               data_type,
               is_nullable,
               character_maximum_length,
               numeric_precision,
               numeric_scale,
               column_default,
               ordinal_position
        FROM   information_schema.columns
        WHERE  table_schema = %s AND table_name = %s
        ORDER  BY ordinal_position
    """
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql, (schema, table))
        return cur.fetchall()


def count_rows(conn, schema, table):
    """Return exact COUNT(*) for a table; on failure return an error string."""
    qualified = f'"{schema}"."{table}"'
    try:
        with conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) FROM {qualified}")
            return cur.fetchone()[0]
    except psycopg2.Error as exc:
        conn.rollback()
        msg = (exc.pgerror or str(exc)).strip().splitlines()[0]
        return f"ERROR: {msg}"


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def build_schema(conn):
    info = {
        "database":     DB_CONFIG["dbname"],
        "host":         DB_CONFIG["host"],
        "port":         DB_CONFIG["port"],
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "schemas":      {},
    }

    tables = fetch_tables(conn)
    print(f"Found {len(tables)} table(s). Inspecting...")

    for idx, (schema, table) in enumerate(tables, start=1):
        print(f"  [{idx:>4}/{len(tables)}] {schema}.{table}")
        cols = fetch_columns(conn, schema, table)
        rows = count_rows(conn, schema, table)

        bucket = info["schemas"].setdefault(schema, {"tables": {}})
        bucket["tables"][table] = {
            "row_count": rows,
            "columns": [
                {
                    "name":       c["column_name"],
                    "type":       c["data_type"],
                    "nullable":   c["is_nullable"] == "YES",
                    "max_length": c["character_maximum_length"],
                    "precision":  c["numeric_precision"],
                    "scale":      c["numeric_scale"],
                    "default":    c["column_default"],
                }
                for c in cols
            ],
        }
    return info


# ---------------------------------------------------------------------------
# Output writers
# ---------------------------------------------------------------------------

def render_type(col):
    t = col["type"]
    if col["max_length"]:
        return f"{t}({col['max_length']})"
    if col["precision"]:
        if col["scale"]:
            return f"{t}({col['precision']},{col['scale']})"
        return f"{t}({col['precision']})"
    return t


def write_mdl_json(info, path):
    """Emit a Wren-style MDL JSON describing every table as a model."""
    models = []
    for schema_name, schema_data in info["schemas"].items():
        for table_name, table_data in schema_data["tables"].items():
            models.append({
                "name": f"{schema_name}.{table_name}",
                "tableReference": {
                    "schema": schema_name,
                    "table":  table_name,
                },
                "rowCount": table_data["row_count"],
                "columns": [
                    {
                        "name":    c["name"],
                        "type":    render_type(c),
                        "notNull": not c["nullable"],
                    }
                    for c in table_data["columns"]
                ],
            })

    mdl = {
        "catalog":      info["database"],
        "schema":       "public",
        "generatedAt":  info["generated_at"],
        "models":       models,
    }
    path.write_text(json.dumps(mdl, indent=2, default=str), encoding="utf-8")


def write_text_report(info, path):
    out = []
    bar = "=" * 78
    sub = "-" * 78
    out += [bar, "  DATABASE SCHEMA REPORT", bar]
    out.append(f"Database  : {info['database']}")
    out.append(f"Host:Port : {info['host']}:{info['port']}")
    out.append(f"Generated : {info['generated_at']}")

    total_tables = sum(len(s["tables"]) for s in info["schemas"].values())
    total_rows = 0
    for s in info["schemas"].values():
        for t in s["tables"].values():
            if isinstance(t["row_count"], int):
                total_rows += t["row_count"]

    out.append("")
    out.append(f"Schemas       : {len(info['schemas'])}")
    out.append(f"Total tables  : {total_tables}")
    out.append(f"Total rows    : {total_rows:,} (sum of successfully-counted tables)")
    out.append("")

    for schema_name, schema_data in info["schemas"].items():
        tables = schema_data["tables"]
        out += ["", sub,
                f"SCHEMA: {schema_name}    ({len(tables)} tables)",
                sub]
        for table_name, table_data in tables.items():
            rc = table_data["row_count"]
            rc_str = f"{rc:,}" if isinstance(rc, int) else str(rc)
            out.append("")
            out.append(f"Table: {schema_name}.{table_name}    [rows: {rc_str}]")
            out.append(f"  {'COLUMN':<40} {'TYPE':<24} {'NULL':<5} {'DEFAULT'}")
            out.append(f"  {'-' * 40} {'-' * 24} {'-' * 5} {'-' * 16}")
            for col in table_data["columns"]:
                nn = "Y" if col["nullable"] else "N"
                default = col["default"] if col["default"] is not None else ""
                out.append(
                    f"  {col['name']:<40} {render_type(col):<24} {nn:<5} {default}"
                )

    path.write_text("\n".join(out) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def main():
    cfg = DB_CONFIG
    print(f"Connecting to {cfg['host']}:{cfg['port']}/{cfg['dbname']} as {cfg['user']} ...")
    try:
        conn = psycopg2.connect(**cfg, connect_timeout=15)
    except psycopg2.OperationalError as exc:
        print(f"FAILED to connect: {exc}", file=sys.stderr)
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    try:
        info = build_schema(conn)
    finally:
        conn.close()

    json_path = OUTPUT_DIR / "schema.mdl.json"
    txt_path  = OUTPUT_DIR / "schema_report.txt"

    write_mdl_json(info, json_path)
    write_text_report(info, txt_path)

    print()
    print(f"Wrote: {json_path}")
    print(f"Wrote: {txt_path}")


if __name__ == "__main__":
    main()
