"""Distill `relationships_draft.json` into a slim adjacency map for the
wren-ai-service retrieval pipeline (Batch 3b: FK-graph expansion).

The source file contains 1000+ candidate edges discovered via SAME_NAME
column matching + overlap statistics; not all are real FK relationships.
We filter to high-confidence + overlap-ratio threshold, then write a map
keyed by the *deployed* table name (schema_table joined with underscore)
to the list of neighbor deployed names.

Usage:
    python DBaccess/generate_fk_adjacency.py \\
        --src DBaccess/output/relationships_draft.json \\
        --out data/fk_adjacency.json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--src", default="DBaccess/output/relationships_draft.json")
    p.add_argument("--out", default="data/fk_adjacency.json")
    p.add_argument(
        "--min-confidence",
        choices=["any", "medium", "high"],
        default="high",
        help="Edge filter: only include relationships at this confidence or higher",
    )
    p.add_argument(
        "--min-overlap-ratio",
        type=float,
        default=0.3,
        help=(
            "Edge filter: drop edges where overlap/n_referrer is below this. "
            "Removes weak SAME_NAME coincidences."
        ),
    )
    p.add_argument(
        "--no-self-loops",
        action="store_true",
        default=True,
        help="Exclude self-edges (table linking to itself).",
    )
    args = p.parse_args()

    src = Path(args.src)
    if not src.exists():
        print(f"source not found: {src}", file=sys.stderr)
        return 2

    data = json.loads(src.read_text(encoding="utf-8"))
    rels = data.get("relationships", [])
    print(f"=> loaded {len(rels)} candidate edges from {src}")

    conf_order = {"high": 3, "medium": 2, "low": 1, "any": 0}
    min_conf_level = conf_order[args.min_confidence]

    kept = 0
    dropped_conf = 0
    dropped_overlap = 0
    dropped_self = 0
    adj: dict[str, set[str]] = defaultdict(set)

    for r in rels:
        conf = (r.get("confidence") or "").lower()
        if conf_order.get(conf, 0) < min_conf_level:
            dropped_conf += 1
            continue

        n_referrer = r.get("n_referrer") or 0
        overlap = r.get("overlap") or 0
        if n_referrer > 0:
            ratio = overlap / n_referrer
            if ratio < args.min_overlap_ratio:
                dropped_overlap += 1
                continue

        ref_schema = r.get("referrer_schema") or ""
        ref_table = r.get("referrer_table") or ""
        own_schema = r.get("owner_schema") or ""
        own_table = r.get("owner_table") or ""
        if not (ref_table and own_table):
            continue

        a = f"{ref_schema}_{ref_table}" if ref_schema else ref_table
        b = f"{own_schema}_{own_table}" if own_schema else own_table

        if args.no_self_loops and a == b:
            dropped_self += 1
            continue

        # Undirected: a -> b and b -> a, since for retrieval the direction
        # doesn't matter -- we just want "tables likely joined to this one"
        adj[a].add(b)
        adj[b].add(a)
        kept += 1

    print(
        f"=> kept {kept} edges  (dropped: {dropped_conf} on confidence, "
        f"{dropped_overlap} on overlap-ratio, {dropped_self} self-loops)"
    )

    # Serialize: sorted neighbors per table, for deterministic output
    out_obj = {k: sorted(v) for k, v in sorted(adj.items())}
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out_obj, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"=> wrote adjacency for {len(out_obj)} tables to {out_path}")

    # A few sample entries to eyeball
    print()
    print("Sample neighborhoods (first 5):")
    for k in list(out_obj.keys())[:5]:
        nbrs = out_obj[k]
        head = ", ".join(nbrs[:8])
        tail = f"  (+{len(nbrs) - 8} more)" if len(nbrs) > 8 else ""
        print(f"  {k}  ->  {head}{tail}")

    # And the cases we care about for the eval
    print()
    print("Eval-relevant neighborhoods:")
    for target in ["AX_DB_VendTrans", "AX_DB_VendTransOpen", "AX_DB_CustTransOpen", "AX_DB_CustSettlement", "AX_DB_AssetBook", "AX_DB_BankAccountTable"]:
        nbrs = out_obj.get(target, [])
        head = ", ".join(nbrs[:8])
        tail = f"  (+{len(nbrs) - 8} more)" if len(nbrs) > 8 else ""
        print(f"  {target}  ->  {head}{tail if nbrs else '(none)'}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
