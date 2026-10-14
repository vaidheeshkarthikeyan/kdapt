"""
Discover candidate join relationships across the AX_DB schema.

Strategy (v1 - naming-convention + data validation):

  1. Group columns by name across all user tables. Keep names that appear in
     >= 2 tables, after excluding AX system columns (RECID, PARTITION,
     DATAAREAID, RECVERSION, CREATED*, MODIFIED*) and free-text columns
     (NAME, DESCRIPTION, etc.). Each surviving name is a candidate join key.

  2. For each shared column, compute per-table: row_count, non_empty count,
     distinct count. Designate the OWNER as the table where the column is
     unique (distinct == non_empty). Other tables with the column become
     REFERRERS pointing at that owner.

  3. For each (referrer, owner, column), sample data to compute overlap:
     fraction of referrer's distinct non-empty values that exist in owner.
     Score confidence:
        HIGH    overlap == n_referrer  (perfect referential integrity)
        MEDIUM  overlap >= 0.95 * n_referrer
        LOW     overlap >= 0.50 * n_referrer
        NONE    overlap <  0.50 * n_referrer  (probably a name collision)

  4. Emit YAML + JSON. The YAML is the human-edit handoff for MDL writing;
     the JSON keeps every per-candidate stat for downstream tooling.

Each candidate runs with a per-statement timeout so a slow join can't hang
the whole discovery. Use --timeout-ms / --max-validations to tune.

Usage:
    python discover_relationships.py
    python discover_relationships.py --timeout-ms 60000 --max-validations 2000
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import psycopg2
from psycopg2.extras import RealDictCursor

sys.path.insert(0, str(Path(__file__).parent))
from inspect_db import DB_CONFIG  # noqa: E402

OUTPUT_DIR = Path(__file__).parent / "output"

# AX universal "system" columns - never useful as join keys.
SYSTEM_COLUMNS = {
    "RECID", "PARTITION", "DATAAREAID", "RECVERSION",
    "CREATEDDATETIME", "MODIFIEDDATETIME",
    "CREATEDBY", "MODIFIEDBY",
    "CREATEDTRANSACTIONID", "MODIFIEDTRANSACTIONID",
}

# Free-text-ish columns that almost never serve as FKs - too generic to trust.
NOISE_COLUMN_NAMES = {
    "NAME", "DESCRIPTION", "COMMENT", "MEMO", "NOTE", "TEXT",
    "VOID", "BLOCKED",
}

# When deciding owner, treat columns of these types as the natural key candidates.
KEY_LIKE_TYPES = {
    "character varying", "character", "text",
    "bigint", "integer", "smallint",
}

CONF_HIGH   = "high"
CONF_MEDIUM = "medium"
CONF_LOW    = "low"
CONF_NONE   = "none"


# Role-named FK rules. Each rule says: "any column whose name matches
# `col_pattern` (uppercased) probably references `target_col` in one of
# `target_tables_uc`. Validate by data overlap." We deliberately keep this
# list short - role-named FKs in AX are dominated by the *ACCOUNT family.
ROLE_RULES = [
    {
        "name":             "ACCOUNT_ROLE",
        "description":      "*ACCOUNT (CUSTACCOUNT, VENDACCOUNT, INVOICEACCOUNT, ORDERACCOUNT, etc.) -> Cust/VendTable.ACCOUNTNUM",
        "col_predicate":    lambda c: c.upper().endswith("ACCOUNT")
                                       and c.upper() not in ("ACCOUNT", "ACCOUNTNUM"),
        "target_col_uc":    "ACCOUNTNUM",
        "target_tables_uc": ("CUSTTABLE", "VENDTABLE"),
        "expected_dtype":   "character varying",
    },
    {
        "name":             "WORKER_REF",
        "description":      "Bigint columns containing 'WORKER' (WORKERSALESTAKER, WORKERRESPONSIBLE, OPERATORWORKER, etc.) -> HcmWorker.RECID (surrogate-key reference). False positives are weeded out by the overlap test.",
        "col_predicate":    lambda c: "WORKER" in c.upper()
                                       and c.upper() not in ("WORKER", "HCMWORKER"),
        "target_col_uc":    "RECID",
        "target_tables_uc": ("HCMWORKER",),
        "expected_dtype":   "bigint",
    },
]


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------

def fetch_columns_grouped(conn):
    """Return:
        column_name -> [(schema, table, data_type), ...]
    grouped across all user tables, after filtering noise.

    Drops column names that appear with mixed data_types across tables - those
    can't be reliable join keys (and the SQL would error: NULLIF('','') vs an
    integer column for example)."""
    sql = """
        SELECT  table_schema, table_name, column_name, data_type
        FROM    information_schema.columns
        WHERE   table_schema NOT IN ('pg_catalog', 'information_schema')
        ORDER   BY table_schema, table_name, ordinal_position
    """
    grouped = defaultdict(list)
    with conn.cursor() as cur:
        cur.execute(sql)
        for sch, tbl, col, dtype in cur.fetchall():
            if col.upper() in SYSTEM_COLUMNS:
                continue
            if col.upper() in NOISE_COLUMN_NAMES:
                continue
            if dtype not in KEY_LIKE_TYPES:
                continue
            grouped[col].append((sch, tbl, dtype))
    result = {}
    dropped_mixed = 0
    for col, tabs in grouped.items():
        if len(tabs) < 2:
            continue
        if len({t[2] for t in tabs}) > 1:
            dropped_mixed += 1
            continue
        result[col] = tabs
    if dropped_mixed:
        print(f"  (skipped {dropped_mixed} column names that appear with mixed dtypes)")
    return result


def column_stats(conn, schema, table, column, dtype):
    """Return (row_count, non_empty, distinct) for a single column."""
    qual = f'"{schema}"."{table}"'
    qcol = f'"{column}"'

    is_text = dtype in ("character varying", "character", "text")
    if is_text:
        non_empty_expr = f"NULLIF({qcol}, '')"
    else:
        non_empty_expr = qcol

    sql = (
        f"SELECT "
        f"  COUNT(*)                                         AS row_count, "
        f"  COUNT({non_empty_expr})                          AS non_empty, "
        f"  COUNT(DISTINCT {non_empty_expr})                 AS distinct "
        f"FROM {qual}"
    )
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()


def fetch_all_columns(conn):
    """Every (schema, table, column, data_type) - used by the role-pattern
    pass which needs to enumerate columns even if they don't appear in
    multiple tables."""
    sql = """
        SELECT  table_schema, table_name, column_name, data_type
        FROM    information_schema.columns
        WHERE   table_schema NOT IN ('pg_catalog', 'information_schema')
        ORDER   BY table_schema, table_name, ordinal_position
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def find_role_named_candidates(all_columns):
    """Apply ROLE_RULES across the column inventory and return a list of
    candidate validations: each is a dict with referrer/owner/ref_col/own_col/
    dtype/rule. Skips self-references and dtype mismatches."""
    tables_by_uc = defaultdict(list)
    cols_by_table = defaultdict(dict)  # (sch, tbl) -> {col_uc: (col, dtype)}
    for sch, tbl, col, dtype in all_columns:
        tables_by_uc[tbl.upper()].append((sch, tbl))
        cols_by_table[(sch, tbl)][col.upper()] = (col, dtype)
    # tables_by_uc lists may contain duplicates (one per col) - dedupe.
    tables_by_uc = {k: list(set(v)) for k, v in tables_by_uc.items()}

    candidates = []
    for rule in ROLE_RULES:
        for sch, tbl, col, dtype in all_columns:
            if dtype != rule["expected_dtype"]:
                continue
            if not rule["col_predicate"](col):
                continue
            for target_tbl_uc in rule["target_tables_uc"]:
                for tsch, ttbl in tables_by_uc.get(target_tbl_uc, []):
                    if (tsch, ttbl) == (sch, tbl):
                        continue
                    target = cols_by_table[(tsch, ttbl)].get(rule["target_col_uc"])
                    if not target:
                        continue
                    target_col, target_dtype = target
                    if target_dtype != dtype:
                        continue
                    candidates.append({
                        "rule":     rule["name"],
                        "referrer": (sch, tbl),
                        "ref_col":  col,
                        "owner":    (tsch, ttbl),
                        "own_col":  target_col,
                        "dtype":    dtype,
                    })
    return candidates


def designate_owner(per_table_stats):
    """Return (owner, confidence) given a dict of per-table stats.

    Owner heuristic:
      * unique-key candidates = tables where distinct == non_empty AND non_empty > 0
      * 1 candidate -> high
      * multiple candidates -> medium (pick smallest by row_count)
      * 0 candidates -> low (pick highest distinct as best guess)
    """
    unique = [
        t for t, s in per_table_stats.items()
        if s["non_empty"] > 0 and s["distinct"] == s["non_empty"]
    ]
    if len(unique) == 1:
        return unique[0], "high"
    if len(unique) > 1:
        owner = min(unique, key=lambda t: per_table_stats[t]["row_count"])
        return owner, "medium"
    populated = {t: s for t, s in per_table_stats.items() if s["distinct"] > 0}
    if not populated:
        return None, "none"
    owner = max(populated, key=lambda t: populated[t]["distinct"])
    return owner, "low"


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def overlap_stats(conn, referrer, owner, ref_col, own_col, dtype, timeout_ms):
    """Return dict of {n_referrer, n_owner, overlap, confidence} or
    {error: ...} if the validation timed out / errored.

    ref_col and own_col may differ (role-named joins like CUSTACCOUNT
    -> ACCOUNTNUM). When they're the same it degenerates to the v1
    same-name overlap query."""
    rsch, rtbl = referrer
    osch, otbl = owner
    qref = f'"{rsch}"."{rtbl}"'
    qown = f'"{osch}"."{otbl}"'
    qref_col = f'"{ref_col}"'
    qown_col = f'"{own_col}"'

    is_text = dtype in ("character varying", "character", "text")
    nonempty_ref = f"NULLIF({qref_col}, '')" if is_text else qref_col
    nonempty_own = f"NULLIF({qown_col}, '')" if is_text else qown_col

    sql = (
        f"WITH rdv AS (SELECT DISTINCT {nonempty_ref} AS v FROM {qref} WHERE {nonempty_ref} IS NOT NULL), "
        f"     odv AS (SELECT DISTINCT {nonempty_own} AS v FROM {qown} WHERE {nonempty_own} IS NOT NULL) "
        f"SELECT "
        f"  (SELECT COUNT(*) FROM rdv) AS n_referrer, "
        f"  (SELECT COUNT(*) FROM odv) AS n_owner, "
        f"  (SELECT COUNT(*) FROM rdv WHERE EXISTS (SELECT 1 FROM odv WHERE odv.v = rdv.v)) AS overlap"
    )

    with conn.cursor() as cur:
        cur.execute(f"SET LOCAL statement_timeout = {timeout_ms}")
        try:
            cur.execute(sql)
            n_ref, n_own, overlap = cur.fetchone()
        except psycopg2.errors.QueryCanceled:
            conn.rollback()
            return {"error": f"timeout (>{timeout_ms}ms)"}
        except psycopg2.Error as exc:
            conn.rollback()
            return {"error": (exc.pgerror or str(exc)).strip().splitlines()[0]}

    if n_ref == 0:
        confidence = CONF_NONE
    elif overlap == n_ref:
        confidence = CONF_HIGH
    elif overlap >= 0.95 * n_ref:
        confidence = CONF_MEDIUM
    elif overlap >= 0.50 * n_ref:
        confidence = CONF_LOW
    else:
        confidence = CONF_NONE

    return {
        "n_referrer": n_ref,
        "n_owner":    n_own,
        "overlap":    overlap,
        "confidence": confidence,
    }


# ---------------------------------------------------------------------------
# Output writers
# ---------------------------------------------------------------------------

def to_yaml(records):
    """Hand-rolled YAML to avoid a PyYAML dep. Output is small, predictable."""
    lines = ["# Draft AX_DB join relationships discovered by",
             "# DBaccess/discover_relationships.py.",
             "# Confidence: high = 100% overlap, medium >= 95%, low >= 50%, none < 50%.",
             "# Rule:       SAME_NAME (v1 column-name match) or a role-rule name (v2).",
             "# Review these and translate into Wren AI MDL relationships.",
             "",
             "relationships:"]
    for r in records:
        ref_col = r.get("ref_col") or r["column"]
        own_col = r.get("own_col") or r["column"]
        lines.append(f"  - referrer:   {r['referrer_schema']}.{r['referrer_table']}")
        lines.append(f"    owner:      {r['owner_schema']}.{r['owner_table']}")
        if ref_col == own_col:
            lines.append(f"    column:     {ref_col}")
        else:
            lines.append(f"    ref_col:    {ref_col}")
            lines.append(f"    own_col:    {own_col}")
        lines.append(f"    rule:       {r.get('rule', 'SAME_NAME')}")
        lines.append(f"    confidence: {r['confidence']}")
        if r.get("error"):
            lines.append(f"    error:      {r['error']!r}")
        else:
            lines.append(f"    n_referrer: {r['n_referrer']}")
            lines.append(f"    n_owner:    {r['n_owner']}")
            lines.append(f"    overlap:    {r['overlap']}")
        lines.append(f"    join_on:")
        lines.append(f"      - {r['referrer_table']}.{ref_col} = "
                     f"{r['owner_table']}.{own_col}")
        # Suggest including DATAAREAID + PARTITION; both tables almost
        # always have them in AX.
        lines.append(f"      - {r['referrer_table']}.DATAAREAID = "
                     f"{r['owner_table']}.DATAAREAID  # AX company scoping")
        lines.append(f"      - {r['referrer_table']}.PARTITION = "
                     f"{r['owner_table']}.PARTITION   # AX tenant scoping")
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def run_quick_role_only(args):
    """Fast path: only run role rules, skip Phase A/B. Writes a separate
    supplement file so the main relationships_draft.json isn't clobbered."""
    print(f"Connecting to {DB_CONFIG['dbname']} @ {DB_CONFIG['host']}:{DB_CONFIG['port']} ...")
    conn = psycopg2.connect(**DB_CONFIG, connect_timeout=15)
    conn.autocommit = False
    try:
        all_cols = fetch_all_columns(conn)
        candidates = find_role_named_candidates(all_cols)
        print(f"Quick role-only mode: {len(candidates)} role candidates")
        records = []
        for idx, v in enumerate(candidates, start=1):
            stats = overlap_stats(
                conn, v["referrer"], v["owner"],
                v["ref_col"], v["own_col"],
                v["dtype"], args.timeout_ms,
            )
            rsch, rtbl = v["referrer"]
            osch, otbl = v["owner"]
            rec = {
                "rule":             v["rule"],
                "ref_col":          v["ref_col"],
                "own_col":          v["own_col"],
                "dtype":            v["dtype"],
                "referrer_schema":  rsch,
                "referrer_table":   rtbl,
                "owner_schema":     osch,
                "owner_table":      otbl,
                **stats,
            }
            rec["confidence"] = stats.get("confidence", CONF_NONE)
            records.append(rec)
            if idx % 25 == 0 or idx == len(candidates):
                ok = sum(1 for r in records if r["confidence"] == CONF_HIGH)
                print(f"  [{idx:>4}/{len(candidates)}] high so far: {ok}")
            conn.commit()
    finally:
        conn.close()

    rank = {"high": 0, "medium": 1, "low": 2, "none": 3}
    records.sort(key=lambda r: (rank.get(r["confidence"], 4),
                                -(r.get("n_referrer") or 0)))
    out = OUTPUT_DIR / "relationships_supplement.json"
    out.write_text(json.dumps({
        "database":  DB_CONFIG["dbname"],
        "mode":      "quick_role_only",
        "candidates_evaluated": len(records),
        "by_confidence": {
            c: sum(1 for r in records if r["confidence"] == c)
            for c in (CONF_HIGH, CONF_MEDIUM, CONF_LOW, CONF_NONE)
        },
        "relationships": records,
    }, indent=2), encoding="utf-8")
    print(f"\nWrote: {out}")
    print(f"  high: {sum(1 for r in records if r['confidence'] == CONF_HIGH)}")
    print(f"  medium: {sum(1 for r in records if r['confidence'] == CONF_MEDIUM)}")
    print(f"  low: {sum(1 for r in records if r['confidence'] == CONF_LOW)}")
    print(f"  none: {sum(1 for r in records if r['confidence'] == CONF_NONE)}")


def main():
    p = argparse.ArgumentParser(description="Discover AX_DB join relationships.")
    p.add_argument("--timeout-ms", type=int, default=30000,
                   help="Per-validation statement_timeout (default 30000).")
    p.add_argument("--max-validations", type=int, default=2000,
                   help="Cap total validation queries (default 2000).")
    p.add_argument("--min-confidence", choices=["none", "low", "medium", "high"],
                   default="low",
                   help="Drop relationships below this confidence from the YAML.")
    p.add_argument("--quick-role-only", action="store_true",
                   help="Skip same-name discovery (Phase A/B); only run "
                        "role-named candidates (Phase C). Output goes to "
                        "relationships_supplement.json.")
    args = p.parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if args.quick_role_only:
        return run_quick_role_only(args)

    print(f"Connecting to {DB_CONFIG['dbname']} @ {DB_CONFIG['host']}:{DB_CONFIG['port']}...")
    conn = psycopg2.connect(**DB_CONFIG, connect_timeout=15)
    conn.autocommit = False
    try:
        # Step 1 - shared columns.
        grouped = fetch_columns_grouped(conn)
        print(f"Shared key-like columns (>=2 tables, non-system, non-noise): {len(grouped)}")

        # Step 2 - per-(table, column) stats. Skip if expensive.
        print("Phase A: per-column stats per table ...")
        per_col_stats = {}     # column -> {(sch, tbl) -> stats}
        col_dtype = {}         # column -> dtype
        n_stat_queries = 0
        for col, tabs in sorted(grouped.items()):
            stats_per_table = {}
            dtype = tabs[0][2]
            col_dtype[col] = dtype
            for sch, tbl, _ in tabs:
                row_count, non_empty, distinct = column_stats(
                    conn, sch, tbl, col, dtype
                )
                stats_per_table[(sch, tbl)] = {
                    "row_count": row_count,
                    "non_empty": non_empty,
                    "distinct":  distinct,
                }
                n_stat_queries += 1
            per_col_stats[col] = stats_per_table
        conn.commit()
        print(f"  ran {n_stat_queries} stat queries")

        # Step 3 - designate owner & enumerate validations.
        validations = []
        for col, stats_per_table in per_col_stats.items():
            owner, _ = designate_owner(stats_per_table)
            if owner is None:
                continue
            for (sch, tbl), s in stats_per_table.items():
                if (sch, tbl) == owner:
                    continue
                if s["non_empty"] == 0:
                    continue
                # Order candidates by referrer non_empty desc (more useful first).
                validations.append({
                    "column":      col,
                    "dtype":       col_dtype[col],
                    "referrer":    (sch, tbl),
                    "referrer_ne": s["non_empty"],
                    "owner":       owner,
                    "owner_ne":    stats_per_table[owner]["non_empty"],
                })
        validations.sort(key=lambda v: v["referrer_ne"], reverse=True)
        print(f"Phase B: candidate (referrer, owner, column) triples: "
              f"{len(validations)}")
        if len(validations) > args.max_validations:
            print(f"  capping at --max-validations={args.max_validations}")
            validations = validations[:args.max_validations]

        # Step 4 - validate same-name candidates.
        records = []
        for idx, v in enumerate(validations, start=1):
            stats = overlap_stats(
                conn, v["referrer"], v["owner"],
                v["column"], v["column"],   # same-name: ref_col == own_col
                v["dtype"], args.timeout_ms,
            )
            rsch, rtbl = v["referrer"]
            osch, otbl = v["owner"]
            rec = {
                "rule":             "SAME_NAME",
                "ref_col":          v["column"],
                "own_col":          v["column"],
                "column":           v["column"],   # legacy field
                "dtype":            v["dtype"],
                "referrer_schema":  rsch,
                "referrer_table":   rtbl,
                "owner_schema":     osch,
                "owner_table":      otbl,
                **stats,
            }
            rec["confidence"] = stats.get("confidence", CONF_NONE)
            records.append(rec)
            if idx % 50 == 0 or idx == len(validations):
                ok = sum(1 for r in records if r.get("confidence") == CONF_HIGH)
                print(f"  [{idx:>4}/{len(validations)}] high-confidence so far: {ok}")
            conn.commit()

        # Step 5 - role-named candidates (Phase C).
        all_cols = fetch_all_columns(conn)
        role_candidates = find_role_named_candidates(all_cols)
        print(f"Phase C: role-named candidates: {len(role_candidates)}")
        for idx, v in enumerate(role_candidates, start=1):
            stats = overlap_stats(
                conn, v["referrer"], v["owner"],
                v["ref_col"], v["own_col"],
                v["dtype"], args.timeout_ms,
            )
            rsch, rtbl = v["referrer"]
            osch, otbl = v["owner"]
            rec = {
                "rule":             v["rule"],
                "ref_col":          v["ref_col"],
                "own_col":          v["own_col"],
                "column":           f"{v['ref_col']} -> {v['own_col']}",
                "dtype":            v["dtype"],
                "referrer_schema":  rsch,
                "referrer_table":   rtbl,
                "owner_schema":     osch,
                "owner_table":      otbl,
                **stats,
            }
            rec["confidence"] = stats.get("confidence", CONF_NONE)
            records.append(rec)
            if idx % 25 == 0 or idx == len(role_candidates):
                ok = sum(1 for r in records
                         if r.get("rule") != "SAME_NAME"
                         and r.get("confidence") == CONF_HIGH)
                print(f"  [C {idx:>4}/{len(role_candidates)}] role high-conf so far: {ok}")
            conn.commit()
    finally:
        conn.close()

    # Sort: confidence (high>medium>low>none), then referrer_ne descending.
    rank = {"high": 0, "medium": 1, "low": 2, "none": 3}
    records.sort(key=lambda r: (
        rank.get(r["confidence"], 4),
        -(r.get("n_referrer") or 0),
    ))

    # Write JSON (everything, all candidates).
    json_path = OUTPUT_DIR / "relationships_draft.json"
    json_path.write_text(json.dumps({
        "database": DB_CONFIG["dbname"],
        "shared_columns_considered": len(grouped),
        "validations_run":           len(records),
        "by_confidence": {
            c: sum(1 for r in records if r["confidence"] == c)
            for c in (CONF_HIGH, CONF_MEDIUM, CONF_LOW, CONF_NONE)
        },
        "relationships": records,
    }, indent=2), encoding="utf-8")

    # Write YAML (filtered by min-confidence).
    cutoff = rank[args.min_confidence]
    filtered = [r for r in records if rank.get(r["confidence"], 4) <= cutoff]
    yaml_path = OUTPUT_DIR / "relationships_draft.yaml"
    yaml_path.write_text(to_yaml(filtered), encoding="utf-8")

    print()
    print(f"Total candidates evaluated : {len(records)}")
    for c in (CONF_HIGH, CONF_MEDIUM, CONF_LOW, CONF_NONE):
        n = sum(1 for r in records if r["confidence"] == c)
        print(f"  {c:>6}: {n}")
    print(f"Wrote: {json_path}")
    print(f"Wrote: {yaml_path}  ({len(filtered)} records, "
          f"min-confidence={args.min_confidence})")


if __name__ == "__main__":
    main()
