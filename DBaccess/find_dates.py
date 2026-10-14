"""
Date-range scanner for the KDAPT AX Postgres database.

Walks every column whose declared type is temporal (date / timestamp / time)
and runs MIN / MAX / non-null COUNT on it. Produces:

  output/date_ranges.txt   - per-column min/max sorted by newest activity
  output/date_ranges.json  - same data as JSON for downstream tooling

Connection settings come from the same env vars / defaults as inspect_db.py.

Usage:
    python find_dates.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone, date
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

TEMPORAL_TYPES = (
    "date",
    "timestamp without time zone",
    "timestamp with time zone",
    "time without time zone",
    "time with time zone",
)

# AX stores "no date" as 1900-01-01 and "never expires" as 2154-12-31 (and uses
# fiscal-projection dates like 2080-2104 for calendars). We treat anything
# outside [PAST_CUTOFF, FUTURE_CUTOFF] as a sentinel for the overall summary.
PAST_CUTOFF   = date(1900, 1, 2)
FUTURE_CUTOFF = date(2031, 1, 1)   # ~5 yrs ahead of "today"; configuration dates beyond this are sentinels


# ---------------------------------------------------------------------------
# Catalog helpers
# ---------------------------------------------------------------------------

def fetch_temporal_columns(conn):
    sql = """
        SELECT table_schema, table_name, column_name, data_type
        FROM   information_schema.columns
        WHERE  table_schema NOT IN ('pg_catalog', 'information_schema')
          AND  data_type IN %s
        ORDER  BY table_schema, table_name, ordinal_position
    """
    with conn.cursor() as cur:
        cur.execute(sql, (TEMPORAL_TYPES,))
        return cur.fetchall()


def scan_column(conn, schema, table, column):
    """Return (min_val, max_val, non_null_count, error)."""
    qual_table = f'"{schema}"."{table}"'
    qual_col   = f'"{column}"'
    sql = (
        f"SELECT MIN({qual_col}) AS mn, "
        f"       MAX({qual_col}) AS mx, "
        f"       COUNT({qual_col}) AS cnt "
        f"FROM   {qual_table}"
    )
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql)
            row = cur.fetchone()
            return row["mn"], row["mx"], row["cnt"], None
    except psycopg2.Error as exc:
        conn.rollback()
        msg = (exc.pgerror or str(exc)).strip().splitlines()[0]
        return None, None, None, msg


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def to_date(value):
    """Normalise datetime/date/None to a date for comparison."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def is_real_date(d):
    return d is not None and PAST_CUTOFF <= d <= FUTURE_CUTOFF


def build_report(conn):
    cols = fetch_temporal_columns(conn)
    print(f"Found {len(cols)} temporal column(s) across all tables. Scanning...")

    results = []
    for idx, (schema, table, column, dtype) in enumerate(cols, start=1):
        mn, mx, cnt, err = scan_column(conn, schema, table, column)
        results.append({
            "schema":   schema,
            "table":    table,
            "column":   column,
            "type":     dtype,
            "min":      mn,
            "max":      mx,
            "count":    cnt,
            "error":    err,
        })
        if err:
            print(f"  [{idx:>4}/{len(cols)}] {schema}.{table}.{column}: ERROR {err}")
        else:
            print(f"  [{idx:>4}/{len(cols)}] {schema}.{table}.{column} "
                  f"-> {mn} .. {mx}  (n={cnt})")
    return results


def overall_span(results):
    """Return (oldest_real, newest_real) across the dataset, ignoring sentinels."""
    oldest = None
    newest = None
    for r in results:
        mn = to_date(r["min"])
        mx = to_date(r["max"])
        if is_real_date(mn) and (oldest is None or mn < oldest):
            oldest = mn
        if is_real_date(mx) and (newest is None or mx > newest):
            newest = mx
    return oldest, newest


def activity_span(results):
    """Newest CREATEDDATETIME / MODIFIEDDATETIME across all tables — the best
    proxy for 'when did this database last see real activity'."""
    activity_cols = ("CREATEDDATETIME", "MODIFIEDDATETIME")
    newest = None
    newest_where = None
    for r in results:
        if r["error"] or not r["count"]:
            continue
        if r["column"].upper() not in activity_cols:
            continue
        mx = to_date(r["max"])
        if is_real_date(mx) and (newest is None or mx > newest):
            newest = mx
            newest_where = f"{r['schema']}.{r['table']}.{r['column']}"
    return newest, newest_where


# ---------------------------------------------------------------------------
# Output writers
# ---------------------------------------------------------------------------

def fmt(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def write_text_report(results, path, oldest, newest, activity_max, activity_where):
    out  = []
    bar  = "=" * 100
    sub  = "-" * 100
    today = datetime.now(timezone.utc).date()

    out += [bar, "  DATABASE DATE-RANGE REPORT", bar]
    out.append(f"Database  : {DB_CONFIG['dbname']}")
    out.append(f"Host:Port : {DB_CONFIG['host']}:{DB_CONFIG['port']}")
    out.append(f"Generated : {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}")
    out.append("")
    out.append(f"Temporal columns scanned : {len(results)}")
    out.append(f"  with errors            : {sum(1 for r in results if r['error'])}")
    out.append(f"  with at least one row  : {sum(1 for r in results if r['count'])}")
    out.append("")

    if activity_max:
        age_days = (today - activity_max).days
        out += [
            "LAST REAL ACTIVITY  (newest CREATEDDATETIME / MODIFIEDDATETIME across all tables)",
            f"  Most recent record       : {activity_max.isoformat()}",
            f"  Source column            : {activity_where}",
            f"  Data is                  : {age_days:,} days old  (~{age_days / 365.25:,.1f} years stale, as of {today.isoformat()})",
            "",
        ]

    if oldest and newest:
        span_days = (newest - oldest).days
        years = span_days / 365.25
        out += [
            f"OVERALL DATA SPAN  (sentinels < {PAST_CUTOFF} or > {FUTURE_CUTOFF} excluded)",
            f"  Oldest real date in DB   : {oldest.isoformat()}",
            f"  Newest real date in DB   : {newest.isoformat()}",
            f"  Total span               : {span_days:,} days  (~{years:,.1f} years)",
            "",
        ]
    else:
        out += ["OVERALL DATA SPAN: (no real dates found)", ""]

    # --- Section: most recent activity -------------------------------------
    real = [r for r in results if r["error"] is None
            and to_date(r["max"]) is not None
            and is_real_date(to_date(r["min"]))]
    real.sort(key=lambda r: to_date(r["max"]), reverse=True)

    out += [sub, "PER-COLUMN RANGES  (sorted by most recent MAX first, sentinel-only columns excluded)", sub]
    out.append(f"  {'TABLE.COLUMN':<60} {'MIN':<20} {'MAX':<20} {'NON-NULL ROWS':>14}")
    out.append(f"  {'-'*60} {'-'*20} {'-'*20} {'-'*14}")
    for r in real:
        ident = f"{r['schema']}.{r['table']}.{r['column']}"
        cnt = f"{r['count']:,}" if r["count"] is not None else ""
        out.append(f"  {ident:<60} {fmt(r['min']):<20} {fmt(r['max']):<20} {cnt:>14}")

    # --- Section: sentinel-only columns ------------------------------------
    sentinel_only = [r for r in results if r["error"] is None
                     and r["count"]
                     and not is_real_date(to_date(r["min"]))
                     and not is_real_date(to_date(r["max"]))]
    if sentinel_only:
        out += ["", sub, "COLUMNS WITH ONLY SENTINEL DATES  (<= 1900-01-01 — i.e. AX 'no date')", sub]
        for r in sentinel_only:
            ident = f"{r['schema']}.{r['table']}.{r['column']}"
            out.append(f"  {ident:<60} {fmt(r['min'])} .. {fmt(r['max'])}")

    # --- Section: empty / null-only ----------------------------------------
    empty = [r for r in results if r["error"] is None and not r["count"]]
    if empty:
        out += ["", sub, "COLUMNS WITH NO DATA  (all NULL or empty table)", sub]
        for r in empty:
            out.append(f"  {r['schema']}.{r['table']}.{r['column']}")

    # --- Section: errors ---------------------------------------------------
    errors = [r for r in results if r["error"]]
    if errors:
        out += ["", sub, "COLUMNS THAT FAILED TO SCAN", sub]
        for r in errors:
            out.append(f"  {r['schema']}.{r['table']}.{r['column']}: {r['error']}")

    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def write_json_report(results, path, oldest, newest, activity_max, activity_where):
    payload = {
        "database":   DB_CONFIG["dbname"],
        "host":       DB_CONFIG["host"],
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "overall": {
            "oldest_real_date":     oldest.isoformat() if oldest else None,
            "newest_real_date":     newest.isoformat() if newest else None,
            "span_days":            (newest - oldest).days if (oldest and newest) else None,
            "last_activity_date":   activity_max.isoformat() if activity_max else None,
            "last_activity_source": activity_where,
        },
        "columns": [
            {
                "schema":   r["schema"],
                "table":    r["table"],
                "column":   r["column"],
                "type":     r["type"],
                "min":      fmt(r["min"]) or None,
                "max":      fmt(r["max"]) or None,
                "count":    r["count"],
                "error":    r["error"],
            }
            for r in results
        ],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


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
        results = build_report(conn)
    finally:
        conn.close()

    oldest, newest = overall_span(results)
    activity_max, activity_where = activity_span(results)

    txt_path  = OUTPUT_DIR / "date_ranges.txt"
    json_path = OUTPUT_DIR / "date_ranges.json"
    write_text_report(results, txt_path, oldest, newest, activity_max, activity_where)
    write_json_report(results, json_path, oldest, newest, activity_max, activity_where)

    today = datetime.now(timezone.utc).date()
    print()
    if activity_max:
        age_days = (today - activity_max).days
        print(f"Last real activity : {activity_max.isoformat()}  "
              f"({activity_where})")
        print(f"Data age           : {age_days:,} days "
              f"(~{age_days / 365.25:.1f} years stale, as of {today.isoformat()})")
    if oldest and newest:
        print(f"Oldest real date   : {oldest.isoformat()}")
        print(f"Newest real date   : {newest.isoformat()}")
        print(f"Span               : {(newest - oldest).days:,} days "
              f"(~{(newest - oldest).days / 365.25:.1f} years)")
    print(f"Wrote: {txt_path}")
    print(f"Wrote: {json_path}")


if __name__ == "__main__":
    main()
