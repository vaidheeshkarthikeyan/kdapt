"""
Restore a copy-mode backup produced by DBaccess/backup_db.py.

For each table in the manifest, this script:
  1. TRUNCATE TABLE ... RESTART IDENTITY CASCADE
  2. COPY ... FROM STDIN  WITH (FORMAT CSV, HEADER)
  3. Verifies post-restore COUNT(*) against the manifest.
The whole batch runs inside a single transaction; on any mismatch the
transaction is ROLLED BACK and no rows are touched.

Connection settings come from the same env vars / defaults as the other
DBaccess scripts.

Usage:
    python restore_from_copy.py --from <backup folder>

Example:
    python restore_from_copy.py --from D:\\backups\\KDAPT_AX2014_DB_2026-05-09T16-22-14Z
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

import psycopg2

sys.path.insert(0, str(Path(__file__).parent))
from inspect_db import DB_CONFIG  # noqa: E402


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def main():
    p = argparse.ArgumentParser(description="Restore a copy-mode backup.")
    p.add_argument("--from", dest="src", required=True,
                   help="Path to the backup folder containing manifest.json.")
    p.add_argument("--yes", action="store_true",
                   help="Skip the interactive YES prompt.")
    args = p.parse_args()

    src = Path(args.src).resolve()
    manifest_path = src / "manifest.json"
    if not manifest_path.exists():
        print(f"ABORT: manifest.json not found at {manifest_path}", file=sys.stderr)
        sys.exit(2)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("database") != DB_CONFIG["dbname"]:
        print(f"ABORT: manifest is for database '{manifest.get('database')}', "
              f"target is '{DB_CONFIG['dbname']}'.", file=sys.stderr)
        sys.exit(2)

    print(f"Restoring from : {src}")
    print(f"Target DB      : {DB_CONFIG['dbname']} @ {DB_CONFIG['host']}:{DB_CONFIG['port']}")
    print(f"Tables         : {manifest['total_tables']}")
    print(f"Total rows     : {manifest['total_rows']:,}")
    print()
    print("This will TRUNCATE every table listed in the manifest before reloading data.")
    if not args.yes:
        ans = input("Type YES to proceed: ").strip()
        if ans != "YES":
            print("Aborted."); sys.exit(1)

    conn = psycopg2.connect(**DB_CONFIG, connect_timeout=15)
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            db = cur.fetchone()[0]
            if db != DB_CONFIG["dbname"]:
                raise RuntimeError(f"Connected to '{db}', expected '{DB_CONFIG['dbname']}'.")

            for idx, entry in enumerate(manifest["tables"], start=1):
                sch, tbl = entry["schema"], entry["table"]
                csv_path = src / entry["file"]
                if not csv_path.exists():
                    raise RuntimeError(f"Missing CSV file: {csv_path}")

                qual = f'{quote_ident(sch)}.{quote_ident(tbl)}'
                cur.execute(f'TRUNCATE TABLE {qual} RESTART IDENTITY CASCADE;')

                with gzip.open(csv_path, "rb") as f:
                    cur.copy_expert(
                        f'COPY {qual} FROM STDIN WITH (FORMAT CSV, HEADER)',
                        f,
                    )

                cur.execute(f'SELECT COUNT(*) FROM {qual}')
                got = cur.fetchone()[0]
                if got != entry["row_count"]:
                    raise RuntimeError(
                        f"Row-count mismatch on {sch}.{tbl}: "
                        f"manifest={entry['row_count']}, restored={got}"
                    )
                print(f"  [{idx:>4}/{manifest['total_tables']}] {sch}.{tbl:<40} "
                      f"rows={got:>10,}")

        conn.commit()
        print()
        print("Restore OK. Transaction committed.")
    except Exception as exc:
        conn.rollback()
        print()
        print(f"ABORT: {exc}", file=sys.stderr)
        print("Transaction rolled back. Database unchanged.", file=sys.stderr)
        sys.exit(1)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
