"""
extend_v2_fks.py - add more FK constraints to KDAPT_AX2014_DB_v2 incrementally.

Two phases:

  Phase 1 - Category-1 isolates (hand-curated from isolate_suggestions.txt).
            These are verified high-confidence relationships that the original
            discovery missed because the owner table had repeated natural-keys
            across companies (legitimate AX shape) so its composite-uniqueness
            test failed in the first build.

            For each owner here we add a UNIQUE constraint and then FK
            constraints for every referrer.

  Phase 2 - WORKER_REF (HcmWorker.RECID references).
            Reads output/relationships_supplement.json (produced by
            `discover_relationships.py --quick-role-only`).

            AX uses 0 as the "unassigned" sentinel for bigint RECID
            references. Convert 0 -> NULL on each *WORKER column first, then
            re-validate, then add FK with MATCH SIMPLE so NULL bypasses the
            FK check (workers without an assigned salesperson are fine).

For each FK candidate the script:
  - verifies owner uniqueness on (own_col, DATAAREAID, PARTITION)
  - runs an anti-join in v2 (the live target DB) for unmatched referrer rows
  - if clean, adds the FK; otherwise logs every offending row to
    public._migration_exceptions and skips the FK

All changes happen ONLY in KDAPT_AX2014_DB_v2. The source DB is not touched.

Usage:
    python extend_v2_fks.py --dry-run            # default: report only
    python extend_v2_fks.py --apply --confirm=YES  # write to v2
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import psycopg2

sys.path.insert(0, str(Path(__file__).parent))
from inspect_db import DB_CONFIG  # noqa: E402

OUTPUT_DIR = Path(__file__).parent / "output"
TARGET_DB  = "KDAPT_AX2014_DB_v2"
SCOPING    = ("DATAAREAID", "PARTITION")


# Hand-curated from isolate_suggestions.txt (Category 1 in our analysis).
# Each entry: (owner_table, owner_col, [(referrer_schema, referrer_table, referrer_col), ...])
CATEGORY_1 = [
    ("TaxGroupHeading", "TAXGROUP", [
        ("AX_DB", "CustInvoiceJour",     "TAXGROUP"),
        ("AX_DB", "CustInvoiceTrans",    "TAXGROUP"),
        ("AX_DB", "CustTable",           "TAXGROUP"),
        ("AX_DB", "SalesLine",           "TAXGROUP"),
        ("AX_DB", "SalesTable",          "TAXGROUP"),
        ("AX_DB", "PurchLine",           "TAXGROUP"),
        ("AX_DB", "PurchTable",          "TAXGROUP"),
        ("AX_DB", "VendInvoiceTrans",    "TAXGROUP"),
        ("AX_DB", "VendTable",           "TAXGROUP"),
        ("AX_DB", "LedgerJournalTrans",  "TAXGROUP"),
    ]),
    ("TaxItemGroupHeading", "TAXITEMGROUP", [
        ("AX_DB", "VendInvoiceTrans",    "TAXITEMGROUP"),
        ("AX_DB", "CustInvoiceTrans",    "TAXITEMGROUP"),
        ("AX_DB", "PurchLine",           "TAXITEMGROUP"),
        ("AX_DB", "LedgerJournalTrans",  "TAXITEMGROUP"),
    ]),
    ("AssetLedger", "POSTINGPROFILE", [
        ("AX_DB", "AssetBook",           "POSTINGPROFILE"),
        ("AX_DB", "AssetTrans",          "POSTINGPROFILE"),
    ]),
    # Role-named: WorkCalendarTable.CALENDARID <- CustTable.SALESCALENDARID
    ("WorkCalendarTable", "CALENDARID", [
        ("AX_DB", "CustTable",           "SALESCALENDARID"),
    ]),
]

# DirPartyView and DirAddressBookPartyAllView are VIEWS - Postgres won't allow
# FK constraints to/from views. Documented here for completeness; the user
# can wire them up through Wren AI MDL relationships instead.


def q(name): return '"' + name.replace('"', '""') + '"'


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def connect_v2():
    cfg = {**DB_CONFIG, "dbname": TARGET_DB}
    return psycopg2.connect(**cfg, connect_timeout=15)


def composite_is_unique(conn, sch, tbl, cols):
    quoted = ", ".join(q(c) for c in cols)
    wh = " AND ".join(f"{q(c)} IS NOT NULL" for c in cols)
    sql = (f"SELECT COUNT(*), COUNT(DISTINCT ROW({quoted})) "
           f"FROM {q(sch)}.{q(tbl)} WHERE {wh}")
    with conn.cursor() as cur:
        cur.execute(sql)
        total, distinct = cur.fetchone()
    return total > 0 and total == distinct, total, distinct


def has_unique_constraint(conn, sch, tbl, cols):
    """Check if a UNIQUE constraint already exists on these columns."""
    sql = """
        SELECT con.conname, array_agg(att.attname ORDER BY u.ord)
        FROM   pg_constraint con
        JOIN   pg_class      c ON c.oid = con.conrelid
        JOIN   pg_namespace  n ON n.oid = c.relnamespace
        JOIN   unnest(con.conkey) WITH ORDINALITY u(attnum, ord) ON true
        JOIN   pg_attribute  att ON att.attrelid = c.oid AND att.attnum = u.attnum
        WHERE  n.nspname = %s AND c.relname = %s AND con.contype IN ('u', 'p')
        GROUP  BY con.conname
    """
    with conn.cursor() as cur:
        cur.execute(sql, (sch, tbl))
        for cname, ccols in cur.fetchall():
            if list(ccols) == list(cols):
                return cname
    return None


def find_unmatched(conn, ref_sch, ref_tbl, ref_cols, own_sch, own_tbl, own_cols,
                    extra_pred=None):
    """Anti-join: return rows in ref where there's no matching row in own."""
    on = " AND ".join(f"r.{q(rc)} = o.{q(oc)}"
                       for rc, oc in zip(ref_cols, own_cols))
    nonnull = " AND ".join(f"r.{q(c)} IS NOT NULL" for c in ref_cols)
    if extra_pred:
        nonnull += f" AND ({extra_pred})"
    sql = (
        f'SELECT r."RECID", '
        f'       {", ".join(f"r.{q(c)}" for c in ref_cols)} '
        f'FROM   {q(ref_sch)}.{q(ref_tbl)} r '
        f'LEFT JOIN {q(own_sch)}.{q(own_tbl)} o ON {on} '
        f'WHERE  {nonnull} '
        f'  AND  o.{q(own_cols[0])} IS NULL'
    )
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def add_fk(conn, ref_sch, ref_tbl, ref_cols, own_sch, own_tbl, own_cols,
            fk_name):
    sql = (
        f'ALTER TABLE {q(ref_sch)}.{q(ref_tbl)} '
        f'ADD CONSTRAINT {q(fk_name)} '
        f'FOREIGN KEY ({", ".join(q(c) for c in ref_cols)}) '
        f'REFERENCES {q(own_sch)}.{q(own_tbl)} '
        f'({", ".join(q(c) for c in own_cols)}) '
        f'MATCH SIMPLE'
    )
    with conn.cursor() as cur:
        cur.execute(sql)


def add_unique(conn, sch, tbl, cols, name):
    sql = (
        f'ALTER TABLE {q(sch)}.{q(tbl)} '
        f'ADD CONSTRAINT {q(name)} UNIQUE '
        f'({", ".join(q(c) for c in cols)})'
    )
    with conn.cursor() as cur:
        cur.execute(sql)


def add_index(conn, sch, tbl, cols, name):
    sql = (
        f'CREATE INDEX IF NOT EXISTS {q(name)} '
        f'ON {q(sch)}.{q(tbl)} ({", ".join(q(c) for c in cols)})'
    )
    with conn.cursor() as cur:
        cur.execute(sql)


def log_exceptions(conn, exceptions):
    if not exceptions:
        return
    with conn.cursor() as cur:
        for e in exceptions:
            cur.execute(
                "INSERT INTO public._migration_exceptions "
                "(schema_name, table_name, recid, error_class, "
                " error_detail, source_row) "
                "VALUES (%s, %s, %s, %s, %s, %s::jsonb)",
                (e["schema_name"], e["table_name"], e["recid"],
                 e["error_class"], e["error_detail"], e["source_row"]),
            )


# ---------------------------------------------------------------------------
# Phase 1 - Category-1 (text-keyed FKs to lookup tables)
# ---------------------------------------------------------------------------

def phase1_category1(conn, dry_run):
    print()
    print("=" * 80)
    print("Phase 1: Category-1 FKs (TaxGroupHeading, TaxItemGroupHeading, "
          "AssetLedger, WorkCalendarTable)")
    print("=" * 80)

    fks_added = 0
    fks_skipped = 0
    exceptions = []
    conn.autocommit = False

    for owner_tbl, owner_col, referrers in CATEGORY_1:
        owner_sch = "AX_DB"
        own_cols = [owner_col, *SCOPING]
        print(f"\n>>> Owner: {owner_sch}.{owner_tbl}.{owner_col}  "
              f"({len(referrers)} referrers)")

        # Step A: ensure UNIQUE on (owner_col, DATAAREAID, PARTITION)
        existing = has_unique_constraint(conn, owner_sch, owner_tbl, own_cols)
        if existing:
            print(f"    UNIQUE already exists: {existing}")
        else:
            ok, total, distinct = composite_is_unique(
                conn, owner_sch, owner_tbl, own_cols
            )
            print(f"    Composite uniqueness: {distinct}/{total} "
                  f"distinct - {'OK' if ok else 'FAILS'}")
            if not ok:
                print(f"    [skip owner] cannot add UNIQUE - skipping its FKs")
                fks_skipped += len(referrers)
                continue
            uq_name = f"uq_{owner_tbl}__{owner_col}"[:63]
            if dry_run:
                print(f"    [dry-run] would add UNIQUE {uq_name}")
            else:
                try:
                    add_unique(conn, owner_sch, owner_tbl, own_cols, uq_name)
                    conn.commit()
                    print(f"    Added UNIQUE: {uq_name}")
                except psycopg2.Error as exc:
                    conn.rollback()
                    print(f"    [FAILED] could not add UNIQUE: {exc}")
                    fks_skipped += len(referrers)
                    continue

        # Step B: per referrer, anti-join + add FK
        for ref_sch, ref_tbl, ref_col in referrers:
            ref_cols = [ref_col, *SCOPING]
            fk_name = f"fk_{ref_tbl}__{ref_col}__{owner_tbl}"[:63]
            ix_name = f"ix_{ref_tbl}__{ref_col}"[:63]
            try:
                bad = find_unmatched(conn, ref_sch, ref_tbl, ref_cols,
                                      owner_sch, owner_tbl, own_cols)
                conn.rollback()
            except psycopg2.Error as exc:
                conn.rollback()
                print(f"    [{ref_tbl}.{ref_col}] anti-join FAILED: {exc}")
                fks_skipped += 1
                continue

            if bad:
                fks_skipped += 1
                print(f"    [SKIP FK] {ref_tbl}.{ref_col}  "
                      f"({len(bad)} unmatched rows)")
                for row in bad:
                    recid = row[0]
                    vals = {c: (None if v is None else str(v))
                            for c, v in zip(ref_cols, row[1:])}
                    exceptions.append({
                        "schema_name": ref_sch,
                        "table_name":  ref_tbl,
                        "recid":       recid,
                        "error_class": "FKViolation",
                        "error_detail": (
                            f"FK {fk_name} would fail: no row in "
                            f"{owner_tbl} matches "
                            + ", ".join(f"{c}={vals[c]!r}" for c in ref_cols)
                        )[:500],
                        "source_row":  json.dumps(vals),
                    })
                continue

            if dry_run:
                print(f"    [dry-run] {ref_tbl}.{ref_col}  -> would add "
                      f"index + FK")
                fks_added += 1
                continue
            try:
                add_index(conn, ref_sch, ref_tbl, ref_cols, ix_name)
                add_fk(conn, ref_sch, ref_tbl, ref_cols,
                        owner_sch, owner_tbl, own_cols, fk_name)
                conn.commit()
                fks_added += 1
                print(f"    [add ] {ref_tbl}.{ref_col}  -> {fk_name}")
            except psycopg2.Error as exc:
                conn.rollback()
                fks_skipped += 1
                print(f"    [FAIL] {ref_tbl}.{ref_col}: {exc}")

    if not dry_run:
        log_exceptions(conn, exceptions)
        conn.commit()

    return fks_added, fks_skipped, len(exceptions)


# ---------------------------------------------------------------------------
# Phase 2 - WORKER_REF (HcmWorker.RECID, with 0 -> NULL transform)
# ---------------------------------------------------------------------------

def phase2_worker_ref(conn, dry_run):
    print()
    print("=" * 80)
    print("Phase 2: WORKER_REF FKs to HcmWorker.RECID "
          "(0 -> NULL transform first)")
    print("=" * 80)

    sup_path = OUTPUT_DIR / "relationships_supplement.json"
    if not sup_path.exists():
        print(f"  no {sup_path} - run "
              f"`discover_relationships.py --quick-role-only` first; skipping")
        return 0, 0, 0
    sup = json.loads(sup_path.read_text(encoding="utf-8"))
    candidates = [r for r in sup["relationships"] if r["rule"] == "WORKER_REF"]
    print(f"  {len(candidates)} WORKER_REF candidates from supplement")

    own_sch, own_tbl = "AX_DB", "HcmWorker"
    own_col = "RECID"

    fks_added = 0
    fks_skipped = 0
    exceptions = []
    conn.autocommit = False

    for c in candidates:
        ref_sch = c["referrer_schema"]
        ref_tbl = c["referrer_table"]
        ref_col = c["ref_col"]
        fk_name = f"fk_{ref_tbl}__{ref_col}__HcmWorker"[:63]
        ix_name = f"ix_{ref_tbl}__{ref_col}"[:63]
        print(f"\n  -> {ref_sch}.{ref_tbl}.{ref_col}")

        # Step 1: convert 0 -> NULL
        if dry_run:
            with conn.cursor() as cur:
                cur.execute(
                    f'SELECT COUNT(*) FROM {q(ref_sch)}.{q(ref_tbl)} '
                    f'WHERE {q(ref_col)} = 0'
                )
                n_zeros = cur.fetchone()[0]
            conn.rollback()
            print(f"    [dry-run] would NULL out {n_zeros} rows where "
                  f"{ref_col}=0")
        else:
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f'UPDATE {q(ref_sch)}.{q(ref_tbl)} '
                        f'SET {q(ref_col)} = NULL '
                        f'WHERE {q(ref_col)} = 0'
                    )
                    n_nulled = cur.rowcount
                conn.commit()
                print(f"    NULLed {n_nulled} '0' sentinels in {ref_col}")
            except psycopg2.Error as exc:
                conn.rollback()
                print(f"    [FAIL] could not NULL sentinels: {exc}")
                fks_skipped += 1
                continue

        # Step 2: anti-join after the 0-NULL pass
        try:
            bad = find_unmatched(conn, ref_sch, ref_tbl, [ref_col],
                                  own_sch, own_tbl, [own_col])
            conn.rollback()
        except psycopg2.Error as exc:
            conn.rollback()
            print(f"    [FAIL] anti-join: {exc}")
            fks_skipped += 1
            continue

        if bad:
            fks_skipped += 1
            print(f"    [SKIP FK] {len(bad)} rows still don't match a worker")
            for row in bad[:50]:  # cap exception logging
                exceptions.append({
                    "schema_name": ref_sch,
                    "table_name":  ref_tbl,
                    "recid":       row[0],
                    "error_class": "FKViolation",
                    "error_detail": (
                        f"FK {fk_name} would fail: no HcmWorker.RECID = "
                        f"{row[1]} (after 0->NULL transform)"
                    )[:500],
                    "source_row":  json.dumps({ref_col: str(row[1])}),
                })
            continue

        # Step 3: add FK (single-column FK; HcmWorker.RECID is the PK)
        if dry_run:
            print(f"    [dry-run] would add FK {fk_name}")
            fks_added += 1
            continue
        try:
            add_index(conn, ref_sch, ref_tbl, [ref_col], ix_name)
            add_fk(conn, ref_sch, ref_tbl, [ref_col],
                    own_sch, own_tbl, [own_col], fk_name)
            conn.commit()
            fks_added += 1
            print(f"    [add ] {fk_name}")
        except psycopg2.Error as exc:
            conn.rollback()
            fks_skipped += 1
            print(f"    [FAIL] {fk_name}: {exc}")

    if not dry_run:
        log_exceptions(conn, exceptions)
        conn.commit()
    return fks_added, fks_skipped, len(exceptions)


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true",
                   help="Actually modify KDAPT_AX2014_DB_v2. Requires --confirm=YES.")
    p.add_argument("--confirm", default="",
                   help="Must be 'YES' alongside --apply.")
    p.add_argument("--dry-run", action="store_true",
                   help="Default behaviour. Reports planned changes without "
                        "modifying the target DB.")
    args = p.parse_args()

    dry = not args.apply or args.confirm != "YES"
    if args.apply and args.confirm != "YES":
        print("ABORT: --apply requires --confirm=YES.", file=sys.stderr)
        sys.exit(2)

    print(f"Target DB: {TARGET_DB} @ {DB_CONFIG['host']}:{DB_CONFIG['port']}")
    print(f"Mode     : {'APPLY (writes)' if not dry else 'DRY-RUN (no writes)'}")

    conn = connect_v2()
    try:
        a1, s1, e1 = phase1_category1(conn, dry)
        a2, s2, e2 = phase2_worker_ref(conn, dry)
    finally:
        conn.close()

    print()
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"Phase 1 (Category-1) : added {a1}, skipped {s1}, "
          f"exceptions logged {e1}")
    print(f"Phase 2 (WORKER_REF) : added {a2}, skipped {s2}, "
          f"exceptions logged {e2}")
    print(f"Total FKs added      : {a1 + a2}")
    print(f"Mode                 : {'DRY-RUN' if dry else 'APPLIED'}")


if __name__ == "__main__":
    main()
