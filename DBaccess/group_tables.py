"""
group_tables.py - cluster AX_DB tables into logical groupings.

Reads:
  output/relationships_draft.json   (verified joins)
  output/schema.mdl.json            (full base-table list, for isolates)

Emits:
  output/table_groupings.txt        (human-readable)
  output/table_groupings.json       (machine-readable)

Two complementary views:

  VIEW A - AX modules (by naming convention)
      Tables grouped by their AX-canonical prefix (Cust*, Vend*, Sales*,
      Invent*, Ledger*, Asset*, Prod*, Proj*, Budget*, Hcm*, EcoRes*, ...).
      Intuitive for analysts who already know AX. Annotates each module
      with cross-module edges so you can see how modules link.

  VIEW B - Connected components (by graph reachability)
      The actual transitive-closure groups computed from the data:
      "if you start at table T and walk verified joins, which tables
      can you reach?" This is the ground truth and useful for spotting
      whether the naming heuristic over- or under-fragmented something.

Plus a list of isolated tables (no verified joins to anything).

Usage:
    python group_tables.py
    python group_tables.py --min-confidence high      # default
    python group_tables.py --min-confidence medium
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict, Counter
from pathlib import Path

OUTPUT_DIR = Path(__file__).parent / "output"


# AX naming-convention prefix map. Order matters: the matcher picks the
# LONGEST matching prefix per table, so "CustInvoiceJour" lands in "Customer
# Invoicing" rather than the broader "Customer".
PREFIX_MAP = [
    ("CUSTINVOICE",      "Customer / Invoicing"),
    ("CUSTPACKINGSLIP",  "Customer / Packing Slip"),
    ("CUSTPAYM",         "Customer / Payment"),
    ("CUSTSETTLEMENT",   "Customer / Settlement"),
    ("CUSTTRANS",        "Customer / Trans"),
    ("CUSTTABLE",        "Customer / Master"),
    ("CUSTGROUP",        "Customer / Group"),
    ("CUSTVENDITEMGROUP","Customer-Vendor Item Group"),
    ("CUST",             "Customer / Other"),

    ("VENDINVOICE",      "Vendor / Invoicing"),
    ("VENDPACKINGSLIP",  "Vendor / Packing Slip"),
    ("VENDPAYM",         "Vendor / Payment"),
    ("VENDSETTLEMENT",   "Vendor / Settlement"),
    ("VENDTRANS",        "Vendor / Trans"),
    ("VENDTABLE",        "Vendor / Master"),
    ("VENDGROUP",        "Vendor / Group"),
    ("VENDBANK",         "Vendor / Bank"),
    ("VEND",             "Vendor / Other"),
    ("VENDOR_",          "Vendor / Custom Views"),

    ("SALESQUOTATION",   "Sales / Quotation"),
    ("SALESLINE",        "Sales / Order"),
    ("SALESTABLE",       "Sales / Order"),
    ("SALES",            "Sales / Other"),

    ("PURCHREQ",         "Purchase / Requisition"),
    ("PURCHLINE",        "Purchase / Order"),
    ("PURCHTABLE",       "Purchase / Order"),
    ("PURCH",            "Purchase / Other"),

    ("INVENTSITE",       "Inventory / Site"),
    ("INVENTLOCATION",   "Inventory / Location"),
    ("INVENTSUM",        "Inventory / Summary"),
    ("INVENTDIM",        "Inventory / Dimensions"),
    ("INVENTJOURNAL",    "Inventory / Journals"),
    ("INVENTBUYER",      "Inventory / Buyer"),
    ("INVENTTRANS",      "Inventory / Trans"),
    ("INVENTTABLE",      "Inventory / Item Master"),
    ("INVENT",           "Inventory / Other"),

    ("LEDGERJOURNAL",    "Ledger / Journals"),
    ("LEDGERENTRY",      "Ledger / Entry"),
    ("LEDGERCHART",      "Ledger / Chart of Accounts"),
    ("LEDGER",           "Ledger / Other"),
    ("GENERALJOURNAL",   "Ledger / GL Entries"),
    ("MAINACCOUNT",      "Ledger / Chart of Accounts"),

    ("ASSETBOOK",        "Fixed Assets / Books"),
    ("ASSETLEDGER",      "Fixed Assets / Ledger"),
    ("ASSETTRANS",       "Fixed Assets / Trans"),
    ("ASSETTABLE",       "Fixed Assets / Master"),
    ("ASSETDEP",         "Fixed Assets / Depreciation"),
    ("ASSETLOC",         "Fixed Assets / Location"),
    ("ASSETMAJOR",       "Fixed Assets / Major Type"),
    ("ASSETPROPERTY",    "Fixed Assets / Property Group"),
    ("ASSETCONDITION",   "Fixed Assets / Condition"),
    ("ASSETGROUP",       "Fixed Assets / Group"),
    ("ASSET",            "Fixed Assets / Other"),

    ("PRODTABLE",        "Production / Order"),
    ("PROD",             "Production / Other"),
    ("BOMTABLE",         "BOM"),
    ("BOM",              "BOM"),

    ("PROJINVOICE",      "Projects / Invoicing"),
    ("PROJCOST",         "Projects / Costs"),
    ("PROJFUNDING",      "Projects / Funding"),
    ("PROJCATEGORY",     "Projects / Category"),
    ("PROJTABLE",        "Projects / Master"),
    ("PROJ",             "Projects / Other"),

    ("BUDGETTRANSACTION","Budget / Transactions"),
    ("BUDGETMODEL",      "Budget / Model"),
    ("BUDGETSOURCE",     "Budget / Source"),
    ("BUDGET",           "Budget / Other"),

    ("BANKACCOUNTTRANS", "Bank / Account Trans"),
    ("BANKACCOUNT",      "Bank / Accounts"),
    ("BANKCHEQUE",       "Bank / Cheque"),
    ("BANKGROUP",        "Bank / Group"),
    ("BANKTRANS",        "Bank / Trans Type"),
    ("BANK",             "Bank / Other"),

    ("HCMWORKER",        "HR / Workers"),
    ("HCM",              "HR / Other"),

    ("ECORESPRODUCTATTR","Product / Attribute Values"),
    ("ECORESPRODUCT",    "Product / Master"),
    ("ECORESCATEGORY",   "Product / Category"),
    ("ECORESATTRIBUTE",  "Product / Attribute Master"),
    ("ECORES",           "Product / Other"),

    ("TAXGROUP",         "Tax / Group"),
    ("TAXITEMGROUP",     "Tax / Item Group"),
    ("TAX",              "Tax / Other"),

    ("WMSORDER",         "Warehouse / Orders"),
    ("WMSPICKING",       "Warehouse / Picking"),
    ("WMSSHIPMENT",      "Warehouse / Shipment"),
    ("WMSLOCATION",      "Warehouse / Location"),
    ("WMS",              "Warehouse / Other"),
    ("WHS",              "Warehouse / Status"),

    ("FISCALCALENDARPERIOD",  "Fiscal Calendar / Periods"),
    ("FISCALCALENDARYEAR",    "Fiscal Calendar / Years"),
    ("FISCALCALENDAR",        "Fiscal Calendar"),

    ("DIMENSIONATTRIBUTE","Dimensions"),
    ("DIMENSION",         "Dimensions"),

    ("DLVMODE",          "Delivery / Mode"),
    ("DLVTERM",          "Delivery / Term"),

    ("SOURCEDOCUMENTHEADER","Source Documents / Header"),
    ("SOURCEDOCUMENTLINE",  "Source Documents / Line"),
    ("SOURCE",              "Source Documents"),

    ("DIRADDRESS",       "Party Directory / Addresses"),
    ("DIRPARTY",         "Party Directory"),
    ("DIR",              "Party Directory"),

    ("LOGISTICS",        "Logistics"),

    ("PRICEDISC",        "Pricing"),
    ("PRICE",            "Pricing"),

    ("SUPPITEM",         "Supplemental Item Group"),
    ("SUPP",             "Supplemental"),

    ("UNITOFMEASURE",    "Units of Measure"),
    ("UNIT",             "Units of Measure"),

    ("CURRENCY",         "Currency"),
    ("EXCHANGERATE",     "Exchange Rate"),

    ("PAYMSCHED",        "Payment Schedule"),
    ("PAYMTERM",         "Payment Terms"),

    ("WORKCALENDAR",     "Work Calendar"),

    ("DATAAREA",         "Legal Entities / Companies"),
]


def assign_module(table_name: str) -> str:
    upper = table_name.upper()
    for prefix, label in sorted(PREFIX_MAP, key=lambda p: -len(p[0])):
        if upper.startswith(prefix):
            return label
    return "Uncategorised"


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_relationships(min_confidence: str):
    """Return list of (a, b) tuples - canonicalised so a < b."""
    path = OUTPUT_DIR / "relationships_draft.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    rank = {"high": 0, "medium": 1, "low": 2, "none": 3}
    cutoff = rank[min_confidence]
    edges = []
    edge_meta = []
    for r in data["relationships"]:
        if rank.get(r["confidence"], 4) > cutoff:
            continue
        a = f"{r['referrer_schema']}.{r['referrer_table']}"
        b = f"{r['owner_schema']}.{r['owner_table']}"
        if a == b:
            continue
        edges.append((min(a, b), max(a, b)))
        edge_meta.append({
            "referrer": a, "owner": b,
            "ref_col": r.get("ref_col") or r.get("column"),
            "own_col": r.get("own_col") or r.get("column"),
            "confidence": r["confidence"],
            "rule": r.get("rule", "SAME_NAME"),
        })
    return edges, edge_meta


def load_all_base_tables():
    """All base tables from schema.mdl.json - so we know about isolates."""
    path = OUTPUT_DIR / "schema.mdl.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return {f"{m['tableReference']['schema']}.{m['tableReference']['table']}"
            for m in data["models"]}


# ---------------------------------------------------------------------------
# Graph
# ---------------------------------------------------------------------------

class UnionFind:
    def __init__(self, items):
        self.parent = {x: x for x in items}

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[ra] = rb


def connected_components(nodes, edges):
    uf = UnionFind(nodes)
    for a, b in edges:
        uf.union(a, b)
    groups = defaultdict(set)
    for n in nodes:
        groups[uf.find(n)].add(n)
    return sorted(groups.values(), key=len, reverse=True)


def degrees(edges):
    deg = Counter()
    seen = set()
    for a, b in edges:
        if (a, b) in seen:
            continue
        seen.add((a, b))
        deg[a] += 1
        deg[b] += 1
    return deg


def bare_table(qual: str) -> str:
    return qual.split(".", 1)[1] if "." in qual else qual


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def render_text(modules, components, isolates, deg, n_total, n_with_edges,
                n_edges, min_confidence):
    bar = "=" * 100
    sub = "-" * 100
    out = [bar, "  TABLE GROUPINGS - KDAPT_AX2014_DB", bar]
    out.append(f"Min confidence used : {min_confidence}")
    out.append(f"Tables total        : {n_total}")
    out.append(f"  with relationships: {n_with_edges}")
    out.append(f"  isolated          : {len(isolates)}")
    out.append(f"Edges (unique pairs): {n_edges}")
    out.append("")

    # ---- VIEW A: AX modules ----
    out += [sub, "VIEW A: AX MODULES  (grouped by naming convention)", sub]
    for module in sorted(modules.keys()):
        tabs = sorted(modules[module])
        out.append(f"\n[{module}]   ({len(tabs)} table{'s' if len(tabs)!=1 else ''})")
        for t in tabs:
            d = deg.get(t, 0)
            mark = "" if d > 0 else "  *isolated*"
            out.append(f"    {bare_table(t):<40}  degree={d}{mark}")

    # ---- VIEW B: Connected components ----
    out += ["", sub, "VIEW B: CONNECTED COMPONENTS  (transitive reachability)", sub]
    multi = [c for c in components if len(c) >= 2]
    out.append(f"\nComponents with >= 2 tables: {len(multi)}")
    for i, comp in enumerate(multi, start=1):
        # Hub = highest-degree node in this component.
        hub = max(comp, key=lambda t: deg.get(t, 0))
        # Sub-group by AX module so the analyst sees structure.
        by_module = defaultdict(list)
        for t in comp:
            by_module[assign_module(bare_table(t))].append(t)
        out.append("")
        out.append(f"-- Component {i}: {len(comp)} tables -- "
                   f"hub: {bare_table(hub)} (degree {deg.get(hub,0)})")
        for module in sorted(by_module.keys()):
            tabs = sorted(by_module[module])
            out.append(f"   [{module}]")
            # one line, comma-separated, wrapped
            line = "      "
            for t in tabs:
                add = bare_table(t)
                if len(line) + len(add) + 2 > 96:
                    out.append(line.rstrip(", "))
                    line = "      "
                line += add + ", "
            if line.strip(", ").strip():
                out.append(line.rstrip(", "))

    # ---- Isolates ----
    out += ["", sub, "ISOLATED TABLES  (no verified joins to anything)", sub]
    if isolates:
        out.append("")
        for module in sorted({assign_module(bare_table(t)) for t in isolates}):
            tabs = sorted(t for t in isolates
                          if assign_module(bare_table(t)) == module)
            out.append(f"  [{module}]")
            for t in tabs:
                out.append(f"      {bare_table(t)}")
    else:
        out.append("(none)")

    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description="Cluster AX_DB tables.")
    p.add_argument("--min-confidence", choices=["high", "medium", "low"],
                   default="high")
    args = p.parse_args()

    edges, _meta = load_relationships(args.min_confidence)
    base_tables  = load_all_base_tables()
    edge_tables  = {x for e in edges for x in e}
    all_nodes    = base_tables | edge_tables   # include views the discoverer found
    n_total      = len(all_nodes)

    # Dedupe edges (we treat them as undirected; the canonical-pair tuple already does this).
    unique_edges = sorted(set(edges))
    deg          = degrees(unique_edges)
    components   = connected_components(all_nodes, unique_edges)
    isolates     = sorted(t for t in all_nodes if deg.get(t, 0) == 0)

    # Group all tables by AX module label.
    modules = defaultdict(set)
    for t in all_nodes:
        modules[assign_module(bare_table(t))].add(t)

    txt = render_text(modules, components, isolates, deg,
                      n_total=n_total,
                      n_with_edges=n_total - len(isolates),
                      n_edges=len(unique_edges),
                      min_confidence=args.min_confidence)
    txt_path = OUTPUT_DIR / "table_groupings.txt"
    txt_path.write_text(txt, encoding="utf-8")

    # JSON output: machine-readable.
    json_path = OUTPUT_DIR / "table_groupings.json"
    json_path.write_text(json.dumps({
        "min_confidence":     args.min_confidence,
        "n_tables_total":     n_total,
        "n_tables_with_edges":n_total - len(isolates),
        "n_edges_unique":     len(unique_edges),
        "modules": {
            mod: sorted(tabs) for mod, tabs in modules.items()
        },
        "components": [
            {
                "size": len(c),
                "hub":  max(c, key=lambda t: deg.get(t, 0)),
                "tables": sorted(c),
            }
            for c in components
        ],
        "isolates": isolates,
    }, indent=2), encoding="utf-8")

    # Console summary.
    multi_components = [c for c in components if len(c) >= 2]
    print(f"Tables total       : {n_total}")
    print(f"  with edges       : {n_total - len(isolates)}")
    print(f"  isolated         : {len(isolates)}")
    print(f"Unique edges       : {len(unique_edges)}")
    print(f"AX modules         : {len(modules)}")
    print(f"Connected groups   : {len(multi_components)} (>=2 tables) "
          f"+ {len(isolates)} singletons")
    if multi_components:
        biggest = multi_components[0]
        hub = max(biggest, key=lambda t: deg.get(t, 0))
        print(f"Largest component  : {len(biggest)} tables, hub = {bare_table(hub)}")
    print(f"Wrote: {txt_path}")
    print(f"Wrote: {json_path}")


if __name__ == "__main__":
    main()
