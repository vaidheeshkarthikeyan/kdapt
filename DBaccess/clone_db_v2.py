"""
clone_db_v2.py - build a referentially-clean clone of KDAPT_AX2014_DB.

Pipeline:
  Phase 0  preflight    (read-only) - verify RECID + natural-key uniqueness,
                                       cycle-detect the FK graph
  Phase 1  DDL          generate output/v2_schema.sql
  Phase 2  topo-sort    order tables for safe load (owners first)
  Phase 3  migrate      per-row INSERT with savepoint + exception capture
  Phase 4  report       output/v2_migration_report.txt + v2_exceptions.json

Default = dry-run: phase 0 + phase 1 only (no writes anywhere).
--apply --confirm=YES is required to actually create the target DB.

Usage:
    python clone_db_v2.py                                   # dry-run
    python clone_db_v2.py --apply --confirm=YES             # create & migrate
    python clone_db_v2.py --target-db KDAPT_AX2014_DB_v2    # override name
    python clone_db_v2.py --confidence medium               # include medium FKs
    python clone_db_v2.py --drop-existing --apply --confirm=YES   # re-run
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict, Counter
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
from psycopg2 import errors as pgerrors

sys.path.insert(0, str(Path(__file__).parent))
from inspect_db import DB_CONFIG, fetch_columns  # noqa: E402

OUTPUT_DIR        = Path(__file__).parent / "output"
DEFAULT_TARGET_DB = "KDAPT_AX2014_DB_v2"
SCOPING_COLS      = ("DATAAREAID", "PARTITION")  # AX-universal
RELS_PATH         = OUTPUT_DIR / "relationships_draft.json"

# Confidence ranks for filtering relationships.
RANK = {"high": 0, "medium": 1, "low": 2, "none": 3}


# ---------------------------------------------------------------------------
# Identifier / type helpers
# ---------------------------------------------------------------------------

def q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def render_sql_type(c) -> str:
    t = c["data_type"]
    if t in ("character varying", "character"):
        if c["character_maximum_length"]:
            return f'{t}({c["character_maximum_length"]})'
        return t
    if t == "numeric":
        if c["numeric_precision"] is not None:
            if c["numeric_scale"] is not None:
                return f'numeric({c["numeric_precision"]},{c["numeric_scale"]})'
            return f'numeric({c["numeric_precision"]})'
        return "numeric"
    return t


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# Catalog loading
# ---------------------------------------------------------------------------

def fetch_base_tables(conn):
    sql = """
        SELECT table_schema, table_name
        FROM   information_schema.tables
        WHERE  table_type = 'BASE TABLE'
          AND  table_schema NOT IN ('pg_catalog','information_schema')
        ORDER  BY table_schema, table_name
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return [(s, t) for s, t in cur.fetchall()]


def load_relationships(min_confidence: str):
    data = json.loads(RELS_PATH.read_text(encoding="utf-8"))
    cutoff = RANK[min_confidence]
    rels = []
    for r in data["relationships"]:
        if RANK.get(r["confidence"], 4) > cutoff:
            continue
        # Drop self-loops & relationships that involve views (no FKs allowed
        # to views in Postgres). We will validate this against base_tables
        # in the caller.
        if (r["referrer_schema"] == r["owner_schema"]
                and r["referrer_table"] == r["owner_table"]):
            continue
        rels.append({
            "ref_sch":   r["referrer_schema"],
            "ref_tbl":   r["referrer_table"],
            "ref_col":   r.get("ref_col") or r.get("column"),
            "own_sch":   r["owner_schema"],
            "own_tbl":   r["owner_table"],
            "own_col":   r.get("own_col") or r.get("column"),
            "rule":      r.get("rule", "SAME_NAME"),
            "confidence":r["confidence"],
        })
    return rels


# ---------------------------------------------------------------------------
# Phase 0 - Preflight
# ---------------------------------------------------------------------------

def check_recid_uniqueness(conn, tables, cols_by_table):
    """Return dict (sch, tbl) -> {has_recid, unique, count, distinct, reason}."""
    out = {}
    print("  RECID uniqueness check ...")
    for i, (sch, tbl) in enumerate(tables, start=1):
        cols = cols_by_table.get((sch, tbl), [])
        names = {c["column_name"] for c in cols}
        if "RECID" not in names:
            out[(sch, tbl)] = {"has_recid": False, "unique": False,
                               "reason": "no RECID column"}
            continue
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f'SELECT COUNT(*), COUNT(DISTINCT "RECID") '
                    f'FROM {q(sch)}.{q(tbl)} '
                    f'WHERE "RECID" IS NOT NULL'
                )
                total, distinct = cur.fetchone()
        except psycopg2.Error as exc:
            conn.rollback()
            out[(sch, tbl)] = {"has_recid": True, "unique": False,
                               "reason": f"query error: {exc}"}
            continue
        is_unique = (total > 0 and total == distinct)
        out[(sch, tbl)] = {
            "has_recid": True, "unique": is_unique,
            "count": total, "distinct": distinct,
            "reason": "" if is_unique else
                      ("zero rows" if total == 0
                       else f"{total - distinct} duplicate RECID(s)"),
        }
        if i % 25 == 0:
            print(f"    [{i}/{len(tables)}]")
    return out


def check_composite_uniqueness(conn, owner_natkeys, cols_by_table):
    """Return dict (sch, tbl, natkey_col) -> uniqueness info on
    (natkey_col, DATAAREAID, PARTITION) composite key."""
    out = {}
    print(f"  composite natural-key uniqueness check on "
          f"{sum(len(v) for v in owner_natkeys.values())} owner keys ...")
    for (sch, tbl), natkey_cols in owner_natkeys.items():
        existing_cols = {c["column_name"]
                         for c in cols_by_table.get((sch, tbl), [])}
        scope = [c for c in SCOPING_COLS if c in existing_cols]
        for natkey in natkey_cols:
            if natkey not in existing_cols:
                out[(sch, tbl, natkey)] = {"unique": False,
                                            "reason": "natkey column missing"}
                continue
            key = (natkey,) + tuple(scope)
            qual = ", ".join(q(c) for c in key)
            wh = " AND ".join(f"{q(c)} IS NOT NULL" for c in key)
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f'SELECT COUNT(*), COUNT(DISTINCT ROW({qual})) '
                        f'FROM {q(sch)}.{q(tbl)} WHERE {wh}'
                    )
                    total, distinct = cur.fetchone()
            except psycopg2.Error as exc:
                conn.rollback()
                out[(sch, tbl, natkey)] = {"unique": False,
                                            "reason": f"query error: {exc}"}
                continue
            is_unique = (total > 0 and total == distinct)
            out[(sch, tbl, natkey)] = {
                "unique":   is_unique,
                "count":    total,
                "distinct": distinct,
                "key":      list(key),
                "reason":   "" if is_unique else
                            ("zero rows" if total == 0
                             else f"{total - distinct} duplicate composite key(s)"),
            }
    return out


def detect_cycles(rels, base_tables):
    """Return list of cycles, each a list of (sch, tbl) nodes."""
    g = defaultdict(set)
    bt = set(base_tables)
    for r in rels:
        a = (r["ref_sch"], r["ref_tbl"])
        b = (r["own_sch"], r["own_tbl"])
        if a in bt and b in bt and a != b:
            g[a].add(b)

    # Tarjan's SCC
    index = [0]
    stack = []
    on_stack = set()
    indices = {}
    lowlinks = {}
    cycles = []

    def strongconnect(v):
        indices[v] = index[0]
        lowlinks[v] = index[0]
        index[0] += 1
        stack.append(v)
        on_stack.add(v)
        for w in g.get(v, ()):
            if w not in indices:
                strongconnect(w)
                lowlinks[v] = min(lowlinks[v], lowlinks[w])
            elif w in on_stack:
                lowlinks[v] = min(lowlinks[v], indices[w])
        if lowlinks[v] == indices[v]:
            comp = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                comp.append(w)
                if w == v:
                    break
            if len(comp) > 1:
                cycles.append(comp)

    sys.setrecursionlimit(2000)
    for v in list(g.keys()):
        if v not in indices:
            strongconnect(v)
    return cycles


# ---------------------------------------------------------------------------
# Phase 1 - DDL generation
# ---------------------------------------------------------------------------

def generate_pre_load_ddl(target_db, base_tables, cols_by_table, recid_check,
                           owner_unique_keys):
    """Pre-load DDL: schema, CREATE TABLE, PK on RECID, UNIQUE on owner natural
    keys, and the public._migration_exceptions table. NO FKs, NO FK-side
    indexes - those come after bulk COPY (faster, and FKs need anti-join
    validation against loaded data first)."""
    lines = []
    lines.append(f"-- Pre-load DDL by clone_db_v2.py at {utc_now()}")
    lines.append(f"-- Target: {target_db}")
    lines.append(f"-- Tables: {len(base_tables)}")
    lines.append("")

    # -- Schema
    schemas = sorted({sch for sch, _ in base_tables})
    for s in schemas:
        lines.append(f"CREATE SCHEMA IF NOT EXISTS {q(s)};")
    lines.append("")

    # -- CREATE TABLE
    for sch, tbl in base_tables:
        cols = cols_by_table.get((sch, tbl), [])
        col_lines = []
        for c in cols:
            line = f'    {q(c["column_name"])} {render_sql_type(c)}'
            # No NOT NULL: AX uses '' as 'unset' and we will translate FK
            # columns to NULL on insert. Anywhere we trust uniqueness we add
            # constraints below.
            col_lines.append(line)
        lines.append(f"CREATE TABLE {q(sch)}.{q(tbl)} (")
        lines.append(",\n".join(col_lines))
        lines.append(");")
        lines.append("")

    # -- Primary keys (RECID where unique)
    lines.append("-- ========== PRIMARY KEYS (RECID) ==========")
    pk_count = 0
    for sch, tbl in base_tables:
        info = recid_check.get((sch, tbl), {})
        if info.get("unique"):
            lines.append(
                f'ALTER TABLE {q(sch)}.{q(tbl)} '
                f'ADD CONSTRAINT {q(f"pk_{tbl}")} PRIMARY KEY ("RECID");'
            )
            pk_count += 1
    lines.append(f"-- {pk_count} PKs added; "
                 f"{len(base_tables)-pk_count} tables skipped "
                 f"(no RECID column or non-unique RECID)")
    lines.append("")

    # -- Unique constraints on owner natural keys
    lines.append("-- ========== UNIQUE on owner natural keys ==========")
    uq_count = 0
    for (sch, tbl, natkey), info in owner_unique_keys.items():
        if not info.get("unique"):
            continue
        cols = info["key"]
        cname = f"uq_{tbl}__{natkey}"[:60]
        lines.append(
            f'ALTER TABLE {q(sch)}.{q(tbl)} '
            f'ADD CONSTRAINT {q(cname)} UNIQUE ({", ".join(q(c) for c in cols)});'
        )
        uq_count += 1
    lines.append(f"-- {uq_count} unique constraints added")
    lines.append("")

    # FKs and FK-side indexes are emitted by generate_fk_specs; they are
    # applied AFTER bulk data load + per-FK anti-join validation.

    # -- Migration exceptions table
    lines.append("-- ========== Migration exceptions table ==========")
    lines.append("""
CREATE TABLE IF NOT EXISTS public._migration_exceptions (
    id           bigserial PRIMARY KEY,
    captured_at  timestamptz NOT NULL DEFAULT now(),
    schema_name  text        NOT NULL,
    table_name   text        NOT NULL,
    recid        bigint,
    error_class  text        NOT NULL,
    error_detail text,
    source_row   jsonb
);
CREATE INDEX IF NOT EXISTS ix_migex_table ON public._migration_exceptions(schema_name, table_name);
CREATE INDEX IF NOT EXISTS ix_migex_class ON public._migration_exceptions(error_class);
""".strip())
    lines.append("")

    return "\n".join(lines) + "\n"


def generate_fk_specs(surviving_rels, deferrable_rels):
    """Return a list of dicts, one per FK, each containing:
        ref_sch, ref_tbl, own_sch, own_tbl, ref_cols, own_cols,
        fk_name, fk_ddl, ix_name, ix_ddl
    """
    deferrable_set = {(r["ref_sch"], r["ref_tbl"], r["ref_col"],
                       r["own_sch"], r["own_tbl"], r["own_col"])
                      for r in deferrable_rels}
    seen_idx = set()
    specs = []
    for r in surviving_rels:
        ref_cols = (r["ref_col"],) + tuple(SCOPING_COLS)
        own_cols = (r["own_col"],) + tuple(SCOPING_COLS)
        fk_name = f"fk_{r['ref_tbl']}__{r['ref_col']}__{r['own_tbl']}"[:60]
        deferrable_clause = " DEFERRABLE INITIALLY DEFERRED" if (
            r["ref_sch"], r["ref_tbl"], r["ref_col"],
            r["own_sch"], r["own_tbl"], r["own_col"]) in deferrable_set else ""
        fk_ddl = (
            f'ALTER TABLE {q(r["ref_sch"])}.{q(r["ref_tbl"])} '
            f'ADD CONSTRAINT {q(fk_name)} '
            f'FOREIGN KEY ({", ".join(q(c) for c in ref_cols)}) '
            f'REFERENCES {q(r["own_sch"])}.{q(r["own_tbl"])} '
            f'({", ".join(q(c) for c in own_cols)}) '
            f'MATCH SIMPLE{deferrable_clause};'
        )
        ix_key = (r["ref_sch"], r["ref_tbl"], ref_cols)
        if ix_key in seen_idx:
            ix_name, ix_ddl = None, None
        else:
            seen_idx.add(ix_key)
            ix_name = f"ix_{r['ref_tbl']}__{r['ref_col']}"[:60]
            ix_ddl = (
                f'CREATE INDEX {q(ix_name)} '
                f'ON {q(r["ref_sch"])}.{q(r["ref_tbl"])} '
                f'({", ".join(q(c) for c in ref_cols)});'
            )
        specs.append({
            "ref_sch":  r["ref_sch"], "ref_tbl": r["ref_tbl"],
            "own_sch":  r["own_sch"], "own_tbl": r["own_tbl"],
            "ref_cols": list(ref_cols),
            "own_cols": list(own_cols),
            "fk_name":  fk_name,
            "fk_ddl":   fk_ddl,
            "ix_name":  ix_name,
            "ix_ddl":   ix_ddl,
        })
    return specs


# ---------------------------------------------------------------------------
# Phase 2 - Topological sort
# ---------------------------------------------------------------------------

def topological_order(base_tables, rels, deferrable_set):
    """Return list of (sch, tbl) in load order: owners first, referrers later.
    Tables whose FKs are all deferrable get loaded in arbitrary order at the
    end (we group them as 'cycle component')."""
    nodes = list(base_tables)
    in_edges = defaultdict(set)   # tbl -> tables it depends on (owners)
    for r in rels:
        ref = (r["ref_sch"], r["ref_tbl"])
        own = (r["own_sch"], r["own_tbl"])
        if ref == own:
            continue
        if (r["ref_sch"], r["ref_tbl"], r["ref_col"],
            r["own_sch"], r["own_tbl"], r["own_col"]) in deferrable_set:
            continue  # deferred FKs don't constrain load order
        if own in set(nodes):
            in_edges[ref].add(own)

    pending = set(nodes)
    order = []
    while pending:
        roots = [n for n in sorted(pending)
                 if not (in_edges.get(n, set()) & pending)]
        if not roots:
            # remaining are in deferred-only cycles; load all
            order.extend(sorted(pending))
            break
        for r in roots:
            order.append(r)
            pending.discard(r)
    return order


# ---------------------------------------------------------------------------
# Phase 3 - Migration
# ---------------------------------------------------------------------------

def migrate_table_bulk(src_conn, tgt_conn, sch, tbl, cols, fk_columns,
                        exceptions_buffer):
    """Bulk COPY one table. Falls back to per-row INSERT on failure so we can
    capture which rows specifically violate PK / UNIQUE / NOT NULL."""
    import tempfile

    col_names = [c["column_name"] for c in cols]
    fk_col_set = fk_columns.get((sch, tbl), set())
    text_types = ("character varying", "character", "text")
    fk_text_cols = {c["column_name"] for c in cols
                    if c["column_name"] in fk_col_set
                    and c["data_type"] in text_types}

    src_proj = []
    for c in col_names:
        if c in fk_text_cols:
            src_proj.append(f"NULLIF({q(c)}, '') AS {q(c)}")
        else:
            src_proj.append(q(c))
    select_expr = ", ".join(src_proj)
    src_select = f"SELECT {select_expr} FROM {q(sch)}.{q(tbl)}"
    col_list   = ", ".join(q(c) for c in col_names)

    # Bulk path: COPY (SELECT ...) TO STDOUT, then COPY ... FROM STDIN.
    with tempfile.SpooledTemporaryFile(max_size=200 * 1024 * 1024,
                                        mode="w+b") as buf:
        src_conn.rollback()  # leave any prior state
        try:
            with src_conn.cursor() as scur:
                scur.copy_expert(
                    f"COPY ({src_select}) TO STDOUT WITH (FORMAT TEXT)",
                    buf,
                )
            buf.seek(0)
            tgt_conn.autocommit = False
            try:
                with tgt_conn.cursor() as tcur:
                    tcur.copy_expert(
                        f'COPY {q(sch)}.{q(tbl)} ({col_list}) '
                        f'FROM STDIN WITH (FORMAT TEXT)',
                        buf,
                    )
                    inserted = tcur.rowcount
                tgt_conn.commit()
                return {"method":   "bulk",
                        "inserted": inserted or 0,
                        "rejected": 0,
                        "by_class": {}}
            except psycopg2.Error as exc:
                tgt_conn.rollback()
                # Bulk failed - retry per-row to find the bad ones.
                klass = type(exc).__name__
                detail = (exc.pgerror or str(exc)).strip().splitlines()[0][:200]
                print(f"    [bulk failed: {klass} - {detail}; retrying per-row]")
                return migrate_table_individual(
                    src_conn, tgt_conn, sch, tbl, cols, fk_columns,
                    exceptions_buffer
                )
        except psycopg2.Error as exc:
            src_conn.rollback()
            return {"method":   "bulk_source_error",
                    "inserted": 0, "rejected": 0, "by_class": {},
                    "error":    str(exc)[:200]}


def migrate_table_individual(src_conn, tgt_conn, sch, tbl, cols, fk_columns,
                              exceptions_buffer):
    """Per-row insert with savepoint, capturing exceptions. Used as a fallback
    when bulk COPY fails; not the default path."""
    col_names = [c["column_name"] for c in cols]
    has_recid = "RECID" in col_names
    fk_col_set = fk_columns.get((sch, tbl), set())
    text_types = ("character varying", "character", "text")
    fk_text_cols = {c["column_name"] for c in cols
                    if c["column_name"] in fk_col_set
                    and c["data_type"] in text_types}

    placeholders = ", ".join(["%s"] * len(col_names))
    col_list = ", ".join(q(c) for c in col_names)
    insert_sql = (f'INSERT INTO {q(sch)}.{q(tbl)} ({col_list}) '
                  f'VALUES ({placeholders})')
    select_sql = f'SELECT {col_list} FROM {q(sch)}.{q(tbl)}'

    stats = {"method": "individual", "inserted": 0, "rejected": 0,
             "by_class": Counter()}
    src_conn.rollback()
    tgt_conn.autocommit = False
    cur_name = f"src_{sch}_{tbl}_{int(time.time())}"
    with src_conn.cursor(name=cur_name) as scur:
        scur.itersize = 5000
        scur.execute(select_sql)
        with tgt_conn.cursor() as tcur:
            for row in scur:
                if fk_text_cols:
                    new_row = list(row)
                    for i, name in enumerate(col_names):
                        if name in fk_text_cols and new_row[i] == "":
                            new_row[i] = None
                    row_to_insert = tuple(new_row)
                else:
                    row_to_insert = tuple(row)

                tcur.execute("SAVEPOINT row_insert")
                try:
                    tcur.execute(insert_sql, row_to_insert)
                    tcur.execute("RELEASE SAVEPOINT row_insert")
                    stats["inserted"] += 1
                except psycopg2.Error as exc:
                    tcur.execute("ROLLBACK TO SAVEPOINT row_insert")
                    stats["rejected"] += 1
                    klass = type(exc).__name__
                    stats["by_class"][klass] += 1
                    recid = None
                    if has_recid:
                        try:
                            recid = int(row[col_names.index("RECID")])
                        except Exception:
                            recid = None
                    detail = (exc.diag.message_primary or str(exc))[:500]
                    src_dict_safe = {
                        col_names[i]: (None if row[i] is None
                                        else row[i].isoformat()
                                        if hasattr(row[i], "isoformat")
                                        else (str(row[i])
                                              if not isinstance(row[i], (int, float, bool, str))
                                              else row[i]))
                        for i in range(len(col_names))
                    }
                    exceptions_buffer.append({
                        "schema_name": sch,
                        "table_name":  tbl,
                        "recid":       recid,
                        "error_class": klass,
                        "error_detail": detail,
                        "source_row":  json.dumps(src_dict_safe, default=str),
                    })
    tgt_conn.commit()
    return stats


def validate_and_add_fks(tgt_conn, fk_specs, exceptions_buffer):
    """For each FK spec: anti-join check on already-loaded data. If clean,
    apply the FK ALTER TABLE; if violations exist, log every violating row
    to exceptions and SKIP the FK (it can be added manually later)."""
    fk_added   = 0
    fk_skipped = 0
    total_violations = 0
    tgt_conn.autocommit = False
    for i, spec in enumerate(fk_specs, start=1):
        ref_q = f'{q(spec["ref_sch"])}.{q(spec["ref_tbl"])}'
        own_q = f'{q(spec["own_sch"])}.{q(spec["own_tbl"])}'
        ref_cols = spec["ref_cols"]
        own_cols = spec["own_cols"]

        on = " AND ".join(f"r.{q(rc)} = o.{q(oc)}"
                          for rc, oc in zip(ref_cols, own_cols))
        nonnull = " AND ".join(f"r.{q(c)} IS NOT NULL" for c in ref_cols)

        select_violators = (
            f'SELECT r."RECID", '
            f'       {", ".join(f"r.{q(c)}" for c in ref_cols)} '
            f'FROM   {ref_q} r '
            f'LEFT JOIN {own_q} o ON {on} '
            f'WHERE  {nonnull} '
            f'  AND  o.{q(own_cols[0])} IS NULL'
        )
        try:
            with tgt_conn.cursor() as cur:
                cur.execute(select_violators)
                violators = cur.fetchall()
            tgt_conn.commit()
        except psycopg2.Error as exc:
            tgt_conn.rollback()
            print(f"  [{i:>3}/{len(fk_specs)}] FK check FAILED on "
                  f"{spec['fk_name']}: {exc}")
            fk_skipped += 1
            continue

        if not violators:
            try:
                with tgt_conn.cursor() as cur:
                    cur.execute(spec["fk_ddl"])
                tgt_conn.commit()
                fk_added += 1
                if i % 10 == 0 or i == len(fk_specs):
                    print(f"  [{i:>3}/{len(fk_specs)}] added: {spec['fk_name']}")
            except psycopg2.Error as exc:
                tgt_conn.rollback()
                print(f"  [{i:>3}/{len(fk_specs)}] could not add "
                      f"{spec['fk_name']}: {exc}")
                fk_skipped += 1
        else:
            fk_skipped += 1
            total_violations += len(violators)
            print(f"  [{i:>3}/{len(fk_specs)}] SKIP {spec['fk_name']}  "
                  f"({len(violators)} FK violations)")
            for vrow in violators:
                recid = vrow[0]
                vals = {c: (None if v is None else str(v))
                        for c, v in zip(ref_cols, vrow[1:])}
                exceptions_buffer.append({
                    "schema_name": spec["ref_sch"],
                    "table_name":  spec["ref_tbl"],
                    "recid":       recid,
                    "error_class": "FKViolation",
                    "error_detail": (
                        f"FK {spec['fk_name']} would fail: "
                        f"no row in {spec['own_tbl']} matches "
                        + ", ".join(f"{c}={vals[c]!r}" for c in ref_cols)
                    )[:500],
                    "source_row":  json.dumps(vals),
                })
    return fk_added, fk_skipped, total_violations


def add_fk_indexes(tgt_conn, fk_specs):
    """Create indexes on FK referrer-side columns. After data load. Skips
    duplicate index defs (one per (table, cols))."""
    n = 0
    tgt_conn.autocommit = False
    for spec in fk_specs:
        if not spec["ix_ddl"]:
            continue
        try:
            with tgt_conn.cursor() as cur:
                cur.execute(spec["ix_ddl"])
            tgt_conn.commit()
            n += 1
        except psycopg2.Error as exc:
            tgt_conn.rollback()
            print(f"  [WARN] could not create {spec['ix_name']}: {exc}")
    return n


def flush_exceptions(tgt_conn, buffer):
    if not buffer:
        return
    tgt_conn.autocommit = False
    with tgt_conn.cursor() as cur:
        for e in buffer:
            cur.execute(
                "INSERT INTO public._migration_exceptions "
                "(schema_name, table_name, recid, error_class, "
                " error_detail, source_row) "
                "VALUES (%s, %s, %s, %s, %s, %s::jsonb)",
                (e["schema_name"], e["table_name"], e["recid"],
                 e["error_class"], e["error_detail"], e["source_row"]),
            )
    tgt_conn.commit()
    buffer.clear()


# ---------------------------------------------------------------------------
# DB lifecycle
# ---------------------------------------------------------------------------

def admin_connect():
    cfg = {**DB_CONFIG, "dbname": "postgres"}
    c = psycopg2.connect(**cfg, connect_timeout=15)
    c.autocommit = True
    return c


def target_exists(target_db):
    """Avoid `with conn:` here - psycopg2's connection-as-context-manager
    starts a transaction even when autocommit=True is set, and
    CREATE/DROP DATABASE can't run inside a transaction."""
    c = admin_connect()
    try:
        cur = c.cursor()
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (target_db,))
        return cur.fetchone() is not None
    finally:
        c.close()


def drop_target(target_db):
    c = admin_connect()
    try:
        cur = c.cursor()
        cur.execute(f'DROP DATABASE {q(target_db)}')
    finally:
        c.close()


def create_target(target_db):
    c = admin_connect()
    try:
        cur = c.cursor()
        cur.execute(
            f'CREATE DATABASE {q(target_db)} '
            f'OWNER {q(DB_CONFIG["user"])} '
            f'TEMPLATE template0 ENCODING \'UTF8\''
        )
    finally:
        c.close()


def target_connect(target_db):
    cfg = {**DB_CONFIG, "dbname": target_db}
    return psycopg2.connect(**cfg, connect_timeout=15)


def apply_ddl(tgt_conn, ddl_text):
    """Apply DDL in one transaction (so a failure leaves nothing half-built).

    Strategy: strip whole-line `--` comments first (their content can include
    `;` which the simple semicolon-splitter would otherwise treat as a
    statement boundary), then split on `;` outside string literals."""
    no_comments_lines = []
    for line in ddl_text.splitlines():
        if line.lstrip().startswith("--"):
            no_comments_lines.append("")
        else:
            no_comments_lines.append(line)
    cleaned = "\n".join(no_comments_lines)

    statements = []
    buf = []
    in_str = False
    for ch in cleaned:
        buf.append(ch)
        if ch == "'":
            in_str = not in_str
        if ch == ";" and not in_str:
            stmt = "".join(buf).strip()
            buf = []
            if stmt and stmt != ";":
                statements.append(stmt)

    tgt_conn.autocommit = False
    with tgt_conn.cursor() as cur:
        for s in statements:
            cur.execute(s)
    tgt_conn.commit()


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true",
                   help="Actually create the target DB and migrate data.")
    p.add_argument("--confirm", default="",
                   help="Must equal 'YES' alongside --apply.")
    p.add_argument("--target-db", default=DEFAULT_TARGET_DB)
    p.add_argument("--confidence", choices=["high", "medium", "low"],
                   default="high")
    p.add_argument("--drop-existing", action="store_true",
                   help="If --apply and target already exists, drop it first.")
    args = p.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"=== clone_db_v2.py === target = {args.target_db}, "
          f"confidence threshold = {args.confidence}")

    # --- Phase 0: Preflight (read-only on source) ---
    print()
    print("Phase 0: Preflight")
    src = psycopg2.connect(**DB_CONFIG, connect_timeout=15)
    try:
        base_tables = fetch_base_tables(src)
        print(f"  base tables: {len(base_tables)}")
        cols_by_table = {(s, t): fetch_columns(src, s, t)
                         for s, t in base_tables}

        rels_all = load_relationships(args.confidence)
        # Drop relationships that point at non-base tables (i.e. views).
        bt_set = set(base_tables)
        rels = [r for r in rels_all
                if (r["ref_sch"], r["ref_tbl"]) in bt_set
                and (r["own_sch"], r["own_tbl"]) in bt_set]
        dropped_view_rels = len(rels_all) - len(rels)
        print(f"  relationships at >= {args.confidence} confidence: {len(rels_all)} "
              f"(dropped {dropped_view_rels} that referenced views)")

        recid_check = check_recid_uniqueness(src, base_tables, cols_by_table)
        recid_pkable = sum(1 for v in recid_check.values() if v.get("unique"))
        print(f"  RECID-PK candidates: {recid_pkable}/{len(base_tables)}")

        owner_natkeys = defaultdict(set)
        for r in rels:
            owner_natkeys[(r["own_sch"], r["own_tbl"])].add(r["own_col"])
        composite_check = check_composite_uniqueness(
            src, owner_natkeys, cols_by_table
        )
        composite_unique = sum(1 for v in composite_check.values()
                                if v.get("unique"))
        print(f"  composite (natkey, DATAAREAID, PARTITION) "
              f"unique: {composite_unique}/{len(composite_check)}")

        # Drop relationships whose owner natural key isn't composite-unique.
        surviving_rels = []
        dropped_for_uniq = 0
        for r in rels:
            info = composite_check.get(
                (r["own_sch"], r["own_tbl"], r["own_col"]), {})
            if info.get("unique"):
                surviving_rels.append(r)
            else:
                dropped_for_uniq += 1
        print(f"  surviving FKs after uniqueness gate: {len(surviving_rels)} "
              f"(dropped {dropped_for_uniq})")

        cycles = detect_cycles(surviving_rels, base_tables)
        cycle_nodes = {n for c in cycles for n in c}
        print(f"  cycles detected: {len(cycles)} "
              f"({len(cycle_nodes)} tables involved)")

        deferrable_rels = [r for r in surviving_rels
                            if (r["ref_sch"], r["ref_tbl"]) in cycle_nodes
                            and (r["own_sch"], r["own_tbl"]) in cycle_nodes]
        print(f"  FKs marked DEFERRABLE: {len(deferrable_rels)}")
    finally:
        src.close()

    # --- Write preflight artifact ---
    preflight = {
        "generated_at": utc_now(),
        "target_db":    args.target_db,
        "confidence":   args.confidence,
        "base_tables":  len(base_tables),
        "relationships_loaded":  len(rels_all),
        "relationships_after_view_filter": len(rels),
        "relationships_surviving_uniqueness": len(surviving_rels),
        "recid_check": {
            f"{s}.{t}": v for (s, t), v in recid_check.items()
        },
        "composite_check": {
            f"{s}.{t}::{c}": v for (s, t, c), v in composite_check.items()
        },
        "cycles": [[f"{s}.{t}" for s, t in c] for c in cycles],
        "deferrable_count": len(deferrable_rels),
    }
    (OUTPUT_DIR / "v2_preflight.json").write_text(
        json.dumps(preflight, indent=2, default=str), encoding="utf-8"
    )
    print(f"  wrote: {OUTPUT_DIR / 'v2_preflight.json'}")

    # --- Phase 1: DDL generation ---
    print()
    print("Phase 1: DDL generation")
    pre_ddl = generate_pre_load_ddl(args.target_db, base_tables, cols_by_table,
                                      recid_check, composite_check)
    fk_specs = generate_fk_specs(surviving_rels, deferrable_rels)
    # Combined SQL for human review.
    combined = (
        pre_ddl
        + "\n-- ===== POST-LOAD: FK indexes =====\n"
        + "\n".join(s["ix_ddl"] for s in fk_specs if s["ix_ddl"])
        + "\n\n-- ===== POST-LOAD: FK constraints (only added after anti-join validation) =====\n"
        + "\n".join(s["fk_ddl"] for s in fk_specs)
        + "\n"
    )
    ddl_path = OUTPUT_DIR / "v2_schema.sql"
    ddl_path.write_text(combined, encoding="utf-8")
    print(f"  wrote: {ddl_path}  ({len(combined):,} chars)")
    print(f"  FK specs: {len(fk_specs)}")

    # --- Phase 2: topo sort (used both for dry-run summary and apply) ---
    deferrable_set = {(r["ref_sch"], r["ref_tbl"], r["ref_col"],
                       r["own_sch"], r["own_tbl"], r["own_col"])
                      for r in deferrable_rels}
    load_order = topological_order(base_tables, surviving_rels, deferrable_set)
    print(f"  load order computed: {len(load_order)} tables")
    print(f"    first 5: {[t for _, t in load_order[:5]]}")
    print(f"    last  5: {[t for _, t in load_order[-5:]]}")

    if not args.apply:
        print()
        print("[dry-run] Skipping target-DB creation, DDL apply, and migration.")
        print("[dry-run] Re-run with --apply --confirm=YES to proceed.")
        return

    if args.confirm != "YES":
        print()
        print("ABORT: --apply requires --confirm=YES.", file=sys.stderr)
        sys.exit(2)

    # --- Apply: create target DB ---
    print()
    print(f"Phase 1b: Creating target DB '{args.target_db}' ...")
    if target_exists(args.target_db):
        if args.drop_existing:
            print("  target exists, dropping ...")
            drop_target(args.target_db)
        else:
            print(f"ABORT: target DB '{args.target_db}' already exists. "
                  f"Pass --drop-existing to recreate.", file=sys.stderr)
            sys.exit(2)
    create_target(args.target_db)
    print("  created.")

    tgt = target_connect(args.target_db)
    try:
        # --- Apply pre-load DDL ---
        print()
        print("Phase 1c: Applying pre-load DDL (tables + PKs + UNIQUE) ...")
        t0 = time.time()
        apply_ddl(tgt, pre_ddl)
        print(f"  done in {time.time()-t0:.1f}s")

        # --- Phase 3: Bulk migrate ---
        print()
        print("Phase 3: Bulk-loading data (COPY per table)")

        # FK column inventory per referrer (for ''→NULL transform)
        fk_columns = defaultdict(set)
        for r in surviving_rels:
            fk_columns[(r["ref_sch"], r["ref_tbl"])].add(r["ref_col"])

        src = psycopg2.connect(**DB_CONFIG, connect_timeout=15)
        src.autocommit = False
        all_stats = {}
        exceptions_buffer = []
        try:
            for i, (sch, tbl) in enumerate(load_order, start=1):
                t0 = time.time()
                cols = cols_by_table.get((sch, tbl), [])
                try:
                    stats = migrate_table_bulk(
                        src, tgt, sch, tbl, cols, fk_columns,
                        exceptions_buffer
                    )
                    flush_exceptions(tgt, exceptions_buffer)
                except Exception as exc:
                    tgt.rollback()
                    print(f"  [{i:>3}/{len(load_order)}] {sch}.{tbl}  "
                          f"FATAL during migrate: {exc}")
                    all_stats[f"{sch}.{tbl}"] = {"fatal": str(exc)}
                    continue
                src.rollback()
                dur = time.time() - t0
                all_stats[f"{sch}.{tbl}"] = stats
                rej = stats.get("rejected", 0)
                meth = stats.get("method", "?")
                print(f"  [{i:>3}/{len(load_order)}] "
                      f"{tbl:<40}  in={stats['inserted']:>7}  "
                      f"rej={rej:>5}  ({meth}, {dur:.1f}s)")
        finally:
            src.close()

        # --- Phase 3b: FK indexes (post-load, faster than pre-load) ---
        print()
        print("Phase 3b: Creating FK-side indexes ...")
        t0 = time.time()
        n_idx = add_fk_indexes(tgt, fk_specs)
        print(f"  done: {n_idx} indexes in {time.time()-t0:.1f}s")

        # --- Phase 3c: FK validation + creation via anti-join ---
        print()
        print("Phase 3c: Validating FKs against loaded data and adding "
              "ones that pass ...")
        t0 = time.time()
        fk_added, fk_skipped, fk_violations = validate_and_add_fks(
            tgt, fk_specs, exceptions_buffer
        )
        flush_exceptions(tgt, exceptions_buffer)
        tgt.commit()
        print(f"  done in {time.time()-t0:.1f}s: "
              f"added={fk_added}  skipped={fk_skipped}  "
              f"violations_logged={fk_violations}")

        # --- Phase 4: Reports ---
        print()
        print("Phase 4: Reports")
        total_in  = sum(s.get("inserted", 0) for s in all_stats.values()
                        if isinstance(s, dict))
        total_rej = sum(s.get("rejected", 0) for s in all_stats.values()
                        if isinstance(s, dict))
        report = []
        report.append("=" * 100)
        report.append(f"  MIGRATION REPORT - {args.target_db}")
        report.append("=" * 100)
        report.append(f"Source DB        : {DB_CONFIG['dbname']}")
        report.append(f"Target DB        : {args.target_db}")
        report.append(f"Tables loaded    : {len(load_order)}")
        report.append(f"Total rows in    : {total_in:,}")
        report.append(f"Total rows rej.  : {total_rej:,}")
        report.append("")
        report.append("PER-TABLE")
        report.append("-" * 100)
        for tname, stats in all_stats.items():
            if "fatal" in stats:
                report.append(f"  {tname:<55}  FATAL: {stats['fatal']}")
                continue
            cls_summary = ", ".join(f"{k}={v}" for k, v in
                                     stats.get("by_class", {}).items())
            report.append(f"  {tname:<55}  in={stats['inserted']:>7}  "
                          f"rej={stats['rejected']:>5}  {cls_summary}")
        rpt_path = OUTPUT_DIR / "v2_migration_report.txt"
        rpt_path.write_text("\n".join(report) + "\n", encoding="utf-8")
        print(f"  wrote: {rpt_path}")

        # JSON dump
        ex_path = OUTPUT_DIR / "v2_migration_summary.json"
        ex_path.write_text(json.dumps({
            "target_db": args.target_db,
            "completed_at": utc_now(),
            "tables": all_stats,
            "totals": {"inserted": total_in, "rejected": total_rej},
        }, indent=2, default=str), encoding="utf-8")
        print(f"  wrote: {ex_path}")
        print()
        print(f"DONE. {total_in:,} rows inserted, {total_rej:,} rejected. "
              f"See {rpt_path} and "
              f"{args.target_db}.public._migration_exceptions for details.")
    finally:
        tgt.close()


if __name__ == "__main__":
    main()
