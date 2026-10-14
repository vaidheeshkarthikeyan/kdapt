import argparse
import json
from pathlib import Path
from typing import List, Tuple

from main import load_config, connect
import oracledb


def _read_sqls(json_path: Path) -> List[str]:
    data = json.loads(json_path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "sql" in data:
        if isinstance(data["sql"], list):
            return [str(s).strip() for s in data["sql"] if str(s).strip()]
        return [str(data["sql"]).strip()] if str(data["sql"]).strip() else []
    if isinstance(data, list):
        return [str(s).strip() for s in data if str(s).strip()]
    return []


def _strip_trailing_semicolon(s: str) -> str:
    t = s.strip()
    while t.endswith(";"):
        t = t[:-1].rstrip()
    return t


def _format_table(cols: List[str], rows: List[Tuple]) -> str:
    str_rows = [["" if v is None else str(v) for v in r] for r in rows]
    widths = [len(c) for c in cols]
    for r in str_rows:
        for i, v in enumerate(r):
            if i < len(widths):
                widths[i] = max(widths[i], len(v))
            else:
                widths.append(len(v))
    header = " | ".join(c.ljust(widths[i]) for i, c in enumerate(cols))
    sep = "-+-".join("-" * w for w in widths)
    lines = [header, sep]
    for r in str_rows:
        lines.append(" | ".join((r[i] if i < len(r) else "").ljust(widths[i]) for i in range(len(widths))))
    return "\n".join(lines)


def run(file_path: str) -> int:
    cfg = load_config()
    sql_file = Path(file_path)
    if not sql_file.exists():
        print(f"SQL file not found: {sql_file}")
        return 2
    sqls = _read_sqls(sql_file)
    if not sqls:
        print("No SQL statements found in file.")
        return 3

    conn: oracledb.Connection = None
    try:
        conn = connect(cfg)
        for idx, raw_sql in enumerate(sqls, 1):
            sql = _strip_trailing_semicolon(raw_sql)
            print("=" * 80)
            print(f"Statement {idx}:")
            print(sql)
            try:
                with conn.cursor() as cur:
                    cur.execute(sql)
                    if cur.description:
                        cols = [d[0] for d in cur.description]
                        rows = cur.fetchall()
                        if rows:
                            print(_format_table(cols, rows))
                        else:
                            print("(no rows)")
                    else:
                        print(f"OK. Rows affected: {cur.rowcount}")
            except Exception as e:
                print(f"Error: {e}")
    finally:
        if conn:
            conn.close()
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", "-f", default="sql.json")
    args = parser.parse_args()
    raise SystemExit(run(args.file))
