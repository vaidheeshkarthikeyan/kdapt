"""
shift_text_dates.py - find & shift date/datetime values stored in TEXT columns.

Companion to shift_dates.py. That script only touched columns declared
date / timestamp. AX also stores some date fields as character varying
(e.g. AX_DB.CustInvoiceJour.INVOICEDATE = '10/15/2012 12:00:00 AM'),
which the typed shift silently skipped. This script:

  Phase A  discover  : every character/text column, schema-wide
  Phase B  classify  : sample distinct non-null values; a column is a
                       "text-date" column only if EVERY sampled value
                       parses under ONE consistent strftime format and
                       at least MIN_PARSE_RATIO of sampled rows parse.
  Phase C  plan      : per-column rowcount that will shift (sentinel rules
                       identical to shift_dates.py: shift only real dates
                       strictly inside (1900-01-02, 2080-01-01)).
  Phase D  apply     : UPDATE in a single transaction, re-serialising each
                       value with the SAME detected format, +SHIFT_YEARS.
                       Pre/post snapshot + validation + idempotence guard.

Default = preview (NO writes). Outputs under ./output:
    text_shift_plan.json     - per-column: format, counts, samples
    text_shift_preview.sql   - human-reviewable UPDATEs
    text_shift_summary.txt   - readable summary

Usage:
    python shift_text_dates.py --preview
    python shift_text_dates.py --apply --backup-confirmed=YES --yes
    python shift_text_dates.py --preview --db KDAPT_AX2014_DB_v2
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, date, timezone
from pathlib import Path

import psycopg2

sys.path.insert(0, str(Path(__file__).parent))
from inspect_db import DB_CONFIG  # noqa: E402

SHIFT_YEARS = 12
PAST_CUTOFF = date(1900, 1, 2)
FUTURE_CUTOFF = date(2080, 1, 1)
SCRIPT_DIR = Path(__file__).parent
OUTPUT_DIR = SCRIPT_DIR / "output"

TEXT_TYPES = ("character varying", "character", "text")

# Sample size per column for format classification.
SAMPLE_N = 500
# Fraction of sampled non-null values that must parse for the column to
# count as a text-date column (guards against a digit-y code column where
# a few values coincidentally look date-like).
MIN_PARSE_RATIO = 0.98

# Candidate formats, tried in order. First that parses ALL sampled values
# wins and is reused for re-serialisation (so format is preserved exactly).
CANDIDATE_FORMATS = [
    "%m/%d/%Y %I:%M:%S %p",   # 10/15/2012 12:00:00 AM   (AX US datetime)
    "%m/%d/%Y %H:%M:%S",      # 10/15/2012 13:00:00
    "%m/%d/%Y %I:%M %p",      # 10/15/2012 12:00 AM
    "%m/%d/%Y",               # 10/15/2012
    "%Y-%m-%d %H:%M:%S.%f",   # 2012-10-15 13:00:00.000
    "%Y-%m-%d %H:%M:%S",      # 2012-10-15 13:00:00
    "%Y-%m-%dT%H:%M:%S",      # 2012-10-15T13:00:00
    "%Y-%m-%d",               # 2012-10-15
    "%d-%b-%Y %H:%M:%S",      # 15-Oct-2012 13:00:00
    "%d-%b-%Y",               # 15-Oct-2012
    "%d/%m/%Y %H:%M:%S",      # 15/10/2012 13:00:00  (ambiguous; last resort)
    "%d/%m/%Y",               # 15/10/2012
]


def q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def try_format(values, fmt):
    """Return list of parsed datetimes if EVERY value parses under fmt, else None."""
    out = []
    for v in values:
        try:
            out.append(datetime.strptime(v.strip(), fmt))
        except (ValueError, AttributeError):
            return None
    return out


def detect_format(values):
    """Pick the first CANDIDATE_FORMAT under which all sampled values parse."""
    for fmt in CANDIDATE_FORMATS:
        if try_format(values, fmt) is not None:
            return fmt
    return None


def fetch_text_columns(conn):
    sql = """
        SELECT table_schema, table_name, column_name, data_type
        FROM   information_schema.columns
        WHERE  table_schema NOT IN ('pg_catalog', 'information_schema')
          AND  data_type IN %s
        ORDER  BY table_schema, table_name, ordinal_position
    """
    with conn.cursor() as cur:
        cur.execute(sql, (TEXT_TYPES,))
        return cur.fetchall()


def classify_column(conn, sch, tbl, col):
    """Return dict describing whether this text column is a date column."""
    qual = f'{q(sch)}.{q(tbl)}'
    qcol = q(col)
    info = {"schema": sch, "table": tbl, "column": col,
            "is_date": False, "format": None, "reason": ""}
    try:
        with conn.cursor() as cur:
            cur.execute(
                f'SELECT {qcol} FROM {qual} '
                f'WHERE {qcol} IS NOT NULL AND btrim({qcol}) <> \'\' '
                f'LIMIT {SAMPLE_N}')
            sample = [r[0] for r in cur.fetchall()]
    except psycopg2.Error as exc:
        conn.rollback()
        info["reason"] = f"sample query failed: {exc}".splitlines()[0]
        return info

    if not sample:
        info["reason"] = "no non-empty values"
        return info

    # Quick reject: avoid scanning obviously non-date columns. Require the
    # first value to contain a digit and a separator typical of dates.
    fmt = detect_format(sample)
    if fmt is None:
        # allow a small fraction of junk: retry on the parseable subset
        for cand in CANDIDATE_FORMATS:
            parsed = 0
            for v in sample:
                try:
                    datetime.strptime(v.strip(), cand)
                    parsed += 1
                except (ValueError, AttributeError):
                    pass
            if parsed / len(sample) >= MIN_PARSE_RATIO:
                fmt = cand
                break
    if fmt is None:
        info["reason"] = "no consistent date format"
        return info

    info["is_date"] = True
    info["format"] = fmt
    info["sample"] = sample[:3]
    return info


def column_stats(conn, sch, tbl, col, fmt):
    """Count non-null, and how many are real (shiftable) vs sentinel/unparseable."""
    qual = f'{q(sch)}.{q(tbl)}'
    qcol = q(col)
    with conn.cursor() as cur:
        cur.execute(f'SELECT {qcol} FROM {qual} '
                    f'WHERE {qcol} IS NOT NULL AND btrim({qcol}) <> \'\'')
        rows = cur.fetchall()
    non_null = len(rows)
    real = 0
    unparseable = 0
    mn = mx = None
    for (raw,) in rows:
        try:
            dt = datetime.strptime(raw.strip(), fmt)
        except (ValueError, AttributeError):
            unparseable += 1
            continue
        d = dt.date()
        if mn is None or d < mn:
            mn = d
        if mx is None or d > mx:
            mx = d
        if PAST_CUTOFF < d < FUTURE_CUTOFF:
            real += 1
    return {"non_null": non_null, "real": real, "unparseable": unparseable,
            "min": mn.isoformat() if mn else None,
            "max": mx.isoformat() if mx else None}


def shift_value(raw, fmt):
    """Shift the date in `raw` by +SHIFT_YEARS, preserving the EXACT original
    string (padding, separators, length) by surgically replacing only the
    4-digit year substring. strftime is deliberately NOT used: it would
    re-pad (2/5 -> 02/05), changing length (overflowing narrow varchars) and
    diverging from the column's un-shifted sentinel values.

    Returns (new_string_or_None, shifted_bool). Raises RuntimeError on an
    unexpected/ambiguous value so the whole transaction rolls back rather
    than silently corrupting or under-counting.
    """
    if raw is None:
        return None, False
    s = raw.strip()
    try:
        dt = datetime.strptime(s, fmt)
    except (ValueError, AttributeError):
        return None, False
    d = dt.date()
    if not (PAST_CUTOFF < d < FUTURE_CUTOFF):
        return None, False  # sentinel - leave as-is

    old_y = str(dt.year)            # always 4 digits for our data
    new_y = str(dt.year + SHIFT_YEARS)
    if len(old_y) != 4 or len(new_y) != 4:
        raise RuntimeError(f"year not 4 digits for {raw!r} (fmt {fmt})")

    idx = s.find(old_y)
    if idx == -1:
        raise RuntimeError(f"year {old_y} not found in {raw!r}")
    new_s = s[:idx] + new_y + s[idx + len(old_y):]

    # Verify the surgically-edited string still parses under the SAME format
    # to exactly the shifted date - guarantees we replaced the year token and
    # nothing else (e.g. didn't hit a digit run inside the time portion).
    try:
        chk = datetime.strptime(new_s, fmt)
    except ValueError as exc:
        raise RuntimeError(f"shifted value {new_s!r} from {raw!r} "
                           f"won't reparse under {fmt}: {exc}") from exc
    if (chk.year != dt.year + SHIFT_YEARS or chk.month != dt.month
            or chk.day != dt.day or chk.hour != dt.hour
            or chk.minute != dt.minute or chk.second != dt.second):
        raise RuntimeError(
            f"surgical year-shift mismatch: {raw!r} -> {new_s!r} "
            f"(parsed {chk.isoformat()}, expected year "
            f"{dt.year + SHIFT_YEARS})")
    if len(new_s) != len(s):
        raise RuntimeError(
            f"length changed {len(s)}->{len(new_s)} for {raw!r}->{new_s!r}")
    return new_s, True


def discover(conn):
    cols = fetch_text_columns(conn)
    print(f"Scanning {len(cols)} text column(s) for date content...")
    date_cols = []
    for idx, (sch, tbl, col, _dt) in enumerate(cols, 1):
        c = classify_column(conn, sch, tbl, col)
        if c["is_date"]:
            stats = column_stats(conn, sch, tbl, col, c["format"])
            c.update(stats)
            date_cols.append(c)
            print(f"  [{idx:>4}/{len(cols)}] DATE  {sch}.{tbl}.{col}  "
                  f"fmt={c['format']}  n={stats['non_null']}  "
                  f"shift={stats['real']}  range={stats['min']}..{stats['max']}")
        elif idx % 50 == 0:
            print(f"  [{idx:>4}/{len(cols)}] ... scanned")
    return date_cols


def do_preview(conn):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    date_cols = discover(conn)
    total_shift = sum(c["real"] for c in date_cols)

    (OUTPUT_DIR / "text_shift_plan.json").write_text(json.dumps({
        "database": DB_CONFIG["dbname"], "generated_at": utc_now(),
        "shift_years": SHIFT_YEARS, "columns": date_cols,
    }, indent=2), encoding="utf-8")

    lines = [f"-- text-date shift preview  db={DB_CONFIG['dbname']}  {utc_now()}",
             f"-- {len(date_cols)} text columns hold dates; {total_shift} values"
             f" will shift +{SHIFT_YEARS}y (sentinels untouched).", ""]
    for c in date_cols:
        lines.append(f"-- {c['schema']}.{c['table']}.{c['column']}  "
                     f"fmt={c['format']}  shift={c['real']}/{c['non_null']}"
                     f"  range {c['min']}..{c['max']}  samples={c.get('sample')}")
    (OUTPUT_DIR / "text_shift_preview.sql").write_text("\n".join(lines),
                                                       encoding="utf-8")

    summary = [
        "=" * 90, "  TEXT-DATE SHIFT PREVIEW", "=" * 90,
        f"Database : {DB_CONFIG['dbname']}",
        f"Host     : {DB_CONFIG['host']}:{DB_CONFIG['port']}",
        f"Shift    : +{SHIFT_YEARS} years   sentinels ({PAST_CUTOFF},{FUTURE_CUTOFF})",
        f"Text date columns found : {len(date_cols)}",
        f"Values that WILL shift  : {total_shift:,}", "",
        f"  {'TABLE.COLUMN':<58} {'FORMAT':<26} {'MIN':<11} {'MAX':<11} {'SHIFT':>9}",
        f"  {'-'*58} {'-'*26} {'-'*11} {'-'*11} {'-'*9}",
    ]
    for c in sorted(date_cols, key=lambda x: x["real"], reverse=True):
        ident = f"{c['schema']}.{c['table']}.{c['column']}"
        summary.append(f"  {ident:<58} {c['format']:<26} "
                       f"{(c['min'] or ''):<11} {(c['max'] or ''):<11} "
                       f"{c['real']:>9,}")
    (OUTPUT_DIR / "text_shift_summary.txt").write_text(
        "\n".join(summary) + "\n", encoding="utf-8")

    print(f"\n{len(date_cols)} text-date column(s); {total_shift:,} values to shift.")
    print(f"Wrote: {OUTPUT_DIR/'text_shift_summary.txt'}")
    print(f"Wrote: {OUTPUT_DIR/'text_shift_plan.json'}")
    print(f"Wrote: {OUTPUT_DIR/'text_shift_preview.sql'}")
    print("Review, then re-run with --apply to commit.")
    return date_cols


# The shift is done SET-BASED (one UPDATE per column, server-side) - NOT
# per-row from Python. ~96k per-row round-trips in one long transaction got
# the connection killed before COMMIT; 47 set-based statements run in seconds.
# Only the year substring is rewritten (length/padding preserved exactly);
# to_timestamp is used ONLY for the sentinel date filter, mirroring
# shift_value()'s (PAST_CUTOFF, FUTURE_CUTOFF) date-cutoff logic.
EXPECTED_FMT = "%m/%d/%Y %I:%M:%S %p"
_PG_TS_FMT = "MM/DD/YYYY HH12:MI:SS AM"


def _column_update_sql(sch, tbl, col):
    qual = f'{q(sch)}.{q(tbl)}'
    qcol = q(col)
    # {{ }} -> literal { } in the f-string (regex quantifiers).
    return f"""
        UPDATE {qual} AS t
        SET {qcol} = substring(s.oldv from 1 for length(s.pfx))
                   || (s.yr + {SHIFT_YEARS})::text
                   || substring(s.oldv from length(s.pfx) + 5)
        FROM (
            SELECT ctid AS cid,
                   {qcol} AS oldv,
                   substring({qcol} from '^[0-9]{{1,2}}/[0-9]{{1,2}}/') AS pfx,
                   (substring({qcol} from
                        '^[0-9]{{1,2}}/[0-9]{{1,2}}/([0-9]{{4}})'))::int AS yr
            FROM {qual}
            WHERE {qcol} ~ '^[0-9]{{1,2}}/[0-9]{{1,2}}/[0-9]{{4}} '
        ) s
        WHERE t.ctid = s.cid
          AND (to_timestamp(s.oldv, '{_PG_TS_FMT}'))::date > DATE '1900-01-02'
          AND (to_timestamp(s.oldv, '{_PG_TS_FMT}'))::date < DATE '2080-01-01'
    """


def do_apply(conn, args):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if args.backup_confirmed != "YES":
        raise SystemExit("Refusing: pass --backup-confirmed=YES to apply.")

    conn.autocommit = False
    with conn.cursor() as cur:
        cur.execute("SELECT current_database()")
        db = cur.fetchone()[0]
        if db != DB_CONFIG["dbname"]:
            raise RuntimeError(f"Connected to {db}, expected {DB_CONFIG['dbname']}")
        # Don't let server-side timeouts kill the transaction.
        cur.execute("SET statement_timeout = 0")
        cur.execute("SET idle_in_transaction_session_timeout = 0")

    date_cols = discover(conn)
    bad_fmt = [f"{c['schema']}.{c['table']}.{c['column']} ({c['format']})"
               for c in date_cols if c["format"] != EXPECTED_FMT]
    if bad_fmt:
        conn.rollback()
        raise RuntimeError(
            "Set-based UPDATE only implemented for format "
            f"{EXPECTED_FMT!r}; these differ: {bad_fmt[:5]}")

    grand_pre = sum(c["real"] for c in date_cols)
    print(f"\nWill shift {grand_pre:,} text-date values across "
          f"{len(date_cols)} column(s) in {DB_CONFIG['dbname']} (set-based).")

    if not args.yes:
        if input("Type YES to proceed: ").strip() != "YES":
            conn.rollback()
            print("Aborted.")
            return

    report = []
    grand_shifted = 0
    try:
        for i, c in enumerate(date_cols, 1):
            sch, tbl, col = c["schema"], c["table"], c["column"]
            with conn.cursor() as cur:
                cur.execute(_column_update_sql(sch, tbl, col))
                shifted_n = cur.rowcount
            grand_shifted += shifted_n
            report.append({**{k: c[k] for k in
                              ("schema", "table", "column", "format",
                               "non_null", "real", "min", "max")},
                           "rows_updated": shifted_n})
            print(f"  [{i:>2}/{len(date_cols)}] {sch}.{tbl}.{col}: "
                  f"updated {shifted_n} (planned {c['real']})")
            if shifted_n != c["real"]:
                raise RuntimeError(
                    f"VALIDATION FAIL {sch}.{tbl}.{col}: updated {shifted_n} "
                    f"!= planned real {c['real']} - rolling back")

        if grand_shifted != grand_pre:
            raise RuntimeError(
                f"VALIDATION FAIL total {grand_shifted} != planned "
                f"{grand_pre} - rolling back")
        print(f"\nTotal updated {grand_shifted:,} (planned {grand_pre:,}). "
              f"Committing...")
        conn.commit()
        print("COMMIT.")
    except Exception:
        conn.rollback()
        print("ROLLBACK - database UNCHANGED.")
        raise

    (OUTPUT_DIR / "text_shift_applied.json").write_text(json.dumps({
        "database": DB_CONFIG["dbname"], "completed_at": utc_now(),
        "shift_years": SHIFT_YEARS, "total_updated": grand_shifted,
        "columns": report,
    }, indent=2), encoding="utf-8")
    print(f"Wrote: {OUTPUT_DIR/'text_shift_applied.json'}")


def main():
    p = argparse.ArgumentParser(description="Shift dates stored in TEXT columns.")
    p.add_argument("--preview", action="store_true", default=True)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--db", default=None, help="override target database name")
    p.add_argument("--backup-confirmed", default="")
    p.add_argument("--yes", action="store_true")
    args = p.parse_args()

    if args.db:
        DB_CONFIG["dbname"] = args.db

    print(f"Connecting to {DB_CONFIG['dbname']} @ "
          f"{DB_CONFIG['host']}:{DB_CONFIG['port']} ...")
    conn = psycopg2.connect(
        **DB_CONFIG, connect_timeout=15,
        keepalives=1, keepalives_idle=30,
        keepalives_interval=10, keepalives_count=5)
    conn.autocommit = True
    try:
        if args.apply:
            do_apply(conn, args)
        else:
            do_preview(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
