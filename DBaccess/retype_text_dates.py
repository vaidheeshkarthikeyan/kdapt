"""
retype_text_dates.py - convert the 47 text-date columns from character varying
to real `timestamp without time zone` in KDAPT_AX2014_DB_v2.

Companion to shift_text_dates.py. The +12y value-shift fixed WHAT the dates
are; this fixes that they are still stored as TEXT - which makes the LLM guess
parse formats (e.g. 'YYYYMMDD') and emit failing SQL. After retyping, the AI
treats them as ordinary timestamps; no special handling anywhere.

Column list comes from output/text_shift_plan.json (the 47 discovered cols).
Conversion expression (per column):

    USING (CASE
             WHEN btrim(col) ~ '^[0-9]{1,2}/[0-9]{1,2}/[0-9]{4} '
               THEN to_timestamp(btrim(col),'MM/DD/YYYY HH12:MI:SS AM')
             ELSE NULL
           END)

  - valid 'M/D/YYYY h:mm:ss AM' strings  -> timestamp
  - AX '1/1/1900 12:00:00 AM' sentinels  -> 1900-01-01 (preserved, matches the
                                            typed sibling date columns)
  - NULL / '' / non-date text            -> NULL

IDEMPOTENT: a column already `timestamp` is skipped, so re-running is safe.

Default = preview (READ-ONLY): validates every value parses, checks NO view /
constraint depends on the columns (those would block ALTER TYPE), writes
output/retype_preview.sql + output/retype_plan.json. Nothing is modified.

    python retype_text_dates.py --preview --db KDAPT_AX2014_DB_v2
    python retype_text_dates.py --apply --confirm=YES --db KDAPT_AX2014_DB_v2

--apply runs ALL ALTERs in ONE transaction with keepalives + disabled
timeouts; validates each target column is now timestamp; COMMIT or ROLLBACK.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import psycopg2

sys.path.insert(0, str(Path(__file__).parent))
from inspect_db import DB_CONFIG  # noqa: E402

SCRIPT_DIR = Path(__file__).parent
OUTPUT_DIR = SCRIPT_DIR / "output"
PLAN_PATH = OUTPUT_DIR / "text_shift_plan.json"

PY_FMT = "%m/%d/%Y %I:%M:%S %p"
PG_FMT = "MM/DD/YYYY HH12:MI:SS AM"
DATE_RX = r"^[0-9]{1,2}/[0-9]{1,2}/[0-9]{4} "
TARGET_TYPE = "timestamp without time zone"


def q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def connect():
    return psycopg2.connect(**DB_CONFIG, connect_timeout=45, keepalives=1,
                            keepalives_idle=30, keepalives_interval=10,
                            keepalives_count=5)


def load_columns():
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    out = []
    for c in plan["columns"]:
        if c["format"] != PY_FMT:
            raise RuntimeError(
                f"{c['schema']}.{c['table']}.{c['column']} format "
                f"{c['format']!r} != {PY_FMT!r}; USING clause assumes the "
                f"latter - aborting.")
        out.append((c["schema"], c["table"], c["column"]))
    return out


def current_type(cur, sch, tbl, col):
    cur.execute("""SELECT data_type FROM information_schema.columns
                   WHERE table_schema=%s AND table_name=%s AND column_name=%s""",
                (sch, tbl, col))
    r = cur.fetchone()
    return r[0] if r else None


def validate_parseable(cur, sch, tbl, col):
    """Return (n_nonempty, n_regex_match, n_strptime_fail_on_match)."""
    cur.execute(f'SELECT {q(col)} FROM {q(sch)}.{q(tbl)} '
                f'WHERE {q(col)} IS NOT NULL AND btrim({q(col)}) <> \'\'')
    rows = [r[0] for r in cur.fetchall()]
    import re
    rx = re.compile(DATE_RX)
    n_match = n_fail = 0
    for v in rows:
        s = v.strip()
        if rx.match(s):
            n_match += 1
            try:
                datetime.strptime(s, PY_FMT)
            except ValueError:
                n_fail += 1
    return len(rows), n_match, n_fail


def dependency_check(cur, cols):
    """Views / constraints that reference any target column (would block
    ALTER TYPE or are worth surfacing)."""
    tabs = sorted({(s, t) for s, t, _ in cols})
    colset = {(s, t, c) for s, t, c in cols}
    problems = {"views": [], "constraints": []}

    cur.execute("""
        SELECT DISTINCT view_schema, view_name, table_name, column_name
        FROM information_schema.view_column_usage
        WHERE table_schema='AX_DB'""")
    for vs, vn, tn, cn in cur.fetchall():
        if ("AX_DB", tn, cn) in colset:
            problems["views"].append(f"{vs}.{vn} uses AX_DB.{tn}.{cn}")

    for sch, tbl in tabs:
        cur.execute("""
          SELECT con.conname, con.contype,
            (SELECT array_agg(a.attname) FROM unnest(con.conkey)
                WITH ORDINALITY k(attnum,ord)
             JOIN pg_attribute a ON a.attrelid=con.conrelid
                AND a.attnum=k.attnum)
          FROM pg_constraint con
          JOIN pg_class cl ON cl.oid=con.conrelid
          JOIN pg_namespace n ON n.oid=cl.relnamespace
          WHERE n.nspname=%s AND cl.relname=%s""", (sch, tbl))
        for cname, ctype, ccols in cur.fetchall():
            hit = [c for c in (ccols or [])
                   if (sch, tbl, c) in colset]
            if hit:
                problems["constraints"].append(
                    f"{sch}.{tbl} {cname}({ctype}) involves {hit}")
    return problems


def dependent_views(cur, cols):
    """Distinct (schema, view) that reference any target column."""
    colset = {(s, t, c) for s, t, c in cols}
    cur.execute("""
        SELECT DISTINCT view_schema, view_name, table_name, column_name
        FROM information_schema.view_column_usage
        WHERE table_schema='AX_DB'""")
    vs = set()
    for vsch, vn, tn, cn in cur.fetchall():
        if ("AX_DB", tn, cn) in colset:
            vs.add((vsch, vn))
    return sorted(vs)


def views_depending_on(cur, vsch, vn):
    """Other views that read FROM this view (cascade guard)."""
    cur.execute("""SELECT DISTINCT view_schema, view_name
        FROM information_schema.view_column_usage
        WHERE table_schema=%s AND table_name=%s""", (vsch, vn))
    return [(a, b) for a, b in cur.fetchall() if (a, b) != (vsch, vn)]


def get_viewdef(cur, vsch, vn):
    cur.execute("SELECT pg_get_viewdef(%s::regclass, true)",
                (f'{q(vsch)}.{q(vn)}',))
    body = cur.fetchone()[0].rstrip().rstrip(";")
    return f'CREATE VIEW {q(vsch)}.{q(vn)} AS\n{body};'


def alter_sql(sch, tbl, col):
    qc = q(col)
    return (
        f'ALTER TABLE {q(sch)}.{q(tbl)} '
        f'ALTER COLUMN {qc} TYPE {TARGET_TYPE} '
        f"USING (CASE WHEN btrim({qc}) ~ '{DATE_RX}' "
        f"THEN to_timestamp(btrim({qc}),'{PG_FMT}') ELSE NULL END)"
    )


def do_preview(conn):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    cols = load_columns()
    cur = conn.cursor()
    cur.execute("SELECT current_database()")
    print("DB:", cur.fetchone()[0])

    report = []
    blockers = 0
    already = 0
    for sch, tbl, col in cols:
        dt = current_type(cur, sch, tbl, col)
        if dt is None:
            print(f"  MISSING {sch}.{tbl}.{col} - skipped")
            continue
        if dt == TARGET_TYPE:
            already += 1
            report.append({"col": f"{sch}.{tbl}.{col}", "status": "already-timestamp"})
            continue
        if dt != "character varying":
            blockers += 1
            print(f"  UNEXPECTED type {dt} on {sch}.{tbl}.{col}")
            report.append({"col": f"{sch}.{tbl}.{col}", "status": f"unexpected:{dt}"})
            continue
        n_ne, n_m, n_fail = validate_parseable(cur, sch, tbl, col)
        to_null = n_ne - n_m  # non-empty but not date-shaped -> become NULL
        st = "ok"
        if n_fail:
            st = f"PARSE-FAIL:{n_fail}"
            blockers += 1
        report.append({"col": f"{sch}.{tbl}.{col}", "status": st,
                        "nonempty": n_ne, "date_shaped": n_m,
                        "will_null_nonempty": to_null})
        flag = "" if not n_fail else "  <<< PARSE-FAIL"
        extra = f"  (->NULL nonempty: {to_null})" if to_null else ""
        print(f"  {sch}.{tbl}.{col}: {n_m}/{n_ne} date-shaped{extra}{flag}")

    deps = dependency_check(cur, [c for c in cols])
    print("\nDependency check:")
    print(f"  views referencing target cols : {len(deps['views'])}")
    for v in deps["views"]:
        print(f"    - {v}")
    print(f"  constraints on target cols    : {len(deps['constraints'])}")
    for c in deps["constraints"]:
        print(f"    - {c}")

    ddl = ["-- retype_text_dates.py preview  " +
           datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
           "BEGIN;"]
    for sch, tbl, col in cols:
        dt = current_type(cur, sch, tbl, col)
        if dt == "character varying":
            ddl.append(alter_sql(sch, tbl, col) + ";")
    ddl.append("COMMIT;")
    (OUTPUT_DIR / "retype_preview.sql").write_text("\n".join(ddl),
                                                   encoding="utf-8")
    (OUTPUT_DIR / "retype_plan.json").write_text(json.dumps({
        "generated": datetime.utcnow().isoformat() + "Z",
        "database": DB_CONFIG["dbname"], "columns": report,
        "dependencies": deps,
    }, indent=2), encoding="utf-8")

    print(f"\nalready timestamp : {already}")
    print(f"blockers          : {blockers} "
          f"(parse-fails / unexpected types)")
    dvs = dependent_views(cur, cols)
    print(f"dependent views   : {len(dvs)} "
          f"(script drops+recreates these in-tx): "
          f"{[f'{a}.{b}' for a, b in dvs]}")
    cascade = []
    for vsch, vn in dvs:
        on = views_depending_on(cur, vsch, vn)
        if on:
            cascade.append((f"{vsch}.{vn}", on))
    if cascade:
        print(f"  CASCADE BLOCKERS (a view depends on a dropped view): {cascade}")
    # view dependencies are NOT a blocker - apply handles them - but a
    # cascade (view-on-view) is, since we'd silently drop the parent too.
    ok = blockers == 0 and not cascade
    print(f"Wrote {OUTPUT_DIR/'retype_preview.sql'}")
    print("RESULT:", "SAFE to --apply (views handled in-tx)" if ok
          else "NOT safe - resolve blockers first")
    return ok


def do_apply(conn, args):
    if args.confirm != "YES":
        raise SystemExit("Refusing: --apply requires --confirm=YES")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    cols = load_columns()
    conn.autocommit = False
    cur = conn.cursor()
    cur.execute("SELECT current_database()")
    if cur.fetchone()[0] != DB_CONFIG["dbname"]:
        raise RuntimeError("wrong DB")
    cur.execute("SET statement_timeout=0")
    cur.execute("SET idle_in_transaction_session_timeout=0")

    # Pre-flight inside the tx.
    todo = []
    for sch, tbl, col in cols:
        dt = current_type(cur, sch, tbl, col)
        if dt == TARGET_TYPE:
            print(f"  skip (already timestamp): {sch}.{tbl}.{col}")
            continue
        if dt != "character varying":
            conn.rollback()
            raise RuntimeError(f"{sch}.{tbl}.{col} unexpected type {dt}")
        _, _, n_fail = validate_parseable(cur, sch, tbl, col)
        if n_fail:
            conn.rollback()
            raise RuntimeError(f"{sch}.{tbl}.{col} {n_fail} unparseable - abort")
        todo.append((sch, tbl, col))

    # Views referencing target cols must be dropped before ALTER TYPE and
    # recreated after (their defs use TRANSDATE only via ::date, which is
    # valid for timestamp too). Abort if a view-on-view cascade exists.
    dvs = dependent_views(cur, cols)
    for vsch, vn in dvs:
        on = views_depending_on(cur, vsch, vn)
        if on:
            conn.rollback()
            raise RuntimeError(
                f"cascade: {on} depend(s) on {vsch}.{vn} - aborting "
                f"(handle nested views manually)")
    view_defs = [(vsch, vn, get_viewdef(cur, vsch, vn)) for vsch, vn in dvs]
    if view_defs:
        (OUTPUT_DIR / "retype_view_defs.sql").write_text(
            "\n\n".join(d for _, _, d in view_defs), encoding="utf-8")
        print(f"Captured {len(view_defs)} view def(s) -> "
              f"{OUTPUT_DIR/'retype_view_defs.sql'}")

    print(f"\nRetyping {len(todo)} column(s) -> {TARGET_TYPE} "
          f"(+{len(view_defs)} view drop/recreate) ...")
    try:
        for vsch, vn, _ in view_defs:
            cur.execute(f'DROP VIEW {q(vsch)}.{q(vn)}')
            print(f"  dropped view {vsch}.{vn}")
        for i, (sch, tbl, col) in enumerate(todo, 1):
            cur.execute(alter_sql(sch, tbl, col))
            print(f"  [{i:>2}/{len(todo)}] {sch}.{tbl}.{col}")
        for vsch, vn, ddl in view_defs:
            cur.execute(ddl)
            print(f"  recreated view {vsch}.{vn}")
        # validate: target cols timestamp, views back
        bad = [f"{s}.{t}.{c}" for s, t, c in cols
               if current_type(cur, s, t, c) != TARGET_TYPE]
        if bad:
            raise RuntimeError(f"post-check: still not timestamp: {bad[:5]}")
        for vsch, vn, _ in view_defs:
            cur.execute("SELECT 1 FROM information_schema.views "
                        "WHERE table_schema=%s AND table_name=%s", (vsch, vn))
            if not cur.fetchone():
                raise RuntimeError(f"post-check: view {vsch}.{vn} missing")
        conn.commit()
        print("COMMIT.")
    except Exception:
        conn.rollback()
        print("ROLLBACK - database UNCHANGED.")
        raise
    (OUTPUT_DIR / "retype_applied.json").write_text(json.dumps({
        "completed": datetime.utcnow().isoformat() + "Z",
        "database": DB_CONFIG["dbname"],
        "retyped": [f"{s}.{t}.{c}" for s, t, c in todo],
    }, indent=2), encoding="utf-8")
    print(f"Wrote {OUTPUT_DIR/'retype_applied.json'}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--preview", action="store_true", default=True)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--db", default=None)
    p.add_argument("--confirm", default="")
    args = p.parse_args()
    if args.db:
        DB_CONFIG["dbname"] = args.db
    print(f"Connecting {DB_CONFIG['dbname']} @ {DB_CONFIG['host']}:"
          f"{DB_CONFIG['port']} ...")
    conn = connect()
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
