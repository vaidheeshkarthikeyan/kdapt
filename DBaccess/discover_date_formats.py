"""Auto-discover string-date formats for VARCHAR columns whose names look
date-related, by sampling actual values via wren-ui's previewSql GraphQL
mutation (which executes against the live data source on our behalf, so
we never see DB credentials).

For each candidate column the script:
  1. Reads sample values (up to N non-null) via previewSql
  2. Pattern-matches them against common date formats
  3. Picks the dominant format and emits a format hint to append to the
     existing column description

Output: enriches data/auto_column_descriptions.json in place, appending a
sentence like:
   " Stored as 'M/D/YYYY' format -- parse with TO_DATE(col, 'FMMM/FMDD/YYYY')."

Run via:
    python DBaccess/discover_date_formats.py \\
        --project-id 7 \\
        --mdl DBaccess/output/schema.mdl.json \\
        --column-descriptions data/auto_column_descriptions.json \\
        --wren-ui-url http://localhost:3000
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

try:
    import requests
except ImportError:
    print("requests required. pip install requests", file=sys.stderr)
    sys.exit(1)


# Names that should be treated as date/time candidates (case-insensitive).
DATE_NAME_RE = re.compile(
    r"(DATE|DATETIME|TIMESTAMP|^DT[A-Z_]*$|TIME$|[_A-Z]TIME[_A-Z])",
    re.IGNORECASE,
)
# Types that hold strings, where parsing is required.
VARCHAR_TYPES = {"VARCHAR", "TEXT", "CHARACTER VARYING", "CHAR", "STRING"}


# Ordered list of (regex, format) -- most-specific first so anchored
# datetime-with-time matches before a date-only regex.
_FORMAT_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:?\d{2}|Z)?$"), "YYYY-MM-DD HH24:MI:SS"),
    (re.compile(r"^\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}$"), "YYYY/MM/DD HH24:MI:SS"),
    (re.compile(r"^\d{1,2}/\d{1,2}/\d{4} \d{1,2}:\d{2}:\d{2} [AP]M$"), "FMMM/FMDD/YYYY FMHH12:MI:SS AM"),
    (re.compile(r"^\d{1,2}/\d{1,2}/\d{4} \d{1,2}:\d{2}:\d{2}$"), "FMMM/FMDD/YYYY FMHH24:MI:SS"),
    (re.compile(r"^\d{8}$"), "YYYYMMDD"),
    (re.compile(r"^\d{4}-\d{2}-\d{2}$"), "YYYY-MM-DD"),
    (re.compile(r"^\d{4}/\d{2}/\d{2}$"), "YYYY/MM/DD"),
    (re.compile(r"^\d{4}\.\d{2}\.\d{2}$"), "YYYY.MM.DD"),
    (re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$"), "FMMM/FMDD/YYYY"),
    (re.compile(r"^\d{1,2}-\d{1,2}-\d{4}$"), "FMMM-FMDD-YYYY"),
    (re.compile(r"^\d{1,2}\.\d{1,2}\.\d{4}$"), "FMDD.FMMM.YYYY"),  # European DD.MM.YYYY (ambiguous!)
    (re.compile(r"^\d{6}$"), "YYMMDD"),
]


def infer_format(values: list) -> tuple[str | None, list[str]]:
    """Returns (best_format_string_or_None, raw_samples_kept). Picks the
    format that the majority of non-empty samples match. Returns None if
    no pattern matched or all samples were empty/null."""
    samples = []
    counts: dict[str, int] = defaultdict(int)
    for v in values:
        if v is None:
            continue
        s = str(v).strip()
        if not s:
            continue
        samples.append(s)
        for pat, fmt in _FORMAT_PATTERNS:
            if pat.match(s):
                counts[fmt] += 1
                break
    if not counts:
        return None, samples
    best = max(counts.items(), key=lambda kv: kv[1])[0]
    return best, samples


def humanize(fmt: str) -> str:
    """Return a short human-readable name for a format string."""
    return {
        "YYYYMMDD": "YYYYMMDD (8-digit, no separators)",
        "YYYY-MM-DD": "YYYY-MM-DD (ISO date)",
        "YYYY/MM/DD": "YYYY/MM/DD",
        "YYYY.MM.DD": "YYYY.MM.DD",
        "FMMM/FMDD/YYYY": "M/D/YYYY (US slash, variable-width)",
        "FMMM-FMDD-YYYY": "M-D-YYYY (US dash, variable-width)",
        "FMDD.FMMM.YYYY": "DD.MM.YYYY (European)",
        "YYYY-MM-DD HH24:MI:SS": "YYYY-MM-DD HH:MM:SS (ISO timestamp)",
        "YYYY/MM/DD HH24:MI:SS": "YYYY/MM/DD HH:MM:SS",
        "FMMM/FMDD/YYYY FMHH24:MI:SS": "M/D/YYYY H:MM:SS",
        "FMMM/FMDD/YYYY FMHH12:MI:SS AM": "M/D/YYYY H:MM:SS AM/PM",
        "YYMMDD": "YYMMDD (6-digit, no separators)",
    }.get(fmt, fmt)


def preview_sql(wren_ui_url: str, project_id: int, sql: str, timeout: int = 30) -> dict:
    """Run SQL via wren-ui's previewSql GraphQL mutation. wren-ui handles
    credentials and forwards to ibis-server. Returns the result dict or
    {'error': '...'} on failure."""
    body = {
        "query": "mutation PreviewSql($data: PreviewSQLDataInput) { previewSql(data: $data) }",
        "variables": {"data": {"sql": sql, "projectId": str(project_id)}},
    }
    try:
        r = requests.post(
            f"{wren_ui_url}/api/graphql",
            json=body,
            timeout=timeout,
            headers={"X-Model-Set-Id": str(project_id)},
        )
    except Exception as e:
        return {"error": f"HTTP error: {e!r}"}
    if r.status_code >= 400:
        return {"error": f"HTTP {r.status_code}: {r.text[:300]}"}
    try:
        j = r.json()
    except Exception:
        return {"error": f"non-JSON response: {r.text[:300]}"}
    if "errors" in j and j["errors"]:
        return {"error": "; ".join(str(e.get("message", e)) for e in j["errors"])[:400]}
    return j.get("data", {}).get("previewSql") or {"error": "no previewSql in response"}


def candidate_columns(mdl: dict) -> dict[str, list[tuple[str, str]]]:
    """Returns {table_name: [(column_name, column_type), ...]} of date-like VARCHAR columns."""
    result: dict[str, list[tuple[str, str]]] = {}
    for m in mdl.get("models", []):
        full = m.get("name") or ""
        if not full:
            continue
        deployed = full.replace(".", "_")
        cols = []
        for c in m.get("columns") or []:
            name = c.get("name") or ""
            ctype = (c.get("type") or "").upper()
            if not name or not ctype:
                continue
            is_varchar = ("VARCHAR" in ctype) or ("CHAR" in ctype) or ("TEXT" in ctype) or ctype == "STRING"
            if not is_varchar:
                continue
            if not DATE_NAME_RE.search(name):
                continue
            cols.append((name, ctype))
        if cols:
            result[deployed] = cols
    return result


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project-id", type=int, required=True)
    p.add_argument("--mdl", default="DBaccess/output/schema.mdl.json")
    p.add_argument("--column-descriptions", default="data/auto_column_descriptions.json")
    p.add_argument("--wren-ui-url", default="http://localhost:3000")
    p.add_argument("--sample-limit", type=int, default=12)
    p.add_argument("--out-report", default="data/date_format_report.json")
    p.add_argument("--dry-run", action="store_true", help="Don't modify column-descriptions file")
    args = p.parse_args()

    mdl = json.loads(Path(args.mdl).read_text(encoding="utf-8"))
    cand = candidate_columns(mdl)
    total_cols = sum(len(v) for v in cand.values())
    print(f"=> identified {total_cols} VARCHAR date-like columns across {len(cand)} tables")
    if not cand:
        return 0

    # Load existing column descriptions to merge into
    desc_path = Path(args.column_descriptions)
    descriptions: dict[str, dict[str, str]] = {}
    if desc_path.exists():
        descriptions = json.loads(desc_path.read_text(encoding="utf-8"))
        print(f"=> loaded {sum(len(v) for v in descriptions.values())} existing col descriptions")

    report: dict[str, dict] = {}
    completed = 0
    for deployed_table, cols in cand.items():
        # Build a single SELECT that pulls all date-like columns at once
        # with NULL-filtering so we get useful samples.
        # The wren-engine MDL exposes the model as the underscored deployed
        # name and resolves it back to the physical schema.table.
        col_list = ", ".join(f'"{c}"' for c, _ in cols)
        # Use a UNION trick to pull a few non-null per column. Simpler: just
        # get distinct value per column from same table with limit.
        sql = (
            f'SELECT {col_list} FROM "{deployed_table}" '
            f"WHERE " + " OR ".join(f'"{c}" IS NOT NULL' for c, _ in cols) +
            f" LIMIT {args.sample_limit}"
        )
        print(f"\n--- {deployed_table} ({len(cols)} date-like cols) ---")
        res = preview_sql(args.wren_ui_url, args.project_id, sql)
        if "error" in res:
            print(f"  ! preview failed: {res['error'][:200]}")
            report[deployed_table] = {"error": res["error"]}
            continue

        # wren-ui previewSql returns:
        #   columns: [{"name": "COL", "type": "string"}, ...]
        #   data:    [[v_col1, v_col2, ...], ...]
        rows = res.get("data") or []
        col_meta = res.get("columns") or []
        col_names_from_response = [
            (c.get("name") if isinstance(c, dict) else c) for c in col_meta
        ]
        idx_map = {n: i for i, n in enumerate(col_names_from_response) if isinstance(n, str)}
        col_values: dict[str, list] = {c: [] for c, _ in cols}
        if rows and isinstance(rows[0], dict):
            for row in rows:
                for c, _ in cols:
                    col_values[c].append(row.get(c))
        elif rows and idx_map:
            for row in rows:
                if not isinstance(row, list):
                    continue
                for c, _ in cols:
                    i = idx_map.get(c)
                    if i is not None and i < len(row):
                        col_values[c].append(row[i])
        elif not rows:
            # All date columns are NULL for this table -- nothing to sample.
            print(f"  (no non-null samples; skipping)")
            report[deployed_table] = {"note": "all-null date columns"}
            continue
        else:
            print(f"  ! could not parse response shape; raw keys: {list(res.keys())}")
            report[deployed_table] = {"error": "unrecognized response shape", "raw_keys": list(res.keys())}
            continue

        table_report: dict[str, dict] = {}
        for c, ctype in cols:
            vals = col_values.get(c, [])
            fmt, samples = infer_format(vals)
            entry = {
                "type": ctype,
                "samples": samples[:5],
                "detected_format": fmt,
            }
            if fmt:
                human = humanize(fmt)
                print(f"  {c:<28} type={ctype:<22} fmt={fmt:<28} samples={samples[:3]}")
                # Enrich the existing description
                existing = (descriptions.get(deployed_table) or {}).get(c, "").rstrip(".")
                addition = f" Stored as {human} -- parse with TO_DATE(col, '{fmt}') when full date is needed, or SUBSTR for year-only."
                if existing:
                    new_desc = f"{existing}.{addition}".strip()
                else:
                    new_desc = addition.strip()
                descriptions.setdefault(deployed_table, {})[c] = new_desc
                entry["new_description"] = new_desc
            else:
                print(f"  {c:<28} type={ctype:<22} fmt=NONE       samples={samples[:3]}")
            table_report[c] = entry

        report[deployed_table] = table_report
        completed += 1

    print(f"\n=> processed {completed}/{len(cand)} tables")

    # Write report (always)
    Path(args.out_report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_report).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"=> wrote diagnostic report: {args.out_report}")

    if not args.dry_run:
        desc_path.parent.mkdir(parents=True, exist_ok=True)
        desc_path.write_text(json.dumps(descriptions, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"=> updated column descriptions: {desc_path}")
    else:
        print(f"=> dry-run: no changes to {desc_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
