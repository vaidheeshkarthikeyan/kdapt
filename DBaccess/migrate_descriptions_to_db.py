"""Move auto-generated table descriptions from `data/auto_descriptions.json`
into wren-ui's SQLite DB so they live in the canonical model catalog.

Why: descriptions in the side-car are great for re-indexing, but they
don't survive model edits in wren-ui, and new tables added via the UI
won't get them. Once in `model.properties`, descriptions are part of
the persisted model and flow naturally into every subsequent MDL
deploy.

This script is a one-shot migration -- run it after a fresh round of
description generation. Going forward, descriptions added through
wren-ui's edit UI just overwrite the JSON field in place.

Process:
  1. Stop wren-ui (releases SQLite locks)
  2. docker cp the DB out to a working copy
  3. For each `model` row in project N: merge description into properties JSON
  4. (Optional) Same for `model_column` rows when column descriptions exist
  5. docker cp the modified DB back in
  6. Start wren-ui

Usage:
    python DBaccess/migrate_descriptions_to_db.py --project-id 7 \\
        --descriptions data/auto_descriptions.json \\
        [--column-descriptions data/auto_column_descriptions.json] \\
        [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

CONTAINER = "axmodel-wren-ui-1"
CONTAINER_DB = "/app/data/db.sqlite3"
WORKING_COPY = Path("c:/tmp/wrenui_migrate.sqlite3")


def run(cmd: list[str], check: bool = True) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if check and res.returncode != 0:
        print(f"command failed: {' '.join(cmd)}\nstderr: {res.stderr}", file=sys.stderr)
        sys.exit(res.returncode)
    return res.stdout.strip()


def normalize_table_key(stored_name: str) -> list[str]:
    """source_table_name in wren-ui is dotted (e.g. AX_DB.CustTable). The
    side-car JSON may use underscore-flat (AX_DB_CustTable). Try both."""
    return [
        stored_name,
        stored_name.replace(".", "_"),
        stored_name.split(".")[-1],
    ]


def merge_properties(existing: str | None, desc: str) -> str:
    try:
        props = json.loads(existing) if existing else {}
        if not isinstance(props, dict):
            props = {"original": props}
    except Exception:
        props = {}
    props["description"] = desc
    return json.dumps(props, ensure_ascii=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project-id", type=int, required=True)
    p.add_argument("--descriptions", default="data/auto_descriptions.json")
    p.add_argument("--column-descriptions", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--container", default=CONTAINER)
    p.add_argument(
        "--no-restart",
        action="store_true",
        help="Skip stopping/starting the container (assumes you've stopped it already)",
    )
    args = p.parse_args()

    desc_path = Path(args.descriptions)
    if not desc_path.exists():
        print(f"descriptions file not found: {desc_path}", file=sys.stderr)
        return 2
    descriptions: dict[str, str] = json.loads(desc_path.read_text(encoding="utf-8"))
    print(f"=> loaded {len(descriptions)} table descriptions from {desc_path}")

    column_descs: dict[str, dict[str, str]] = {}
    if args.column_descriptions:
        col_path = Path(args.column_descriptions)
        if col_path.exists():
            column_descs = json.loads(col_path.read_text(encoding="utf-8"))
            n_cols = sum(len(v) for v in column_descs.values())
            print(f"=> loaded {n_cols} column descriptions across {len(column_descs)} tables from {col_path}")
        else:
            print(f"warn: column-descriptions file not found: {col_path}", file=sys.stderr)

    if not args.no_restart:
        print(f"=> stopping {args.container}")
        run(["docker", "stop", args.container])

    try:
        print(f"=> copying DB out: {args.container}:{CONTAINER_DB} -> {WORKING_COPY}")
        WORKING_COPY.parent.mkdir(parents=True, exist_ok=True)
        if WORKING_COPY.exists():
            WORKING_COPY.unlink()
        run(["docker", "cp", f"{args.container}:{CONTAINER_DB}", str(WORKING_COPY)])

        con = sqlite3.connect(str(WORKING_COPY))
        con.row_factory = sqlite3.Row

        # ----- Table descriptions -----
        model_rows = con.execute(
            "SELECT id, source_table_name, properties FROM model WHERE project_id=?",
            (args.project_id,),
        ).fetchall()
        print(f"=> found {len(model_rows)} model rows for project_id={args.project_id}")

        updated_tables = 0
        missed_tables = []
        for r in model_rows:
            desc = None
            for key in normalize_table_key(r["source_table_name"]):
                if key in descriptions:
                    desc = descriptions[key]
                    break
            if not desc:
                missed_tables.append(r["source_table_name"])
                continue
            new_props = merge_properties(r["properties"], desc)
            if not args.dry_run:
                con.execute(
                    "UPDATE model SET properties=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (new_props, r["id"]),
                )
            updated_tables += 1

        print(f"=> tables: updated {updated_tables}/{len(model_rows)}")
        if missed_tables:
            print(f"   missed (no description in side-car): {', '.join(missed_tables[:10])}{' ...' if len(missed_tables) > 10 else ''}")

        # ----- Column descriptions -----
        updated_columns = 0
        if column_descs:
            for r in model_rows:
                # Match by any normalized key
                table_col_map = None
                for key in normalize_table_key(r["source_table_name"]):
                    if key in column_descs:
                        table_col_map = column_descs[key]
                        break
                if not table_col_map:
                    continue
                col_rows = con.execute(
                    "SELECT id, source_column_name, properties FROM model_column WHERE model_id=?",
                    (r["id"],),
                ).fetchall()
                for c in col_rows:
                    cdesc = table_col_map.get(c["source_column_name"])
                    if not cdesc:
                        # try case-insensitive
                        for k, v in table_col_map.items():
                            if k.lower() == c["source_column_name"].lower():
                                cdesc = v
                                break
                    if not cdesc:
                        continue
                    new_cprops = merge_properties(c["properties"], cdesc)
                    if not args.dry_run:
                        con.execute(
                            "UPDATE model_column SET properties=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                            (new_cprops, c["id"]),
                        )
                    updated_columns += 1
            print(f"=> columns: updated {updated_columns}")

        if args.dry_run:
            print("=> DRY RUN: no changes committed")
        else:
            con.commit()
            print("=> committed changes")
        con.close()

        if not args.dry_run:
            print(f"=> copying DB back into container")
            run(["docker", "cp", str(WORKING_COPY), f"{args.container}:{CONTAINER_DB}"])

    finally:
        if not args.no_restart:
            print(f"=> starting {args.container}")
            run(["docker", "start", args.container])
            # tiny wait so caller can immediately deploy if they want
            time.sleep(3)

    print()
    print("=> done. Trigger a deploy in wren-ui (or POST to /api/graphql) for")
    print("   the descriptions to flow into wren-ai-service's Qdrant index.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
