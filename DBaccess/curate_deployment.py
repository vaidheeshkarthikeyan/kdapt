"""Classify each table in schema.mdl.json as INCLUDE / SKIP for deployment.

Goals:
- Drop migration artifacts, snapshot copies, and case-duplicate noise
- Keep all FK-connected tables (any component with >= 2 tables)
- Keep business-domain reference/dim isolates even when small/empty
- Skip isolates that have neither FK edges nor a recognizable business name

Output: DBaccess/output/deployment_plan.csv with columns:
    table_name, row_count, fk_component, fk_size, decision, reason

Run via:
    python DBaccess/curate_deployment.py
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Heuristics
# ---------------------------------------------------------------------------

# Tables whose names suggest a real business entity even if they sit in
# their own FK-isolate component. Keep these.
BUSINESS_PATTERNS = [
    r"^Cust\w+",          # customer-side
    r"^Vend\w+",          # vendor-side
    r"^Sales\w+",         # sales
    r"^Purch\w+",         # purchase
    r"^Invent\w+",        # inventory
    r"^Asset\w*",         # fixed assets
    r"^ASSET\w*",         # (uppercase variants)
    r"^Bank\w+",          # bank
    r"^Ledger\w*",        # GL
    r"^LEDGER",
    r"^MainAccount",
    r"^GeneralJournal\w*",
    r"^Fiscal\w*",
    r"^Proj\w+",          # projects
    r"^Tax\w+",
    r"^Paym\w+|^PAYM",
    r"^WMS\w*|^WHS\w*",
    r"^Hcm\w+",
    r"^BOM\w*",
    r"^Prod\w+",
    r"^Dim\w+|^DIMENSION",
    r"^Loc\w+|^InventLocation|^InventSite|^WMSLocation",
    r"^Dlv\w+|^DLV",
    r"^Currency|^CURRENCY|^EXCHANGERATE",
    r"^Worker",
    r"^WorkCalendar",
    r"^Source\w*",
    r"^Budget\w+",
    r"^EcoRes\w+|^ECORES",
    r"^Dir\w+",           # party directory
    r"^DATAAREA",         # legal entities
    r"^UNITOFMEASURE",
    r"^PriceDisc",
    r"^Supp\w+|^CustVend",
    r"^PurchReq",
    r"^InventBuyer",
]

# Names that look like operational junk -- skip regardless of FK status.
JUNK_PATTERNS = [
    r"^_",                # internal/migration: _migration_exceptions
    r"\d+[A-Za-z]{3}\d+", # date snapshot: VendTransOpen30Jan26
]


def is_business(name: str) -> bool:
    return any(re.search(p, name) for p in BUSINESS_PATTERNS)


def is_junk(name: str) -> bool:
    return any(re.search(p, name) for p in JUNK_PATTERNS)


# ---------------------------------------------------------------------------

def load_fk_components(path: Path) -> tuple[dict[str, int], dict[str, int]]:
    """Returns (table_name -> component_id, component_id -> size)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    comp_of: dict[str, int] = {}
    comp_size: dict[int, int] = {}
    for idx, comp in enumerate(data.get("components", []), start=1):
        size = comp.get("size", 0)
        comp_size[idx] = size
        for full in comp.get("tables", []):
            # "AX_DB.CustTable" -> "CustTable"
            bare = full.rsplit(".", 1)[-1]
            comp_of[bare] = idx
    return comp_of, comp_size


def detect_case_duplicates(names: list[str]) -> set[str]:
    """If two table names differ only in casing, mark the lowercase one
    as a duplicate (lowercase ones are usually unintended)."""
    by_lower: dict[str, list[str]] = {}
    for n in names:
        by_lower.setdefault(n.lower(), []).append(n)
    drop: set[str] = set()
    for lower, variants in by_lower.items():
        if len(variants) <= 1:
            continue
        # Prefer the one with mixed case / first uppercase; drop pure lowercase
        variants_sorted = sorted(variants, key=lambda v: (v == v.lower(), v))
        for v in variants_sorted[1:]:
            drop.add(v)
    return drop


def main() -> int:
    root = Path("DBaccess/output")
    mdl_path = root / "schema.mdl.json"
    fk_path = root / "v2_groupings.json"
    out_path = root / "deployment_plan.csv"

    mdl = json.loads(mdl_path.read_text(encoding="utf-8"))
    models = mdl.get("models", [])
    if not models:
        print("no models in MDL", file=sys.stderr)
        return 2

    comp_of, comp_size = load_fk_components(fk_path)
    bare_names = [m.get("name", "").rsplit(".", 1)[-1] for m in models]
    case_duplicates = detect_case_duplicates(bare_names)

    rows = []
    for m in models:
        full_name = m.get("name", "")
        bare = full_name.rsplit(".", 1)[-1]
        row_count = m.get("rowCount", 0)
        comp_id = comp_of.get(bare)
        size = comp_size.get(comp_id, 1) if comp_id else 1

        decision = "INCLUDE"
        reason = ""

        if is_junk(bare):
            decision = "SKIP"
            reason = "junk pattern (migration / date snapshot)"
        elif bare in case_duplicates:
            decision = "SKIP"
            reason = "case-duplicate of another table"
        elif size >= 2:
            decision = "INCLUDE"
            reason = f"in FK component {comp_id} ({size} tables)"
        elif is_business(bare):
            decision = "INCLUDE"
            reason = (
                f"business-domain isolate ({'has rows' if row_count else 'empty but meaningful'})"
            )
        elif row_count > 0:
            decision = "INCLUDE-REVIEW"
            reason = f"isolate with {row_count} rows, no pattern match"
        else:
            decision = "SKIP"
            reason = "isolate, empty, no business-name match"

        rows.append({
            "table_name": bare,
            "row_count": row_count,
            "fk_component": comp_id if comp_id else "",
            "fk_size": size if comp_id else 1,
            "decision": decision,
            "reason": reason,
        })

    rows.sort(key=lambda r: (r["decision"], -r["fk_size"], r["table_name"]))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["table_name", "row_count", "fk_component", "fk_size", "decision", "reason"])
        w.writeheader()
        w.writerows(rows)

    # Console summary
    from collections import Counter
    summary = Counter(r["decision"] for r in rows)
    total = len(rows)
    print(f"=> classified {total} tables from {mdl_path}")
    for k in ("INCLUDE", "INCLUDE-REVIEW", "SKIP"):
        print(f"   {k:<16} {summary.get(k, 0):>3}")
    print()
    print(f"=> wrote {out_path}")
    print()
    print("Sample of each decision:")
    by_decision: dict[str, list[dict]] = {}
    for r in rows:
        by_decision.setdefault(r["decision"], []).append(r)
    for d in ("INCLUDE", "INCLUDE-REVIEW", "SKIP"):
        print(f"\n  -- {d} ({summary.get(d, 0)}) --")
        for r in by_decision.get(d, [])[:8]:
            print(f"    {r['table_name']:<30} rows={r['row_count']:<8} {r['reason']}")
        if summary.get(d, 0) > 8:
            print(f"    ... +{summary.get(d, 0) - 8} more")

    return 0


if __name__ == "__main__":
    sys.exit(main())
