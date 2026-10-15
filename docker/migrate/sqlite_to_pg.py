"""
One-time copy of wren-ui's metadata from SQLite to PostgreSQL.

Preconditions: the target database already has the full schema (run
`knex migrate:latest` against it with DB_TYPE=pg), and the SQLite file is a
stopped-app snapshot. The script:

  1. checks both sides applied the same knex migrations,
  2. truncates every target table (migrations seed rows such as roles),
  3. copies every table with its ids, converting SQLite storage quirks to
     Postgres types (0/1 -> boolean, epoch-ms or text -> timestamp, text -> json),
  4. resets each id sequence to max(id),
  5. verifies row counts table by table, and rolls back on any mismatch.

Run inside the compose network, e.g. with the supply-planner image (Python +
psycopg2):

  docker compose run --rm --no-deps -v <dir with sqlite + this script>:/work \
      -e PG_URL=postgres://wrenai:kdapt@postgres-kdapt:5432/wren_ui \
      supply-planner python /work/sqlite_to_pg.py /work/db.sqlite3
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
import sys

import psycopg2
from psycopg2 import sql
from psycopg2.extras import execute_values

SKIP = {"knex_migrations", "knex_migrations_lock"}
TIME_TYPES = {"timestamp with time zone", "timestamp without time zone", "date"}
JSON_TYPES = {"json", "jsonb"}


def to_pg(value, pg_type: str):
    if value is None:
        return None
    if pg_type == "boolean":
        return bool(value) if not isinstance(value, str) else value.lower() in ("1", "true", "t")
    if pg_type in TIME_TYPES and isinstance(value, (int, float)):
        # knex/better-sqlite3 stores JS Dates as epoch milliseconds
        secs = value / 1000 if value > 1e11 else value
        return dt.datetime.fromtimestamp(secs, tz=dt.timezone.utc)
    if pg_type in JSON_TYPES:
        if isinstance(value, (bytes, bytearray)):
            value = value.decode()
        try:
            json.loads(value)
            return value  # already valid JSON text; Postgres casts it
        except (TypeError, ValueError):
            return json.dumps(value)  # bare text stored in a JSON column
    return value


def main() -> int:
    src = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
    dst = psycopg2.connect(os.environ["PG_URL"])
    cur = dst.cursor()

    src_migs = {r[0] for r in src.execute("SELECT name FROM knex_migrations")}
    cur.execute("SELECT name FROM knex_migrations")
    dst_migs = {r[0] for r in cur.fetchall()}
    if src_migs != dst_migs:
        print("Migration sets differ:", sorted(src_migs ^ dst_migs))
        return 2

    src_tables = {r[0] for r in src.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")} - SKIP
    cur.execute("SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'")
    dst_tables = {r[0] for r in cur.fetchall()} - SKIP
    if src_tables != dst_tables:
        print("Table sets differ:", sorted(src_tables ^ dst_tables))
        return 2
    tables = sorted(dst_tables)

    try:
        cur.execute("SET session_replication_role = replica")  # load in any order; FKs re-checked below
        cur.execute(sql.SQL("TRUNCATE {} RESTART IDENTITY CASCADE").format(
            sql.SQL(", ").join(sql.Identifier(t) for t in tables)))
        report = []
        for t in tables:
            cur.execute("SELECT column_name, data_type FROM information_schema.columns "
                        "WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position", (t,))
            pg_cols = dict(cur.fetchall())
            sq_cols = [r[1] for r in src.execute(f'PRAGMA table_info("{t}")')]
            missing = [c for c in sq_cols if c not in pg_cols]
            if missing:
                raise RuntimeError(f"{t}: SQLite columns not in Postgres: {missing}")
            rows = src.execute(f'SELECT {", ".join(chr(34) + c + chr(34) for c in sq_cols)} FROM "{t}"').fetchall()
            data = [tuple(to_pg(v, pg_cols[c]) for v, c in zip(r, sq_cols)) for r in rows]
            if data:
                execute_values(cur, sql.SQL("INSERT INTO {} ({}) VALUES %s").format(
                    sql.Identifier(t), sql.SQL(", ").join(map(sql.Identifier, sq_cols))).as_string(cur),
                    data, page_size=500)
            cur.execute("SELECT pg_get_serial_sequence(%s, 'id')", (t,)) if "id" in pg_cols else None
            if "id" in pg_cols and pg_cols["id"] in ("integer", "bigint") and cur.fetchone()[0]:
                cur.execute(sql.SQL(
                    "SELECT setval(pg_get_serial_sequence(%s, 'id'), coalesce(max(id), 1), max(id) IS NOT NULL) "
                    "FROM {}").format(sql.Identifier(t)), (t,))
            report.append((t, len(rows)))
        cur.execute("SET session_replication_role = DEFAULT")

        # verify counts and referential integrity (FKs were not enforced during the load)
        bad = []
        for t, n in report:
            cur.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(t)))
            if cur.fetchone()[0] != n:
                bad.append(t)
        # Loading with session_replication_role = replica bypassed FK triggers, and
        # VALIDATE CONSTRAINT is a no-op on already-valid FKs, so count orphans explicitly.
        cur.execute("""
            SELECT c.conname, t.relname, a.attname, rt.relname, ra.attname
            FROM pg_constraint c
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_class rt ON rt.oid = c.confrelid
            JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
            JOIN pg_attribute ra ON ra.attrelid = c.confrelid AND ra.attnum = c.confkey[1]
            WHERE c.contype = 'f' AND c.connamespace = 'public'::regnamespace""")
        orphans = []
        for name, table, col, ref_table, ref_col in cur.fetchall():
            cur.execute(sql.SQL(
                "SELECT count(*) FROM {t} x WHERE x.{c} IS NOT NULL "
                "AND NOT EXISTS (SELECT 1 FROM {rt} r WHERE r.{rc} = x.{c})").format(
                t=sql.Identifier(table), c=sql.Identifier(col),
                rt=sql.Identifier(ref_table), rc=sql.Identifier(ref_col)))
            n = cur.fetchone()[0]
            if n:
                orphans.append(f"{table}.{col} -> {ref_table}: {n} orphan row(s) ({name})")
        if bad:
            raise RuntimeError(f"row count mismatch in: {bad}")
        dst.commit()
    except Exception:
        dst.rollback()
        raise

    total = sum(n for _, n in report)
    print(f"Copied {total} rows across {len(report)} tables:")
    print("  " + ", ".join(f"{t}={n}" for t, n in report if n))
    print("FK issues:", orphans or "none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
