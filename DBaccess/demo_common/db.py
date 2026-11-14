"""Demo database access: connection, schema reset with safety checks, COPY loader."""

from __future__ import annotations

import io
from contextlib import contextmanager

import pandas as pd
import psycopg2

from demo_common.env import setting


def demo_db_config() -> dict:
    return {
        "host": setting("DEMO_DB_HOST", "127.0.0.1"),
        "port": int(setting("DEMO_DB_PORT", "5433")),
        "user": setting("DEMO_DB_USER", "demo_owner"),
        "password": setting("DEMO_DB_PASSWORD", required=True),
        "dbname": setting("DEMO_DB_NAME", "kdapt_demo"),
    }


def connect():
    return psycopg2.connect(**demo_db_config(), connect_timeout=15)


def schemas_present(cur, schemas: list[str]) -> list[str]:
    cur.execute(
        "SELECT nspname FROM pg_namespace WHERE nspname = ANY(%s) ORDER BY 1",
        (list(schemas),),
    )
    return [r[0] for r in cur.fetchall()]


@contextmanager
def generator_transaction(schemas: list[str], reset: bool):
    """Open one transaction for a generator run that (re)creates `schemas`.

    Refuses any database other than DEMO_DB_NAME, refuses to overwrite
    existing schemas unless reset=True, and drops ONLY the listed schemas.
    Everything is committed at the end or rolled back on error.
    """
    expected = demo_db_config()["dbname"]
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute("SELECT current_database()")
        actual = cur.fetchone()[0]
        if actual != expected:
            raise SystemExit(f"Connected to {actual!r}, expected {expected!r} — refusing")
        existing = schemas_present(cur, schemas)
        if existing and not reset:
            raise SystemExit(
                f"Schemas already exist in {actual}: {', '.join(existing)}. "
                "Re-run with --reset to drop and regenerate them."
            )
        for schema in existing:
            cur.execute(f'DROP SCHEMA "{schema}" CASCADE')
        yield cur
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def copy_frame(cur, schema: str, table: str, df: pd.DataFrame) -> int:
    """Bulk-load a DataFrame into schema.table (columns by name) with COPY."""
    if df.empty:
        return 0
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False, na_rep="\\N")
    buf.seek(0)
    cols = ", ".join(f'"{c}"' for c in df.columns)
    cur.copy_expert(
        f'COPY "{schema}"."{table}" ({cols}) FROM STDIN WITH (FORMAT csv, NULL \'\\N\')',
        buf,
    )
    return len(df)


def load_tables(cur, schema: str, frames: dict[str, pd.DataFrame], order: list[str]) -> dict[str, int]:
    """COPY several frames in FK-safe order; returns row counts per table."""
    counts = {}
    for table in order:
        counts[table] = copy_frame(cur, schema, table, frames[table])
    return counts


def analyze(cur, schemas: list[str]) -> None:
    for schema in schemas:
        cur.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = %s", (schema,)
        )
        for (table,) in cur.fetchall():
            cur.execute(f'ANALYZE "{schema}"."{table}"')
