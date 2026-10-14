"""
Clone KDAPT_AX2014_DB_v2 -> KDAPT_AX2014_DB_v3 (supply-chain demo base).

v2 normally has live connections (wren-ui / ibis-server), which blocks
CREATE DATABASE ... TEMPLATE, so this streams pg_dump | pg_restore through
the local postgres:14-alpine image (no local PostgreSQL client needed).

Steps:
  1. refuse if the target already exists (never overwrites)
  2. CREATE DATABASE target
  3. docker run postgres:14-alpine: pg_dump -Fc source | pg_restore -d target
  4. verify: exact row count of every table in every non-system schema matches

Usage:
    python clone_db_v3.py                       # v2 -> v3
    python clone_db_v3.py --source X --target Y

Credentials come from DB_CONFIG (inspect_db.py -> repo-root .env).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

import psycopg2
from psycopg2 import sql

from inspect_db import DB_CONFIG

PG_IMAGE = "postgres:14-alpine"


def connect(dbname: str):
    conn = psycopg2.connect(**{**DB_CONFIG, "dbname": dbname})
    conn.autocommit = True
    return conn


def table_counts(dbname: str) -> dict[str, int]:
    conn = connect(dbname)
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT table_schema, table_name FROM information_schema.tables
            WHERE table_type = 'BASE TABLE'
              AND table_schema NOT IN ('pg_catalog', 'information_schema')
            ORDER BY 1, 2
            """
        )
        counts = {}
        for schema, table in cur.fetchall():
            cur.execute(
                sql.SQL("SELECT count(*) FROM {}.{}").format(
                    sql.Identifier(schema), sql.Identifier(table)
                )
            )
            counts[f"{schema}.{table}"] = cur.fetchone()[0]
        return counts
    finally:
        conn.close()


def sync_foreign_keys(source: str, target: str) -> int:
    """Recreate FK constraints that exist in source but not in target.

    pg_restore creates FKs last; if its connection drops (seen over the LAN),
    data and indexes are complete but some FKs are missing. Idempotent.
    """
    fk_sql = """
        SELECT n.nspname, t.relname, c.conname, pg_get_constraintdef(c.oid)
        FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        WHERE c.contype = 'f' AND n.nspname NOT IN ('pg_catalog', 'information_schema')
    """
    src_conn, tgt_conn = connect(source), connect(target)
    try:
        sc, tc = src_conn.cursor(), tgt_conn.cursor()
        sc.execute(fk_sql)
        src_fks = {(r[0], r[1], r[2]): r[3] for r in sc.fetchall()}
        tc.execute(fk_sql)
        tgt_fks = {(r[0], r[1], r[2]) for r in tc.fetchall()}
        missing = sorted(set(src_fks) - tgt_fks)
        for schema, table, name in missing:
            tc.execute(
                sql.SQL("ALTER TABLE {}.{} ADD CONSTRAINT {} ").format(
                    sql.Identifier(schema), sql.Identifier(table), sql.Identifier(name)
                ) + sql.SQL(src_fks[(schema, table, name)])
            )
        return len(missing)
    finally:
        src_conn.close()
        tgt_conn.close()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--source", default="KDAPT_AX2014_DB_v2")
    p.add_argument("--target", default="KDAPT_AX2014_DB_v3")
    p.add_argument("--repair-only", action="store_true",
                   help="skip the copy; only add missing FKs and verify an existing target")
    args = p.parse_args()

    if args.repair_only:
        return finish(args.source, args.target)

    # psycopg2's `with conn:` opens a transaction even in autocommit mode,
    # and CREATE DATABASE cannot run inside one - manage the connection by hand.
    conn = connect(args.source)
    try:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (args.target,))
        if cur.fetchone():
            print(f"Target database {args.target!r} already exists - refusing to overwrite.")
            return 1
        print(f"Creating database {args.target!r} ...")
        cur.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0 ENCODING 'UTF8'").format(
                sql.Identifier(args.target)
            )
        )
    finally:
        conn.close()

    h, port, user = DB_CONFIG["host"], str(DB_CONFIG["port"]), DB_CONFIG["user"]
    pipeline = (
        f'pg_dump -h {h} -p {port} -U {user} -Fc "$SRC_DB" '
        f'| pg_restore -h {h} -p {port} -U {user} -d "$TGT_DB" --no-owner --no-privileges'
    )
    env = {
        **os.environ,
        "PGPASSWORD": DB_CONFIG["password"],
        "SRC_DB": args.source,
        "TGT_DB": args.target,
    }
    print(f"Copying {args.source} -> {args.target} via {PG_IMAGE} (pg_dump | pg_restore) ...")
    result = subprocess.run(
        ["docker", "run", "--rm", "-e", "PGPASSWORD", "-e", "SRC_DB", "-e", "TGT_DB",
         PG_IMAGE, "sh", "-c", pipeline],
        env=env,
    )
    if result.returncode != 0:
        print(f"pg_dump | pg_restore exited {result.returncode} - verifying anyway ...")

    return finish(args.source, args.target)


def finish(source: str, target: str) -> int:
    added = sync_foreign_keys(source, target)
    print(f"Foreign keys added to target: {added}")
    print("Verifying row counts ...")
    src, tgt = table_counts(source), table_counts(target)
    missing = sorted(set(src) - set(tgt))
    diff = sorted(t for t in src if t in tgt and src[t] != tgt[t])
    print(f"  tables: source={len(src)} target={len(tgt)}; "
          f"rows: source={sum(src.values()):,} target={sum(tgt.values()):,}")
    if missing or diff:
        print(f"  MISSING tables: {missing}")
        print(f"  COUNT MISMATCH: {[(t, src[t], tgt[t]) for t in diff]}")
        return 2
    print("  OK - every table present with identical row counts.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
