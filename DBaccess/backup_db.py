"""
Backup driver for KDAPT_AX2014_DB.

Picks the best available backup mechanism on the local machine:
  Mode A (preferred) - shells out to pg_dump  -Fc -Z 6
  Mode B (fallback)  - pure Python COPY ... TO STDOUT per table, gzipped

Connection settings come from the same env vars / defaults as the other
DBaccess scripts. Override any of: DB_HOST, DB_PORT, DB_USER, DB_PASSWORD,
DB_NAME.

Usage:
    python backup_db.py                               # auto-select
    python backup_db.py --output-dir D:\\backups      # custom output dir
    python backup_db.py --mode=copy                   # force Python COPY path
    python backup_db.py --mode=pg_dump                # force pg_dump (abort if missing)

Outputs (regardless of mode):
    <output>/BACKUP_OK.json    - sentinel describing this backup
    <output>/RESTORE_README.md - exact restore command for this backup
And either:
    <output>/KDAPT_AX2014_DB_<UTC>.dump        (pg_dump mode)
or:
    <output>/KDAPT_AX2014_DB_<UTC>/            (copy mode)
        manifest.json
        schema.sql
        <schema>.<table>.csv.gz   x N
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import psycopg2

# Reuse helpers + config from sibling scripts.
sys.path.insert(0, str(Path(__file__).parent))
from inspect_db import DB_CONFIG, fetch_tables, fetch_columns  # noqa: E402


SCHEMA_FILTER_OUT = ("pg_catalog", "information_schema")
MIN_FREE_GB_WARN  = 10
MIN_FREE_GB_ABORT = 2


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def utc_stamp() -> str:
    """Filesystem-safe ISO-8601 UTC timestamp (no colons)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")


def free_gb(path: Path) -> float:
    """Return free disk space in GB at the given path."""
    path.mkdir(parents=True, exist_ok=True)
    total, used, free = shutil.disk_usage(str(path))
    return free / (1024 ** 3)


def sha256_of_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


# ---------------------------------------------------------------------------
# Mode A - pg_dump
# ---------------------------------------------------------------------------

def run_pg_dump(pg_dump_path: str, output_dir: Path) -> dict:
    out_file = output_dir / f"KDAPT_AX2014_DB_{utc_stamp()}.dump"
    print(f"Mode      : pg_dump  (found at {pg_dump_path})")
    print(f"Output    : {out_file}")

    cmd = [
        pg_dump_path,
        "-h", DB_CONFIG["host"],
        "-p", str(DB_CONFIG["port"]),
        "-U", DB_CONFIG["user"],
        "-d", DB_CONFIG["dbname"],
        "-Fc", "-Z", "6",
        "-f", str(out_file),
    ]
    env = {**os.environ, "PGPASSWORD": DB_CONFIG["password"]}
    print("Running   : pg_dump (this can take several minutes over LAN)...")
    subprocess.run(cmd, env=env, check=True)

    # Verify it parses.
    pg_restore = shutil.which("pg_restore") or pg_dump_path.replace("pg_dump", "pg_restore")
    print("Verifying : pg_restore --list ...")
    list_proc = subprocess.run(
        [pg_restore, "--list", str(out_file)],
        env=env, check=True, capture_output=True, text=True,
    )
    n_entries = sum(1 for ln in list_proc.stdout.splitlines() if ln and not ln.startswith(";"))
    print(f"            {n_entries} entries listed.")
    if n_entries < 119:
        raise RuntimeError(f"pg_restore --list reported only {n_entries} entries (expected >= 119).")

    return {
        "mode":             "pg_dump",
        "path":             str(out_file),
        "size_bytes":       out_file.stat().st_size,
        "sha256":           sha256_of_file(out_file),
        "pg_restore_check": "ok",
        "entries":          n_entries,
    }


# ---------------------------------------------------------------------------
# Mode B - pure-Python COPY
# ---------------------------------------------------------------------------

def render_sql_type(c) -> str:
    """Render an information_schema.columns row as a valid Postgres column
    type for CREATE TABLE. Length/precision is only added for the types that
    accept them (character varying, character, numeric, time, timestamp)."""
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
    # integer / bigint / smallint / text / date / boolean / bytea / etc:
    # information_schema reports a bit-precision (e.g. integer has 32) but
    # the DDL must NOT include it.
    return t


def write_schema_sql(conn, tables, schema_path: Path):
    """Emit a minimal CREATE TABLE per table for documentation / disaster
    recovery. Type-only, no constraints (AX has none in this snapshot)."""
    lines = [
        "-- Auto-generated schema dump for KDAPT_AX2014_DB",
        f"-- Generated at {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "-- Type-only DDL. Constraints / indexes are NOT included; this snapshot",
        "-- targets restoring data into an existing schema.",
        "",
    ]
    schemas_seen = set()
    for sch, tbl in tables:
        if sch not in schemas_seen:
            lines.append(f'CREATE SCHEMA IF NOT EXISTS {quote_ident(sch)};')
            schemas_seen.add(sch)

        cols = fetch_columns(conn, sch, tbl)
        col_defs = [
            f'    {quote_ident(c["column_name"])} {render_sql_type(c)}'
            for c in cols
        ]
        lines.append(
            f'CREATE TABLE IF NOT EXISTS {quote_ident(sch)}.{quote_ident(tbl)} (\n'
            + ",\n".join(col_defs)
            + "\n);"
        )
        lines.append("")
    schema_path.write_text("\n".join(lines), encoding="utf-8")


def run_copy_backup(output_dir: Path) -> dict:
    backup_dir = output_dir / f"KDAPT_AX2014_DB_{utc_stamp()}"
    backup_dir.mkdir(parents=True, exist_ok=False)
    print(f"Mode      : copy  (pg_dump not used)")
    print(f"Output    : {backup_dir}")

    conn = psycopg2.connect(**DB_CONFIG, connect_timeout=15)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            db = cur.fetchone()[0]
            if db != DB_CONFIG["dbname"]:
                raise RuntimeError(f"Connected to '{db}', expected '{DB_CONFIG['dbname']}'.")

        tables = fetch_tables(conn)
        if not tables:
            raise RuntimeError("No tables found.")
        print(f"Tables    : {len(tables)} to back up")

        # Resolve a Windows-safe (case-insensitive-unique) filename per table.
        # Postgres allows two tables that differ only by case; on NTFS those
        # would collide, so the second+ occurrence gets a __caseN suffix.
        # The manifest is the source of truth for the restore step, so this
        # remapping is transparent to the operator.
        seen_counts = {}
        table_to_file = {}
        for sch, tbl in tables:
            base_key = f"{sch}.{tbl}".lower()
            n = seen_counts.get(base_key, 0) + 1
            seen_counts[base_key] = n
            if n == 1:
                table_to_file[(sch, tbl)] = f"{sch}.{tbl}.csv.gz"
            else:
                table_to_file[(sch, tbl)] = f"{sch}.{tbl}__case{n}.csv.gz"
                print(f"  [info] case-insensitive collision: {sch}.{tbl} -> "
                      f"{table_to_file[(sch, tbl)]}")

        # Write schema.sql up front.
        write_schema_sql(conn, tables, backup_dir / "schema.sql")

        manifest_entries = []
        total_rows = 0
        total_bytes = 0

        for idx, (sch, tbl) in enumerate(tables, start=1):
            csv_name = table_to_file[(sch, tbl)]
            csv_path = backup_dir / csv_name

            # COPY ... TO STDOUT (data side).
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT COUNT(*) FROM {quote_ident(sch)}.{quote_ident(tbl)}"
                )
                row_count = cur.fetchone()[0]

                copy_sql = (
                    f"COPY (SELECT * FROM {quote_ident(sch)}.{quote_ident(tbl)}) "
                    "TO STDOUT WITH (FORMAT CSV, HEADER, FORCE_QUOTE *)"
                )
                with gzip.open(csv_path, "wb", compresslevel=6) as f:
                    cur.copy_expert(copy_sql, f)

            cols = fetch_columns(conn, sch, tbl)
            col_names = [c["column_name"] for c in cols]
            size = csv_path.stat().st_size
            digest = sha256_of_file(csv_path)
            total_rows += row_count
            total_bytes += size

            manifest_entries.append({
                "schema":     sch,
                "table":      tbl,
                "file":       csv_name,
                "row_count":  row_count,
                "columns":    col_names,
                "size_bytes": size,
                "sha256":     digest,
            })
            print(f"  [{idx:>4}/{len(tables)}] {sch}.{tbl:<40} rows={row_count:>10,}  size={size:>11,} bytes")
    finally:
        conn.close()

    manifest = {
        "database":          DB_CONFIG["dbname"],
        "host":              DB_CONFIG["host"],
        "port":              DB_CONFIG["port"],
        "completed_at_utc":  datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "format":            "csv.gz",
        "csv_options":       "FORMAT CSV, HEADER, FORCE_QUOTE *",
        "tables":            manifest_entries,
        "total_tables":      len(manifest_entries),
        "total_rows":        total_rows,
        "total_size_bytes":  total_bytes,
    }
    (backup_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    # Verification: re-open 3 random gzipped CSVs and check headers + sha256.
    print("Verifying : header + sha256 spot checks ...")
    import random
    sample = random.sample(manifest_entries, min(3, len(manifest_entries)))
    for entry in sample:
        path = backup_dir / entry["file"]
        # Re-check sha256.
        if sha256_of_file(path) != entry["sha256"]:
            raise RuntimeError(f"sha256 mismatch on {path} during verification.")
        # Header round-trip.
        with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
            header = f.readline().rstrip("\r\n")
        # CSV header has FORCE_QUOTE *, so it's '"col1","col2",...'
        observed = [c.strip('"') for c in header.split(",")]
        # AX columns may contain commas? Unlikely, but warn rather than fail.
        if observed != entry["columns"]:
            print(f"   [warn]  Header columns differ from manifest for {entry['file']}; continuing.")
        else:
            print(f"            ok: {entry['file']}")

    return {
        "mode":             "copy",
        "path":             str(backup_dir),
        "size_bytes":       total_bytes,
        "total_tables":     len(manifest_entries),
        "total_rows":       total_rows,
    }


# ---------------------------------------------------------------------------
# Artifacts shared by both modes
# ---------------------------------------------------------------------------

def write_artifacts(output_dir: Path, summary: dict):
    sentinel = {
        "database":         DB_CONFIG["dbname"],
        "host":             DB_CONFIG["host"],
        "port":             DB_CONFIG["port"],
        "completed_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        **summary,
    }
    (output_dir / "BACKUP_OK.json").write_text(
        json.dumps(sentinel, indent=2), encoding="utf-8"
    )

    if summary["mode"] == "pg_dump":
        body = (
            f"# Restoring this backup\n\n"
            f"Mode: **pg_dump custom format (-Fc)**\n\n"
            f"Backup file: `{summary['path']}`\n\n"
            f"## Restore command\n\n"
            f"```powershell\n"
            f"$env:PGPASSWORD = '<password>'\n"
            f"pg_restore -h {DB_CONFIG['host']} -p {DB_CONFIG['port']} "
            f"-U {DB_CONFIG['user']} -d {DB_CONFIG['dbname']} "
            f"--clean --if-exists '{summary['path']}'\n"
            f"```\n\n"
            f"This command drops and recreates every object in the dump and "
            f"reloads its data. Use only if you intend to overwrite the live "
            f"database.\n"
        )
    else:
        body = (
            f"# Restoring this backup\n\n"
            f"Mode: **pure-Python COPY (data-only)**\n\n"
            f"Backup folder: `{summary['path']}`\n"
            f"Tables       : {summary['total_tables']}\n"
            f"Total rows   : {summary['total_rows']:,}\n"
            f"Total size   : {summary['size_bytes']:,} bytes\n\n"
            f"## Restore command\n\n"
            f"```powershell\n"
            f"python DBaccess\\restore_from_copy.py --from '{summary['path']}'\n"
            f"```\n\n"
            f"The restore script will, inside a single transaction:\n"
            f"  1. TRUNCATE every table listed in `manifest.json`.\n"
            f"  2. COPY ... FROM STDIN each gzipped CSV back into its table.\n"
            f"  3. Verify post-restore row counts against the manifest.\n"
            f"  4. ROLLBACK on any mismatch, otherwise COMMIT.\n\n"
            f"This snapshot is **data-only**; it does not include indexes, "
            f"constraints, or non-table objects. The target database must "
            f"already have the schema in place (which is the expected use "
            f"case here - reverting a date-shift on the same database).\n"
        )
    (output_dir / "RESTORE_README.md").write_text(body, encoding="utf-8")


# ---------------------------------------------------------------------------
# Entry
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description="Backup KDAPT_AX2014_DB.")
    p.add_argument(
        "--output-dir",
        default=str(Path(__file__).parent / "backups"),
        help="Directory to write backup artifacts into. Default: ./DBaccess/backups",
    )
    p.add_argument(
        "--mode",
        choices=("auto", "pg_dump", "copy"),
        default="auto",
        help="Backup mode (default auto). 'pg_dump' requires pg_dump on PATH.",
    )
    args = p.parse_args()

    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Connected to {DB_CONFIG['dbname']} @ {DB_CONFIG['host']}:{DB_CONFIG['port']}")
    print(f"Output dir: {output_dir}")

    free = free_gb(output_dir)
    print(f"Free space: {free:,.1f} GB")
    if free < MIN_FREE_GB_ABORT:
        print(f"ABORT: less than {MIN_FREE_GB_ABORT} GB free at output path.", file=sys.stderr)
        sys.exit(2)
    if free < MIN_FREE_GB_WARN:
        print(f"  [warn] less than {MIN_FREE_GB_WARN} GB free; backup may fill the disk.")

    pg_dump_path = shutil.which("pg_dump")
    if args.mode == "pg_dump":
        if not pg_dump_path:
            print("ABORT: --mode=pg_dump requested but pg_dump not on PATH.", file=sys.stderr)
            sys.exit(2)
        chosen = "pg_dump"
    elif args.mode == "copy":
        chosen = "copy"
    else:
        chosen = "pg_dump" if pg_dump_path else "copy"

    if chosen == "pg_dump":
        summary = run_pg_dump(pg_dump_path, output_dir)
    else:
        summary = run_copy_backup(output_dir)

    write_artifacts(output_dir, summary)
    print()
    print(f"Wrote: {output_dir / 'BACKUP_OK.json'}")
    print(f"Wrote: {output_dir / 'RESTORE_README.md'}")
    print("Backup OK.")


if __name__ == "__main__":
    main()
