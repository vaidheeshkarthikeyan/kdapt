"""
Inspect primary keys, foreign keys, unique constraints, check constraints,
not-null columns, and indexes (including unique indexes acting like PKs)
across every user table in KDAPT_AX2014_DB.

Connection settings come from the same env vars / defaults as the other
DBaccess scripts.

Usage:
    python inspect_constraints.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import psycopg2
from psycopg2.extras import RealDictCursor

sys.path.insert(0, str(Path(__file__).parent))
from inspect_db import DB_CONFIG  # noqa: E402

OUTPUT_DIR = Path(__file__).parent / "output"
SCHEMA_FILTER = "AND n.nspname NOT IN ('pg_catalog','information_schema','pg_toast')"


def q(conn, sql):
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql)
        return cur.fetchall()


def main():
    print(f"Connecting to {DB_CONFIG['dbname']} @ {DB_CONFIG['host']}:{DB_CONFIG['port']}...")
    conn = psycopg2.connect(**DB_CONFIG, connect_timeout=15)
    try:
        # --- 1. Constraints by type (PK / FK / UNIQUE / CHECK) ---
        constraints = q(conn, f"""
            SELECT n.nspname           AS schema,
                   c.relname           AS table,
                   con.conname         AS name,
                   CASE con.contype
                        WHEN 'p' THEN 'PRIMARY KEY'
                        WHEN 'f' THEN 'FOREIGN KEY'
                        WHEN 'u' THEN 'UNIQUE'
                        WHEN 'c' THEN 'CHECK'
                        WHEN 'x' THEN 'EXCLUSION'
                        ELSE       con.contype::text
                   END                 AS type,
                   pg_get_constraintdef(con.oid) AS def
            FROM   pg_constraint con
            JOIN   pg_class      c ON c.oid = con.conrelid
            JOIN   pg_namespace  n ON n.oid = c.relnamespace
            WHERE  c.relkind = 'r'
              {SCHEMA_FILTER}
            ORDER  BY n.nspname, c.relname, con.contype
        """)

        # --- 2. Indexes (every index, with whether it is unique / a PK) ---
        indexes = q(conn, f"""
            SELECT n.nspname     AS schema,
                   t.relname     AS table,
                   i.relname     AS index_name,
                   ix.indisunique AS is_unique,
                   ix.indisprimary AS is_primary,
                   pg_get_indexdef(ix.indexrelid) AS def
            FROM   pg_index ix
            JOIN   pg_class t ON t.oid = ix.indrelid
            JOIN   pg_class i ON i.oid = ix.indexrelid
            JOIN   pg_namespace n ON n.oid = t.relnamespace
            WHERE  t.relkind = 'r'
              {SCHEMA_FILTER}
            ORDER  BY n.nspname, t.relname, i.relname
        """)

        # --- 3. NOT NULL columns (a weak form of integrity) ---
        nn_cols = q(conn, """
            SELECT table_schema, table_name, column_name
            FROM   information_schema.columns
            WHERE  table_schema NOT IN ('pg_catalog','information_schema')
              AND  is_nullable = 'NO'
            ORDER  BY table_schema, table_name, ordinal_position
        """)

        # --- 4. Sequences / identity columns ---
        sequences = q(conn, """
            SELECT sequence_schema, sequence_name, data_type
            FROM   information_schema.sequences
            WHERE  sequence_schema NOT IN ('pg_catalog','information_schema')
            ORDER  BY sequence_schema, sequence_name
        """)

        # --- 5. Total user table count for context ---
        tables = q(conn, """
            SELECT COUNT(*) AS n
            FROM   information_schema.tables
            WHERE  table_type = 'BASE TABLE'
              AND  table_schema NOT IN ('pg_catalog','information_schema')
        """)
        n_tables = tables[0]["n"]
    finally:
        conn.close()

    # ----------------------------------------------------------------
    # Reporting
    # ----------------------------------------------------------------
    type_counts = Counter(r["type"] for r in constraints)
    pk_tables   = {r["table"] for r in constraints if r["type"] == "PRIMARY KEY"}
    fk_count    = type_counts.get("FOREIGN KEY", 0)
    uq_count    = type_counts.get("UNIQUE", 0)
    chk_count   = type_counts.get("CHECK", 0)

    unique_idx_tables = {(r["schema"], r["table"]) for r in indexes if r["is_unique"]}
    pk_idx_tables     = {(r["schema"], r["table"]) for r in indexes if r["is_primary"]}
    total_idx         = len(indexes)
    tables_with_any_idx = len({(r["schema"], r["table"]) for r in indexes})

    nn_per_table = Counter((r["table_schema"], r["table_name"]) for r in nn_cols)
    nn_total     = len(nn_cols)
    tables_with_nn = len(nn_per_table)

    print()
    bar = "=" * 80
    print(bar); print("  CONSTRAINT INVENTORY  -", DB_CONFIG["dbname"]); print(bar)
    print(f"User tables                : {n_tables}")
    print()
    print(f"PRIMARY KEY constraints    : {type_counts.get('PRIMARY KEY', 0)}  "
          f"(covering {len(pk_tables)} tables)")
    print(f"FOREIGN KEY constraints    : {fk_count}")
    print(f"UNIQUE constraints         : {uq_count}")
    print(f"CHECK constraints          : {chk_count}")
    print()
    print(f"Indexes                    : {total_idx}  "
          f"(across {tables_with_any_idx} tables)")
    print(f"  of which UNIQUE          : {len([i for i in indexes if i['is_unique']])}  "
          f"(unique on {len(unique_idx_tables)} tables)")
    print(f"  of which PRIMARY (system): {len([i for i in indexes if i['is_primary']])}  "
          f"(primary on {len(pk_idx_tables)} tables)")
    print()
    print(f"NOT NULL columns           : {nn_total}  "
          f"(on {tables_with_nn} of {n_tables} tables)")
    print(f"Sequences                  : {len(sequences)}")
    print()

    # Per-table breakdown of unique indexes (if any) - they often serve as PKs.
    if unique_idx_tables:
        print(bar); print("  UNIQUE INDEXES PER TABLE  (top 20)"); print(bar)
        from collections import defaultdict
        bytable = defaultdict(list)
        for i in indexes:
            if i["is_unique"]:
                bytable[(i["schema"], i["table"])].append(i)
        for (s, t), items in list(bytable.items())[:20]:
            print(f"  {s}.{t}")
            for it in items:
                marker = "  [primary]" if it["is_primary"] else ""
                print(f"      {it['index_name']}{marker}")

    # Save full reports.
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUTPUT_DIR / "constraints_report.txt"
    lines = [
        bar, f"  CONSTRAINT INVENTORY - {DB_CONFIG['dbname']}", bar,
        f"User tables                : {n_tables}",
        f"PRIMARY KEY constraints    : {type_counts.get('PRIMARY KEY', 0)}",
        f"FOREIGN KEY constraints    : {fk_count}",
        f"UNIQUE constraints         : {uq_count}",
        f"CHECK constraints          : {chk_count}",
        f"Indexes total              : {total_idx}",
        f"  unique                   : {len([i for i in indexes if i['is_unique']])}",
        f"  primary (system flag)    : {len([i for i in indexes if i['is_primary']])}",
        f"NOT NULL columns           : {nn_total}",
        f"Sequences                  : {len(sequences)}",
        "",
    ]
    if constraints:
        lines += ["", "## All constraints", ""]
        for r in constraints:
            lines.append(f"  [{r['type']}] {r['schema']}.{r['table']}.{r['name']}: {r['def']}")
    if indexes:
        lines += ["", "## All indexes", ""]
        for r in indexes:
            tags = []
            if r["is_primary"]: tags.append("PRIMARY")
            if r["is_unique"]:  tags.append("UNIQUE")
            tag = (" [" + ",".join(tags) + "]") if tags else ""
            lines.append(f"  {r['schema']}.{r['table']}.{r['index_name']}{tag}: {r['def']}")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote: {out}")


if __name__ == "__main__":
    main()
