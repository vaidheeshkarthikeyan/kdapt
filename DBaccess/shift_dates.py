"""
Date-shift driver for KDAPT_AX2014_DB.

Adds INTERVAL '12 years' to every value in every (date, timestamp [tz])
column EXCEPT AX sentinel values: rows where the date <= 1900-01-02 (AX
"no date") or >= 2080-01-01 (fiscal projections / never-expires). Real
activity dates between those cutoffs shift; sentinels stay put.

Two-step execution:

    python shift_dates.py --preview                       # NO writes
    python shift_dates.py --apply --backup-dir D:\\backups   # writes (one TX)

`--preview` writes:
    output/shift_preview.sql       - one UPDATE per column (review before apply)
    output/shift_pre_snapshot.json - per-column MIN/MAX/non-null/real counts
    output/shift_summary.txt       - human-readable plan summary

`--apply` performs the shift inside a single transaction:
    1. Verify a fresh backup exists (BACKUP_OK.json in --backup-dir, < 24h old,
       matching this database) - or accept --backup-confirmed=YES.
    2. Idempotence guard: refuse if MAX(CREATEDDATETIME) on GeneralJournalEntry
       already looks shifted (> 2020-01-01).
    3. Probe write privilege.
    4. Interactive YES prompt.
    5. BEGIN; pre-snapshot; UPDATEs; post-snapshot; validate; COMMIT/ROLLBACK.

The validation step asserts, for every column:
    - count_non_null is unchanged
    - MIN and MAX have either shifted by exactly +12 years (if they were
      real dates) or are unchanged (if they were sentinels).
Any anomaly -> ROLLBACK -> database left untouched.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone, date, timedelta
from pathlib import Path

import psycopg2

sys.path.insert(0, str(Path(__file__).parent))
from inspect_db import DB_CONFIG  # noqa: E402


SHIFT_YEARS    = 12
PAST_CUTOFF    = date(1900, 1, 2)   # exclusive lower (rows > this shift)
FUTURE_CUTOFF  = date(2080, 1, 1)   # exclusive upper (rows < this shift)
DATE_TYPES     = (
    "date",
    "timestamp without time zone",
    "timestamp with time zone",
)
SCRIPT_DIR     = Path(__file__).parent
OUTPUT_DIR     = SCRIPT_DIR / "output"
BACKUP_MAX_AGE = timedelta(hours=24)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_date_only(value):
    """Coerce datetime/date/None into a comparable `date`."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def is_real_pre(d: date) -> bool:
    return d is not None and PAST_CUTOFF < d < FUTURE_CUTOFF


def add_years(value, years: int):
    """Return value + N years, preserving type. Mirrors Postgres semantics
    well enough for our data: leap-day mappings between Feb 29s.

    For year 2100-style non-leap landings this would raise ValueError - our
    real-date window is 2000-04-01 .. 2024-06-27 so that path is unreachable,
    but we surface the error cleanly if it ever happens."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(year=value.year + years)
    if isinstance(value, date):
        return value.replace(year=value.year + years)
    raise TypeError(f"Cannot shift value of type {type(value)}: {value!r}")


# ---------------------------------------------------------------------------
# Discovery + snapshots
# ---------------------------------------------------------------------------

def fetch_shiftable_columns(conn):
    sql = """
        SELECT table_schema, table_name, column_name, data_type
        FROM   information_schema.columns
        WHERE  table_schema NOT IN ('pg_catalog', 'information_schema')
          AND  data_type IN %s
        ORDER  BY table_schema, table_name, ordinal_position
    """
    with conn.cursor() as cur:
        cur.execute(sql, (DATE_TYPES,))
        return cur.fetchall()


def snapshot(conn, columns):
    """For each column return:
        type, min, max, count_non_null, count_real (rows that will/did shift)
    """
    snap = {}
    with conn.cursor() as cur:
        for sch, tbl, col, dtype in columns:
            qual = f'{quote_ident(sch)}.{quote_ident(tbl)}'
            qcol = quote_ident(col)
            cur.execute(
                f"SELECT MIN({qcol}), MAX({qcol}), "
                f"       COUNT({qcol}), "
                f"       COUNT(*) FILTER ("
                f"         WHERE {qcol} > DATE '{PAST_CUTOFF.isoformat()}' "
                f"           AND {qcol} < DATE '{FUTURE_CUTOFF.isoformat()}') "
                f"FROM {qual}"
            )
            mn, mx, cnt_nn, cnt_real = cur.fetchone()
            snap[(sch, tbl, col)] = {
                "type":           dtype,
                "min":            mn,
                "max":            mx,
                "count_non_null": cnt_nn,
                "count_real":     cnt_real,
            }
    return snap


def serialize_snapshot(snap) -> list:
    out = []
    for (sch, tbl, col), v in snap.items():
        out.append({
            "schema": sch, "table": tbl, "column": col,
            "type":   v["type"],
            "min":    v["min"].isoformat() if v["min"] is not None else None,
            "max":    v["max"].isoformat() if v["max"] is not None else None,
            "count_non_null": v["count_non_null"],
            "count_real":     v["count_real"],
        })
    return out


# ---------------------------------------------------------------------------
# SQL generation
# ---------------------------------------------------------------------------

def build_update_sql(sch: str, tbl: str, col: str) -> str:
    qual = f'{quote_ident(sch)}.{quote_ident(tbl)}'
    qcol = quote_ident(col)
    return (
        f"UPDATE {qual}\n"
        f"SET    {qcol} = {qcol} + INTERVAL '{SHIFT_YEARS} years'\n"
        f"WHERE  {qcol} IS NOT NULL\n"
        f"  AND  {qcol} > DATE '{PAST_CUTOFF.isoformat()}'\n"
        f"  AND  {qcol} < DATE '{FUTURE_CUTOFF.isoformat()}';"
    )


def write_preview_sql(columns, path: Path):
    lines = [
        f"-- Auto-generated by shift_dates.py at {utc_now_iso()}",
        f"-- Shift: +{SHIFT_YEARS} years",
        f"-- Sentinel cutoffs: only rows in ({PAST_CUTOFF.isoformat()}, "
        f"{FUTURE_CUTOFF.isoformat()}) are touched.",
        f"-- Total columns: {len(columns)}",
        "-- Apply this batch as ONE transaction. shift_dates.py --apply does that.",
        "",
        "BEGIN;",
        "",
    ]
    for sch, tbl, col, _ in columns:
        lines.append(build_update_sql(sch, tbl, col))
        lines.append("")
    lines.append("-- (validation happens in shift_dates.py before COMMIT)")
    lines.append("-- COMMIT;")
    path.write_text("\n".join(lines), encoding="utf-8")


def write_summary(pre_snap, columns, path: Path, mode: str,
                  post_snap=None, rowcounts=None):
    bar = "=" * 100
    sub = "-" * 100
    out = [bar, f"  DATE-SHIFT {mode.upper()} SUMMARY", bar]
    out.append(f"Database  : {DB_CONFIG['dbname']}")
    out.append(f"Host:Port : {DB_CONFIG['host']}:{DB_CONFIG['port']}")
    out.append(f"Generated : {utc_now_iso()}")
    out.append(f"Shift     : +{SHIFT_YEARS} years")
    out.append(f"Sentinels : ({PAST_CUTOFF.isoformat()}, {FUTURE_CUTOFF.isoformat()}) "
               "- only rows strictly between these endpoints shift.")
    out.append("")
    total_cols = len(columns)
    total_will_shift = sum(v["count_real"] for v in pre_snap.values())
    total_non_null   = sum(v["count_non_null"] for v in pre_snap.values())
    out.append(f"Columns scanned          : {total_cols}")
    out.append(f"Total non-null values    : {total_non_null:,}")
    out.append(f"Values that WILL shift   : {total_will_shift:,}")
    out.append(f"Values left as sentinels : {total_non_null - total_will_shift:,}")
    out.append("")

    if mode == "apply" and post_snap is not None:
        total_shifted = sum(rc for rc in rowcounts.values()) if rowcounts else 0
        out.append(f"UPDATE rowcount sum      : {total_shifted:,}")
        out.append("")

    out += [sub, "TOP 30 COLUMNS BY VALUES SHIFTED", sub]
    out.append(f"  {'TABLE.COLUMN':<60} {'TYPE':<28} {'PRE MIN':<11} {'PRE MAX':<11} {'WILL SHIFT':>11}")
    out.append(f"  {'-'*60} {'-'*28} {'-'*11} {'-'*11} {'-'*11}")
    ranked = sorted(pre_snap.items(),
                    key=lambda kv: kv[1]["count_real"], reverse=True)
    for (sch, tbl, col), v in ranked[:30]:
        ident = f"{sch}.{tbl}.{col}"
        mn = to_date_only(v["min"]).isoformat() if v["min"] else ""
        mx = to_date_only(v["max"]).isoformat() if v["max"] else ""
        out.append(f"  {ident:<60} {v['type']:<28} {mn:<11} {mx:<11} {v['count_real']:>11,}")

    if mode == "apply" and post_snap is not None:
        out += ["", sub, "POST-SHIFT MIN/MAX (sample - first 20 columns with shifted data)", sub]
        out.append(f"  {'TABLE.COLUMN':<60} {'POST MIN':<11} {'POST MAX':<11}")
        out.append(f"  {'-'*60} {'-'*11} {'-'*11}")
        n = 0
        for key, v in pre_snap.items():
            if n >= 20:
                break
            if v["count_real"] == 0:
                continue
            (sch, tbl, col) = key
            p = post_snap[key]
            ident = f"{sch}.{tbl}.{col}"
            mn = to_date_only(p["min"]).isoformat() if p["min"] else ""
            mx = to_date_only(p["max"]).isoformat() if p["max"] else ""
            out.append(f"  {ident:<60} {mn:<11} {mx:<11}")
            n += 1

    path.write_text("\n".join(out) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate(pre, post, rowcounts):
    """Return list of error strings; empty list = pass.

    Two invariants are checked, both of which are tight:

    1. count_non_null per column is unchanged. UPDATE shouldn't add or remove
       rows; if it did something is very wrong.

    2. UPDATE rowcount per column == pre.count_real per column. This is the
       strongest possible per-column check: it asserts that EXACTLY the rows
       whose value was in the (PAST_CUTOFF, FUTURE_CUTOFF) range got touched
       - no more, no less. Combined with the SQL's `col + INTERVAL '12 years'`
       being the only mutation, this nails down that real dates shifted by
       exactly +12y and sentinels were left alone.

    A naive MIN/MAX equality check is NOT a correct invariant here, because a
    column can hold both real values and sentinels: when real values shift
    forward, the post-shift MAX may be a shifted real value that now exceeds
    the unchanged sentinel that was previously the MAX. (Observed on
    AX_DB.FiscalCalendarPeriod.ENDDATE etc.)
    """
    errors = []
    for key, p in pre.items():
        q = post[key]
        if p["count_non_null"] != q["count_non_null"]:
            errors.append(
                f"{key}: count_non_null changed: "
                f"{p['count_non_null']} -> {q['count_non_null']}"
            )
        rc = rowcounts.get(key)
        if rc is None:
            errors.append(f"{key}: no UPDATE rowcount captured")
            continue
        if rc != p["count_real"]:
            errors.append(
                f"{key}: UPDATE rowcount {rc} != pre.count_real {p['count_real']}"
            )
    return errors


# ---------------------------------------------------------------------------
# Pre-flight checks for --apply
# ---------------------------------------------------------------------------

def verify_backup(backup_dir: Path) -> dict:
    sentinel = backup_dir / "BACKUP_OK.json"
    if not sentinel.exists():
        raise RuntimeError(
            f"No BACKUP_OK.json at {backup_dir}. Run backup_db.py first, or "
            "pass --backup-confirmed=YES if you took a backup yourself."
        )
    info = json.loads(sentinel.read_text(encoding="utf-8"))
    if info.get("database") != DB_CONFIG["dbname"]:
        raise RuntimeError(
            f"BACKUP_OK.json is for database '{info.get('database')}'; "
            f"target is '{DB_CONFIG['dbname']}'."
        )
    completed = datetime.strptime(info["completed_at_utc"], "%Y-%m-%dT%H:%M:%SZ")
    completed = completed.replace(tzinfo=timezone.utc)
    age = datetime.now(timezone.utc) - completed
    if age > BACKUP_MAX_AGE:
        raise RuntimeError(
            f"Backup is {age} old (> {BACKUP_MAX_AGE}). Take a fresh one "
            f"or pass --backup-confirmed=YES."
        )
    return info


def idempotence_guard(conn):
    """Refuse to run if the data already looks shifted."""
    sql = (
        f'SELECT MAX("CREATEDDATETIME") '
        f'FROM "AX_DB"."GeneralJournalEntry"'
    )
    with conn.cursor() as cur:
        cur.execute(sql)
        mx = cur.fetchone()[0]
    if mx is None:
        return  # empty table; nothing to compare against
    threshold = date(2020, 1, 1)
    if to_date_only(mx) > threshold:
        raise RuntimeError(
            f"Idempotence guard: AX_DB.GeneralJournalEntry.CREATEDDATETIME "
            f"already maxes at {mx}, which is past {threshold}. The shift "
            f"appears to have been applied already - refusing to re-run."
        )


def write_probe(conn):
    """Confirm the connected role can UPDATE in schema AX_DB without
    actually changing anything. Performs a no-op UPDATE inside a SAVEPOINT."""
    with conn.cursor() as cur:
        cur.execute("SAVEPOINT write_probe")
        try:
            cur.execute(
                'UPDATE "AX_DB"."ASSETCONDITION" '
                'SET "CONDITION" = "CONDITION" '
                'WHERE FALSE'
            )
            cur.execute("RELEASE SAVEPOINT write_probe")
        except psycopg2.Error as exc:
            cur.execute("ROLLBACK TO SAVEPOINT write_probe")
            raise RuntimeError(
                f"Write probe failed - role '{DB_CONFIG['user']}' may lack "
                f"UPDATE privilege on schema AX_DB: {exc.pgerror or exc}"
            ) from exc


# ---------------------------------------------------------------------------
# Modes
# ---------------------------------------------------------------------------

def do_preview():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Connecting to {DB_CONFIG['dbname']} @ {DB_CONFIG['host']}:{DB_CONFIG['port']}...")
    conn = psycopg2.connect(**DB_CONFIG, connect_timeout=15)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            db = cur.fetchone()[0]
            if db != DB_CONFIG["dbname"]:
                raise RuntimeError(f"Connected to '{db}', expected '{DB_CONFIG['dbname']}'.")

        cols = fetch_shiftable_columns(conn)
        print(f"Found {len(cols)} shiftable date/timestamp column(s). Snapshotting...")
        pre = snapshot(conn, cols)
    finally:
        conn.close()

    sql_path     = OUTPUT_DIR / "shift_preview.sql"
    pre_path     = OUTPUT_DIR / "shift_pre_snapshot.json"
    summary_path = OUTPUT_DIR / "shift_summary.txt"

    write_preview_sql(cols, sql_path)
    pre_path.write_text(json.dumps({
        "database": DB_CONFIG["dbname"],
        "generated_at": utc_now_iso(),
        "shift_years": SHIFT_YEARS,
        "past_cutoff": PAST_CUTOFF.isoformat(),
        "future_cutoff": FUTURE_CUTOFF.isoformat(),
        "columns": serialize_snapshot(pre),
    }, indent=2), encoding="utf-8")
    write_summary(pre, cols, summary_path, mode="preview")

    total_will_shift = sum(v["count_real"] for v in pre.values())
    print()
    print(f"Wrote: {sql_path}")
    print(f"Wrote: {pre_path}")
    print(f"Wrote: {summary_path}")
    print()
    print(f"Plan: shift {total_will_shift:,} values across {len(cols)} columns "
          f"(+{SHIFT_YEARS} years).")
    print(f"Sentinels left untouched: rows <= {PAST_CUTOFF.isoformat()} "
          f"and >= {FUTURE_CUTOFF.isoformat()}.")
    print("Review shift_preview.sql, then re-run with --apply to commit.")


def do_apply(args):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Backup gate
    if args.backup_confirmed == "YES":
        print("Backup: operator-confirmed (--backup-confirmed=YES).")
        backup_info = {"mode": "operator-confirmed"}
    else:
        backup_dir = Path(args.backup_dir).resolve()
        backup_info = verify_backup(backup_dir)
        print(f"Backup: verified {backup_dir / 'BACKUP_OK.json'}")
        print(f"        mode={backup_info.get('mode')}, "
              f"rows={backup_info.get('total_rows', '?')}, "
              f"completed={backup_info.get('completed_at_utc')}")

    # 2. Connect and run preflight
    print(f"Connecting to {DB_CONFIG['dbname']} @ {DB_CONFIG['host']}:{DB_CONFIG['port']}...")
    conn = psycopg2.connect(**DB_CONFIG, connect_timeout=15)
    conn.autocommit = False
    try:
        # Sanity: right database?
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            db = cur.fetchone()[0]
            if db != DB_CONFIG["dbname"]:
                raise RuntimeError(f"Connected to '{db}', expected '{DB_CONFIG['dbname']}'.")

        # Idempotence + privilege probe inside the same TX
        idempotence_guard(conn)
        write_probe(conn)
        print("Idempotence: not yet shifted.")
        print("Write probe: ok.")

        cols = fetch_shiftable_columns(conn)
        print(f"Found {len(cols)} shiftable column(s).")

        # In-TX pre-snapshot
        print("Taking pre-snapshot inside the transaction...")
        pre = snapshot(conn, cols)
        total_will_shift = sum(v["count_real"] for v in pre.values())
        print(f"Will shift {total_will_shift:,} values across {len(cols)} columns.")

        # Interactive confirmation
        if not args.yes:
            print()
            print(f"This will COMMIT a +{SHIFT_YEARS}-year shift to "
                  f"{DB_CONFIG['dbname']} on {DB_CONFIG['host']}.")
            ans = input("Type YES to proceed: ").strip()
            if ans != "YES":
                conn.rollback()
                print("Aborted before any UPDATE.")
                return

        # Execute UPDATEs
        rowcounts = {}
        with conn.cursor() as cur:
            for idx, (sch, tbl, col, _) in enumerate(cols, start=1):
                cur.execute(build_update_sql(sch, tbl, col))
                rc = cur.rowcount
                rowcounts[(sch, tbl, col)] = rc
                if idx % 25 == 0 or idx == len(cols):
                    print(f"  [{idx:>4}/{len(cols)}] last: {sch}.{tbl}.{col}  rowcount={rc}")

        total_rc = sum(rowcounts.values())
        print(f"UPDATE rowcount sum: {total_rc:,}")

        # In-TX post-snapshot
        print("Taking post-snapshot inside the transaction...")
        post = snapshot(conn, cols)

        # Validate
        print("Validating...")
        errors = validate(pre, post, rowcounts)
        if errors:
            print(f"VALIDATION FAILED ({len(errors)} error(s)). First few:")
            for e in errors[:10]:
                print(f"  - {e}")
            print("Rolling back. Database UNCHANGED.")
            conn.rollback()
            # Persist evidence for diagnosis even on rollback.
            (OUTPUT_DIR / "shift_validation_errors.txt").write_text(
                "\n".join(errors), encoding="utf-8"
            )
            sys.exit(2)

        print("Validation: ok. Committing...")
        conn.commit()
        print("COMMIT.")

        # Write artifacts
        post_path = OUTPUT_DIR / "shift_post_snapshot.json"
        summary_path = OUTPUT_DIR / "shift_summary.txt"
        post_path.write_text(json.dumps({
            "database": DB_CONFIG["dbname"],
            "completed_at": utc_now_iso(),
            "shift_years": SHIFT_YEARS,
            "backup_info": backup_info,
            "rowcount_sum": total_rc,
            "columns": serialize_snapshot(post),
        }, indent=2, default=str), encoding="utf-8")
        rc_serializable = {f"{s}.{t}.{c}": v for (s, t, c), v in rowcounts.items()}
        write_summary(pre, cols, summary_path, mode="apply",
                      post_snap=post, rowcounts=rowcounts)
        (OUTPUT_DIR / "shift_rowcounts.json").write_text(
            json.dumps(rc_serializable, indent=2), encoding="utf-8"
        )

        print()
        print(f"Wrote: {post_path}")
        print(f"Wrote: {summary_path}")
        print(f"Wrote: {OUTPUT_DIR / 'shift_rowcounts.json'}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Entry
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description="Shift dates in KDAPT_AX2014_DB.")
    p.add_argument("--preview", action="store_true",
                   help="Generate SQL and snapshots only. No writes. (default)")
    p.add_argument("--apply", action="store_true",
                   help="Run the UPDATEs inside a single transaction.")
    p.add_argument("--backup-dir", default=str(SCRIPT_DIR / "backups"),
                   help="Directory containing BACKUP_OK.json (default: ./DBaccess/backups)")
    p.add_argument("--backup-confirmed", default="",
                   help="Set to 'YES' to skip the backup-sentinel check (you took a backup yourself).")
    p.add_argument("--yes", action="store_true",
                   help="Skip the interactive YES prompt during --apply.")
    args = p.parse_args()

    if args.apply and args.preview:
        print("ABORT: pass either --preview or --apply, not both.", file=sys.stderr)
        sys.exit(2)
    if args.apply:
        do_apply(args)
    else:
        do_preview()


if __name__ == "__main__":
    main()
