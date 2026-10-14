"""
group_tables_v2.py - propose logical groupings of AX_DB tables based on the
actual FK graph in KDAPT_AX2014_DB_v2.

Reads:
  pg_constraint in KDAPT_AX2014_DB_v2  (live FK graph)

Writes:
  output/v2_groupings.txt   (human-readable, with proposed query domains)
  output/v2_groupings.json  (machine-readable)

Three views:
  A. Connected components from the live FK graph (what's actually joinable
     in the database right now).
  B. Proposed query domains - functional analytics groupings I recommend
     for MDL modelling, with a short description of the question patterns
     each domain answers.
  C. AX-module breakdown by naming convention (per-module table list).

Usage:
    python group_tables_v2.py
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict, Counter
from pathlib import Path

import psycopg2

sys.path.insert(0, str(Path(__file__).parent))
from inspect_db import DB_CONFIG  # noqa: E402
from group_tables import PREFIX_MAP, assign_module, UnionFind, bare_table  # noqa: E402

OUTPUT_DIR = Path(__file__).parent / "output"
TARGET_DB  = "KDAPT_AX2014_DB_v2"


# Curated query domains. Each is a functional analytics view: which AX
# tables work together to answer a class of business questions. Tables are
# referenced by short name (no schema). Tables can appear in multiple
# domains - that's expected (CustTable participates in sales, AR, and
# customer-360 questions).
PROPOSED_DOMAINS = [
    {
        "name": "Sales Order Performance",
        "what": "How are we selling? What's our pipeline, fulfillment, "
                "and product mix? Top customers, top items, win rate.",
        "core": ["SalesTable", "SalesLine"],
        "supporting": ["CustTable", "CustGroup", "InventTable", "InventDim",
                       "InventLocation", "InventSite",
                       "TaxGroupHeading", "TaxItemGroupHeading",
                       "DLVMODE", "DlvTerm", "PAYMTERM", "CURRENCY",
                       "PriceDiscGroup", "WorkCalendarTable"],
    },
    {
        "name": "Order Fulfillment & Logistics",
        "what": "Sales order -> packing slip -> shipment chain. Late "
                "deliveries, picking efficiency, warehouse activity.",
        "core": ["SalesTable", "SalesLine", "CustPackingSlipJour",
                 "CustPackingSlipTrans"],
        "supporting": ["CustTable", "InventTable", "InventDim",
                       "InventLocation", "WMSOrderTrans", "WMSPickingRoute",
                       "WMSShipment", "WMSLocation"],
    },
    {
        "name": "Customer Invoicing & AR",
        "what": "Receivables. Customer invoices, settlements, open AR, "
                "DSO. Joins from invoice header through to journal entries.",
        "core": ["CustInvoiceJour", "CustInvoiceTrans", "CustTrans",
                 "CustTransOpen", "CustSettlement"],
        "supporting": ["CustTable", "CustGroup", "CustPaymModeTable",
                       "PAYMTERM", "PaymSched", "CURRENCY",
                       "TaxGroupHeading", "TaxItemGroupHeading",
                       "LedgerJournalTrans"],
    },
    {
        "name": "Procurement & Vendor Management",
        "what": "Purchase orders, vendor performance, spend by category. "
                "From PO line to receipt to invoice.",
        "core": ["PurchTable", "PurchLine", "VendPackingSlipJour",
                 "VendPackingSlipTrans", "VendInvoiceJour", "VendInvoiceTrans"],
        "supporting": ["VendTable", "VendGroup", "InventTable", "InventDim",
                       "InventLocation", "TaxGroupHeading",
                       "TaxItemGroupHeading", "VendPaymModeTable",
                       "PAYMTERM"],
    },
    {
        "name": "Vendor Payables & Cash-out",
        "what": "Payables. Vendor invoice -> open trans -> payment -> "
                "settlement. Aging, payment runs, cash-out forecasting.",
        "core": ["VendInvoiceJour", "VendInvoiceTrans", "VendTrans",
                 "VendTransOpen", "VendSettlement"],
        "supporting": ["VendTable", "VendGroup", "VendPaymModeTable",
                       "VendBankAccount", "BankAccountTable",
                       "BankAccountTrans", "BankChequePaymTrans",
                       "BankGroup", "PAYMTERM", "CURRENCY"],
    },
    {
        "name": "General Ledger & Posting",
        "what": "Journal-entry-level analytics. Account-by-account drill-in. "
                "Posting profile, period close, reconciliations.",
        "core": ["LedgerJournalTable", "LedgerJournalTrans",
                 "LedgerJournalName", "MainAccount", "MainAccountCategory"],
        "supporting": ["AssetLedger", "TaxGroupHeading", "TaxItemGroupHeading",
                       "DimensionAttributeSet",
                       "DimensionAttributeValueCombination",
                       "FiscalCalendarPeriod", "FiscalCalendarYear",
                       "GeneralJournalEntry", "LedgerEntryJournal", "LEDGER"],
    },
    {
        "name": "Banking & Cash Operations",
        "what": "Bank account balances, cheque runs, cash transactions, "
                "bank statements.",
        "core": ["BankAccountTable", "BankAccountTrans",
                 "BankChequePaymTrans"],
        "supporting": ["BankGroup", "BankTransType", "VendBankAccount",
                       "CURRENCY"],
    },
    {
        "name": "Inventory & Stock Movement",
        "what": "Stock-on-hand, transactions, valuation, item movement "
                "history. Journals for adjustments, transfers, counts.",
        "core": ["InventTable", "InventTrans", "InventSum",
                 "InventJournalTable", "InventJournalTrans"],
        "supporting": ["InventDim", "InventDimCombination", "InventLocation",
                       "InventSite", "WMSLocation",
                       "Inventory_Avg_Monthly_Consumption",  # custom view
                       "EcoResProduct", "EcoResProductCategory"],
    },
    {
        "name": "Production & BOM",
        "what": "Production orders, BOM expansion, manufacturing schedule.",
        "core": ["ProdTable", "BOMTable"],
        "supporting": ["InventTable", "InventDim", "InventLocation"],
    },
    {
        "name": "Fixed Assets",
        "what": "Asset register, depreciation, asset transactions and "
                "ledger postings.",
        "core": ["AssetBook", "AssetBookTable", "AssetDepBook", "AssetTrans",
                 "AssetLedger"],
        "supporting": ["HcmWorker"],
    },
    {
        "name": "Projects & Cost Tracking",
        "what": "Project profitability, project costs, funding sources, "
                "project invoicing.",
        "core": ["ProjTable", "ProjCostTrans", "ProjInvoiceTable",
                 "ProjFundingSource", "ProjCategory"],
        "supporting": ["CustTable", "HcmWorker"],
    },
    {
        "name": "Budgeting",
        "what": "Budget vs actuals, budget transactions and lines.",
        "core": ["BudgetTransactionHeader", "BudgetTransactionLine",
                 "BudgetModel"],
        "supporting": ["MainAccount", "DimensionAttributeValueCombination"],
    },
    {
        "name": "Customer 360",
        "what": "All known facts about a customer: master, address, group, "
                "transactions, invoices, payments, projects, sales history.",
        "core": ["CustTable"],
        "supporting": ["CustGroup", "CustTrans", "CustTransOpen",
                       "CustInvoiceJour", "CustInvoiceTrans",
                       "CustPackingSlipJour", "CustSettlement",
                       "SalesTable", "SalesLine",
                       "ProjTable", "ProjFundingSource",
                       "DirPartyView", "DirAddressBookPartyAllView",
                       "WorkCalendarTable", "TaxGroupHeading"],
    },
    {
        "name": "Vendor 360",
        "what": "All known facts about a vendor: master, group, transactions, "
                "invoices, payments, banking details.",
        "core": ["VendTable"],
        "supporting": ["VendGroup", "VendTrans", "VendTransOpen",
                       "VendInvoiceJour", "VendInvoiceTrans",
                       "VendPackingSlipJour", "VendSettlement",
                       "VendPaymModeTable", "VendBankAccount",
                       "PurchTable", "PurchLine",
                       "DirPartyView", "DirAddressBookPartyAllView",
                       "Vendor_Growth_View"],
    },
]


# ---------------------------------------------------------------------------
# DB introspection
# ---------------------------------------------------------------------------

def fetch_fk_graph(conn):
    """Return list of edges (referrer_qualified, owner_qualified)."""
    sql = """
        SELECT n_r.nspname || '.' || c_r.relname AS referrer,
               n_o.nspname || '.' || c_o.relname AS owner
        FROM   pg_constraint con
        JOIN   pg_class c_r ON c_r.oid = con.conrelid
        JOIN   pg_namespace n_r ON n_r.oid = c_r.relnamespace
        JOIN   pg_class c_o ON c_o.oid = con.confrelid
        JOIN   pg_namespace n_o ON n_o.oid = c_o.relnamespace
        WHERE  con.contype = 'f'
          AND  n_r.nspname NOT IN ('pg_catalog','information_schema')
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return [(r, o) for r, o in cur.fetchall()]


def fetch_all_tables(conn):
    sql = """
        SELECT table_schema, table_name
        FROM   information_schema.tables
        WHERE  table_type IN ('BASE TABLE', 'VIEW')
          AND  table_schema NOT IN ('pg_catalog','information_schema')
        ORDER  BY table_schema, table_name
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return [f"{s}.{t}" for s, t in cur.fetchall()]


# ---------------------------------------------------------------------------
# Graph helpers
# ---------------------------------------------------------------------------

def connected_components(nodes, edges):
    uf = UnionFind(nodes)
    for a, b in edges:
        if a in uf.parent and b in uf.parent:
            uf.union(a, b)
    groups = defaultdict(set)
    for n in nodes:
        groups[uf.find(n)].add(n)
    return sorted(groups.values(), key=len, reverse=True)


def degrees(edges):
    deg = Counter()
    seen_pairs = set()
    for a, b in edges:
        pair = tuple(sorted((a, b)))
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        deg[a] += 1
        deg[b] += 1
    return deg


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def render(nodes, edges, components, deg, isolates):
    bar = "=" * 100
    sub = "-" * 100
    out = [bar, f"  TABLE GROUPINGS - {TARGET_DB}", bar]
    out.append(f"Source       : live FK graph in {TARGET_DB}")
    out.append(f"Tables total : {len(nodes)}")
    out.append(f"Edges (FKs)  : {len(edges)}  (unique pairs: "
               f"{len({tuple(sorted(e)) for e in edges})})")
    out.append(f"Isolates     : {len(isolates)}")
    out.append("")

    # ---- VIEW A: actual connected components ----
    out += [sub, "VIEW A. CONNECTED COMPONENTS in the FK graph", sub]
    multi = [c for c in components if len(c) >= 2]
    out.append(f"Components with >= 2 tables: {len(multi)}")
    for i, comp in enumerate(multi, start=1):
        hub = max(comp, key=lambda t: deg.get(t, 0))
        by_module = defaultdict(list)
        for t in comp:
            by_module[assign_module(bare_table(t))].append(t)
        out.append("")
        out.append(f"-- Component {i}: {len(comp)} tables  --  "
                   f"hub: {bare_table(hub)} (degree {deg.get(hub, 0)})")
        for module in sorted(by_module.keys()):
            tabs = sorted(bare_table(t) for t in by_module[module])
            line = f"   [{module}]   "
            for t in tabs:
                if len(line) + len(t) + 2 > 96:
                    out.append(line.rstrip(", "))
                    line = "   "
                line += t + ", "
            if line.strip(", ").strip():
                out.append(line.rstrip(", "))

    # ---- VIEW B: PROPOSED query domains ----
    bare_present = {bare_table(n) for n in nodes}
    out += ["", sub, "VIEW B. PROPOSED QUERY DOMAINS  (recommended for MDL)", sub]
    for d in PROPOSED_DOMAINS:
        present_core = [t for t in d["core"] if t in bare_present]
        missing_core = [t for t in d["core"] if t not in bare_present]
        present_supp = [t for t in d["supporting"] if t in bare_present]
        out.append("")
        out.append(f"## {d['name']}")
        out.append(f"   Use case     : {d['what']}")
        out.append(f"   Core tables  : {', '.join(present_core)}")
        if missing_core:
            out.append(f"   Missing core : {', '.join(missing_core)}  (not in DB)")
        out.append(f"   Supporting   : {', '.join(present_supp)}")

    # ---- VIEW C: AX modules ----
    out += ["", sub, "VIEW C. AX MODULE BREAKDOWN  (every table by naming convention)", sub]
    by_module = defaultdict(list)
    for n in nodes:
        by_module[assign_module(bare_table(n))].append(n)
    for module in sorted(by_module.keys()):
        tabs = sorted(by_module[module])
        out.append(f"\n[{module}]   ({len(tabs)} table{'s' if len(tabs)!=1 else ''})")
        for t in tabs:
            d = deg.get(t, 0)
            mark = "" if d > 0 else "  *isolated*"
            out.append(f"   {bare_table(t):<40}  degree={d}{mark}")

    return "\n".join(out) + "\n"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    cfg = {**DB_CONFIG, "dbname": TARGET_DB}
    conn = psycopg2.connect(**cfg, connect_timeout=15)
    try:
        nodes = fetch_all_tables(conn)
        edges_dir = fetch_fk_graph(conn)
    finally:
        conn.close()

    edges = [(min(a, b), max(a, b)) for a, b in edges_dir if a != b]
    edges = list(set(edges))

    deg = degrees(edges)
    comps = connected_components(nodes, edges)
    isolates = sorted(n for n in nodes if deg.get(n, 0) == 0)

    txt = render(nodes, edges, comps, deg, isolates)
    txt_path = OUTPUT_DIR / "v2_groupings.txt"
    txt_path.write_text(txt, encoding="utf-8")

    bare_present = {bare_table(n) for n in nodes}
    json_path = OUTPUT_DIR / "v2_groupings.json"
    json_path.write_text(json.dumps({
        "target_db": TARGET_DB,
        "n_tables": len(nodes),
        "n_fk_edges": len(edges),
        "n_isolates": len(isolates),
        "components": [
            {"size": len(c),
             "hub":  max(c, key=lambda t: deg.get(t, 0)),
             "tables": sorted(c)}
            for c in comps
        ],
        "isolates": isolates,
        "proposed_domains": [
            {"name": d["name"],
             "what": d["what"],
             "core_present":     [t for t in d["core"] if t in bare_present],
             "core_missing":     [t for t in d["core"] if t not in bare_present],
             "supporting_present": [t for t in d["supporting"] if t in bare_present],
             "supporting_missing": [t for t in d["supporting"] if t not in bare_present]}
            for d in PROPOSED_DOMAINS
        ],
    }, indent=2, default=str), encoding="utf-8")

    multi = [c for c in comps if len(c) >= 2]
    print(f"Tables total       : {len(nodes)}")
    print(f"Unique FK edges    : {len(edges)}")
    print(f"Connected groups   : {len(multi)}  (>=2) + {len(isolates)} singletons")
    print(f"Largest component  : {len(multi[0]) if multi else 0} tables")
    print(f"Proposed domains   : {len(PROPOSED_DOMAINS)}")
    print(f"Wrote: {txt_path}")
    print(f"Wrote: {json_path}")


if __name__ == "__main__":
    main()
