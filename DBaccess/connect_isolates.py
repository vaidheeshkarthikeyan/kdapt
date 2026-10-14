"""
connect_isolates.py - for each isolated AX_DB table (no verified joins in the
relationship catalog yet), suggest how to wire it in.

Approach per isolate T:
  1. Identify T's candidate primary key column(s) - the non-system column(s)
     with highest distinct-fraction.
  2. Across every OTHER table, find columns that *might* reference T's PK:
     - exact name match
     - column whose name ends with the PK's name (role-named)
     - column whose name contains the table's name (typed reference)
     dtype-compatible only.
  3. For each candidate, run an overlap query: what fraction of the candidate's
     distinct non-empty values exist in T's PK?
  4. Emit suggestions ranked by overlap.

Reads:
  output/table_groupings.json   (isolates list)

Writes:
  output/isolate_suggestions.txt   (readable summary, grouped by isolate)
  output/isolate_suggestions.json  (machine-readable)

Usage:
    python connect_isolates.py
    python connect_isolates.py --timeout-ms 30000
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import psycopg2

sys.path.insert(0, str(Path(__file__).parent))
from inspect_db import DB_CONFIG  # noqa: E402

OUTPUT_DIR  = Path(__file__).parent / "output"
SYSTEM_COLS = {
    "RECID", "PARTITION", "DATAAREAID", "RECVERSION",
    "CREATEDDATETIME", "MODIFIEDDATETIME",
    "CREATEDBY", "MODIFIEDBY",
    "CREATEDTRANSACTIONID", "MODIFIEDTRANSACTIONID",
}
NOISE_NAMES = {"NAME", "DESCRIPTION", "COMMENT", "MEMO", "NOTE", "TEXT",
               "VOID", "BLOCKED", "INSTALLEDPATH"}
TEXT_TYPES  = ("character varying", "character", "text")


def q(name): return '"' + name.replace('"', '""') + '"'


def fetch_all_columns(conn):
    sql = """
        SELECT table_schema, table_name, column_name, data_type
        FROM   information_schema.columns
        WHERE  table_schema NOT IN ('pg_catalog','information_schema')
        ORDER  BY table_schema, table_name, ordinal_position
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def column_stats(conn, sch, tbl, col, dtype):
    is_text = dtype in TEXT_TYPES
    nonempty = f"NULLIF({q(col)}, '')" if is_text else q(col)
    sql = (
        f"SELECT COUNT(*), COUNT({nonempty}), COUNT(DISTINCT {nonempty}) "
        f"FROM {q(sch)}.{q(tbl)}"
    )
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchone()
    except psycopg2.Error as exc:
        conn.rollback()
        return None


def candidate_pk(conn, sch, tbl, cols):
    """Heuristic: pick the non-system, key-like column with highest distinct
    fraction. Returns dict or None."""
    best = None
    for col, dtype in cols:
        cu = col.upper()
        if cu in SYSTEM_COLS or cu in NOISE_NAMES:
            continue
        if dtype not in TEXT_TYPES + ("bigint", "integer", "smallint"):
            continue
        s = column_stats(conn, sch, tbl, col, dtype)
        if s is None or s[0] == 0:
            continue
        total, non_empty, distinct = s
        if non_empty == 0:
            continue
        ratio = distinct / max(1, non_empty)
        if (best is None
                or ratio > best["ratio"]
                or (ratio == best["ratio"] and non_empty > best["non_empty"])):
            best = {"col": col, "dtype": dtype,
                    "total": total, "non_empty": non_empty,
                    "distinct": distinct, "ratio": ratio}
    return best


def overlap(conn, ref_sch, ref_tbl, ref_col, ref_dtype,
             own_sch, own_tbl, own_col, own_dtype, timeout_ms):
    if ref_dtype != own_dtype:
        return None
    is_text = ref_dtype in TEXT_TYPES
    ne = lambda c: f"NULLIF({q(c)}, '')" if is_text else q(c)
    sql = (
        f"WITH r AS (SELECT DISTINCT {ne(ref_col)} AS v "
        f"           FROM {q(ref_sch)}.{q(ref_tbl)} "
        f"           WHERE {ne(ref_col)} IS NOT NULL), "
        f"     o AS (SELECT DISTINCT {ne(own_col)} AS v "
        f"           FROM {q(own_sch)}.{q(own_tbl)} "
        f"           WHERE {ne(own_col)} IS NOT NULL) "
        f"SELECT (SELECT COUNT(*) FROM r), "
        f"       (SELECT COUNT(*) FROM o), "
        f"       (SELECT COUNT(*) FROM r WHERE EXISTS "
        f"          (SELECT 1 FROM o WHERE o.v = r.v))"
    )
    with conn.cursor() as cur:
        cur.execute(f"SET LOCAL statement_timeout = {timeout_ms}")
        try:
            cur.execute(sql)
            n_r, n_o, hit = cur.fetchone()
            return {"n_referrer": n_r, "n_owner": n_o, "overlap": hit}
        except psycopg2.Error as exc:
            conn.rollback()
            return {"error": str(exc)[:120]}


def find_candidate_referrers(pk_info, all_cols, isolate):
    """Return list of (sch, tbl, col, dtype) candidate referrers to the
    isolate's PK column.

    Rules:
      - exact name match (different table)
      - column ends with PK name      (role-named: e.g. CUSTACCOUNT for ACCOUNTNUM... but here we go the other way)
      - column name contains the isolate's TABLE name (typed ref: e.g. HCMWORKER... → *WORKER columns)
    """
    pk_col_uc   = pk_info["col"].upper()
    pk_dtype    = pk_info["dtype"]
    tbl_uc      = isolate.split(".", 1)[1].upper()
    candidates  = []

    for sch, tbl, col, dtype in all_cols:
        if f"{sch}.{tbl}" == isolate:
            continue
        if dtype != pk_dtype:
            continue
        cu = col.upper()
        if cu in SYSTEM_COLS:
            continue
        match_reason = None
        if cu == pk_col_uc:
            match_reason = "exact-name-match"
        elif cu.endswith(pk_col_uc) and len(cu) > len(pk_col_uc):
            match_reason = f"ends-with('{pk_col_uc}')"
        elif tbl_uc in cu and tbl_uc != cu:
            match_reason = f"contains-table-name('{tbl_uc}')"
        if match_reason:
            candidates.append({
                "sch": sch, "tbl": tbl, "col": col, "dtype": dtype,
                "reason": match_reason,
            })
    return candidates


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--timeout-ms", type=int, default=20000)
    args = p.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    tg = json.loads((OUTPUT_DIR / "table_groupings.json").read_text(encoding="utf-8"))
    isolates = tg["isolates"]
    print(f"Isolates from table_groupings.json: {len(isolates)}")

    conn = psycopg2.connect(**DB_CONFIG, connect_timeout=15)
    conn.autocommit = False
    try:
        all_cols = fetch_all_columns(conn)
        by_table = defaultdict(list)
        for sch, tbl, col, dtype in all_cols:
            by_table[(sch, tbl)].append((col, dtype))

        out_records = []
        for i, iso in enumerate(isolates, start=1):
            sch, tbl = iso.split(".", 1)
            cols = by_table.get((sch, tbl), [])
            pk = candidate_pk(conn, sch, tbl, cols)
            rec = {"isolate": iso,
                   "n_cols": len(cols),
                   "pk_guess": pk,
                   "candidates": []}
            if pk:
                cands = find_candidate_referrers(pk, all_cols, iso)
                print(f"  [{i:>2}/{len(isolates)}] {iso}  "
                      f"PK={pk['col']} (distinct={pk['distinct']}/"
                      f"{pk['non_empty']})  candidates={len(cands)}")
                for c in cands:
                    ov = overlap(conn,
                                 c["sch"], c["tbl"], c["col"], c["dtype"],
                                 sch, tbl, pk["col"], pk["dtype"],
                                 args.timeout_ms)
                    if ov is None or "error" in (ov or {}):
                        continue
                    rec["candidates"].append({
                        "candidate":  f"{c['sch']}.{c['tbl']}.{c['col']}",
                        "reason":     c["reason"],
                        "n_referrer": ov["n_referrer"],
                        "n_owner":    ov["n_owner"],
                        "overlap":    ov["overlap"],
                        "confidence": (
                            "high"   if ov["overlap"] == ov["n_referrer"] and ov["n_referrer"] > 0
                            else "medium" if ov["overlap"] >= 0.95 * ov["n_referrer"]
                            else "low"    if ov["overlap"] >= 0.5  * ov["n_referrer"]
                            else "none"
                        ),
                    })
                conn.rollback()
                # Rank candidates by confidence then overlap count.
                rank = {"high":0,"medium":1,"low":2,"none":3}
                rec["candidates"].sort(
                    key=lambda r: (rank[r["confidence"]], -r["overlap"])
                )
            else:
                print(f"  [{i:>2}/{len(isolates)}] {iso}  "
                      f"(no key-like column found)")
            out_records.append(rec)
    finally:
        conn.close()

    # --- Write outputs ---
    json_path = OUTPUT_DIR / "isolate_suggestions.json"
    json_path.write_text(json.dumps(out_records, indent=2, default=str),
                         encoding="utf-8")

    txt = []
    bar = "=" * 100
    sub = "-" * 100
    txt += [bar, f"  ISOLATE-CONNECTION SUGGESTIONS  ({len(isolates)} isolates)", bar, ""]
    for rec in out_records:
        pk = rec.get("pk_guess")
        if not pk:
            txt.append(f"\n[{rec['isolate']}]   ({rec['n_cols']} cols)")
            txt.append("    No key-like column identified - skip.")
            continue
        txt.append(f"\n[{rec['isolate']}]   ({rec['n_cols']} cols)")
        txt.append(f"    Likely PK   : {pk['col']}  "
                   f"distinct={pk['distinct']}/{pk['non_empty']} rows  "
                   f"dtype={pk['dtype']}")
        cands = rec["candidates"]
        if not cands:
            txt.append("    No candidate referrers found in other tables.")
            continue
        high_med = [c for c in cands if c["confidence"] in ("high", "medium")]
        if high_med:
            txt.append(f"    SUGGESTED JOINS (high/medium-confidence):")
            for c in high_med[:12]:
                txt.append(f"      [{c['confidence']:6}] "
                           f"{c['candidate']:<58} "
                           f"overlap={c['overlap']}/{c['n_referrer']}  "
                           f"reason={c['reason']}")
        low = [c for c in cands if c["confidence"] == "low"]
        if low:
            txt.append(f"    Partial-overlap candidates (low confidence):")
            for c in low[:5]:
                txt.append(f"      [{c['confidence']:6}] "
                           f"{c['candidate']:<58} "
                           f"overlap={c['overlap']}/{c['n_referrer']}  "
                           f"reason={c['reason']}")
    txt_path = OUTPUT_DIR / "isolate_suggestions.txt"
    txt_path.write_text("\n".join(txt) + "\n", encoding="utf-8")

    print(f"\nWrote: {json_path}")
    print(f"Wrote: {txt_path}")


if __name__ == "__main__":
    main()
