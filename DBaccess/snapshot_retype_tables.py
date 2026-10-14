"""
snapshot_retype_tables.py - in-DB safety net before retype_text_dates.py.

Copies the 7 tables that own the 47 text-date columns into a separate
`retype_backup` schema, IN THE SAME remote database. No local tooling, no
pg_dump, nothing leaves the server - just `CREATE TABLE ... AS SELECT *`.

This is the rollback source if the retype succeeds but is later judged wrong
(a bad conversion, a broken downstream consumer, changed mind). A *failed*
retype needs no backup - it is one atomic transaction that rolls back.

Tables (from output/text_shift_plan.json): CURRENCY, CustInvoiceJour,
InventLocation, InventTable, LedgerJournalTrans, VendInvoiceTrans,
WMSPickingRoute  (~22k rows total - trivial).

Idempotent: drops and recreates retype_backup.* each run. Verifies row-count
parity per table and aborts if any mismatch.

    python snapshot_retype_tables.py --apply --confirm=YES --db KDAPT_AX2014_DB_v2
    python snapshot_retype_tables.py --verify --db KDAPT_AX2014_DB_v2   # check only

RESTORE (manual, only if ever needed - run by a human, per table):
  -- 1. widen the retyped cols back to text
  ALTER TABLE "AX_DB"."<tbl>" ALTER COLUMN "<col>" TYPE text USING NULL;  (each col)
  -- 2. copy original text back, keyed by RECID
  UPDATE "AX_DB"."<tbl>" t
     SET "<col>" = b."<col>"            -- repeat for each retyped col
    FROM "retype_backup"."<tbl>" b
   WHERE t."RECID" = b."RECID";
  -- 3. (optional) restore original varchar(N) lengths; recreate views if needed
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import psycopg2

sys.path.insert(0, str(Path(__file__).parent))
from inspect_db import DB_CONFIG  # noqa: E402

OUTPUT_DIR = Path(__file__).parent / "output"
PLAN_PATH = OUTPUT_DIR / "text_shift_plan.json"
BK_SCHEMA = "retype_backup"


def q(n: str) -> str:
    return '"' + n.replace('"', '""') + '"'


def affected_tables():
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    return sorted({(c["schema"], c["table"]) for c in plan["columns"]})


def connect():
    return psycopg2.connect(**DB_CONFIG, connect_timeout=45, keepalives=1,
                            keepalives_idle=30, keepalives_interval=10,
                            keepalives_count=5)


def counts(cur, sch, tbl):
    cur.execute(f'SELECT count(*) FROM {q(sch)}.{q(tbl)}')
    return cur.fetchone()[0]


def do_verify(conn):
    cur = conn.cursor()
    tabs = affected_tables()
    print(f"{'TABLE':<28}{'SRC':>10}{'BACKUP':>10}  STATUS")
    allok = True
    for sch, tbl in tabs:
        src = counts(cur, sch, tbl)
        cur.execute("SELECT 1 FROM information_schema.tables "
                    "WHERE table_schema=%s AND table_name=%s",
                    (BK_SCHEMA, tbl))
        if not cur.fetchone():
            print(f"{tbl:<28}{src:>10}{'-':>10}  MISSING")
            allok = False
            continue
        bk = counts(cur, BK_SCHEMA, tbl)
        ok = src == bk
        allok &= ok
        print(f"{tbl:<28}{src:>10}{bk:>10}  {'OK' if ok else 'MISMATCH'}")
    print("RESULT:", "backup present & consistent" if allok
          else "backup MISSING or inconsistent")
    return allok


def do_apply(conn, args):
    if args.confirm != "YES":
        raise SystemExit("Refusing: --apply requires --confirm=YES")
    tabs = affected_tables()
    conn.autocommit = False
    cur = conn.cursor()
    cur.execute("SELECT current_database()")
    if cur.fetchone()[0] != DB_CONFIG["dbname"]:
        raise RuntimeError("wrong DB")
    cur.execute("SET statement_timeout=0")
    cur.execute("SET idle_in_transaction_session_timeout=0")
    try:
        cur.execute(f'CREATE SCHEMA IF NOT EXISTS {q(BK_SCHEMA)}')
        manifest = []
        for sch, tbl in tabs:
            src = counts(cur, sch, tbl)
            cur.execute(f'DROP TABLE IF EXISTS {q(BK_SCHEMA)}.{q(tbl)}')
            cur.execute(f'CREATE TABLE {q(BK_SCHEMA)}.{q(tbl)} AS '
                        f'SELECT * FROM {q(sch)}.{q(tbl)}')
            bk = counts(cur, BK_SCHEMA, tbl)
            if src != bk:
                raise RuntimeError(
                    f"{tbl}: copied {bk} != source {src} - abort")
            print(f"  {sch}.{tbl}: {bk} rows -> {BK_SCHEMA}.{tbl}")
            manifest.append({"table": f"{sch}.{tbl}", "rows": bk})
        cur.execute(
            f'CREATE TABLE IF NOT EXISTS {q(BK_SCHEMA)}."_manifest" '
            f'(created_at timestamptz, payload jsonb)')
        cur.execute(f'INSERT INTO {q(BK_SCHEMA)}."_manifest" VALUES (%s,%s)',
                    (datetime.now(timezone.utc),
                     json.dumps({"db": DB_CONFIG["dbname"],
                                 "tables": manifest})))
        conn.commit()
        print(f"COMMIT. Backup schema {BK_SCHEMA!r} holds "
              f"{len(tabs)} tables.")
    except Exception:
        conn.rollback()
        print("ROLLBACK - no backup created.")
        raise


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    p.add_argument("--verify", action="store_true")
    p.add_argument("--db", default=None)
    p.add_argument("--confirm", default="")
    a = p.parse_args()
    if a.db:
        DB_CONFIG["dbname"] = a.db
    print(f"Connecting {DB_CONFIG['dbname']} @ {DB_CONFIG['host']}:"
          f"{DB_CONFIG['port']} ...")
    conn = connect()
    conn.autocommit = True
    try:
        if a.apply:
            do_apply(conn, a)
        else:
            do_verify(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
