"""Filter ax2014_v1.toml's required_tables to only tables actually deployed
in Qdrant for project 7. Writes the filtered set in place and appends a
note describing what was dropped.

The "ideal" pre-filter required_tables can always be recovered from git
history; this is just to give the eval a sensible ceiling against the
actually-deployable schema.
"""

from __future__ import annotations

import json
from pathlib import Path

DEPLOYED = set(json.loads(
    '["AssetTable","BOMTable","BankTransType","CustGroup","CustInvoiceJour",'
    '"CustInvoiceTrans","CustPackingSlipJour","CustPackingSlipTrans",'
    '"CustPaymModeTable","CustTable","CustTrans","HcmWorker",'
    '"InventDimCombination","InventJournalTable","InventJournalTrans",'
    '"InventSum","InventTable","InventTrans","LedgerJournalTable",'
    '"LedgerJournalTrans","PAYMTERM","ProdTable","ProjFundingSource",'
    '"ProjTable","PurchLine","PurchTable","SalesLine","SalesQuotationTable",'
    '"SalesTable","TaxGroupHeading","TaxItemGroupHeading","VendBankAccount",'
    '"VendGroup","VendInvoiceJour","VendInvoiceTrans","VendPackingSlipJour",'
    '"VendPackingSlipTrans","VendPaymModeTable","VendTable","WMSOrderTrans",'
    '"WMSPickingRoute","WMSShipment","WorkCalendarTable"]'
))


def filter_required_in_place(toml_path: Path) -> None:
    text = toml_path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=False)

    out_lines: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("required_tables") and "[" in line and "]" in line:
            # Parse the inline TOML array of strings
            lhs, rhs = line.split("=", 1)
            arr_text = rhs.strip()
            # Remove brackets and split
            inside = arr_text.strip()
            if inside.startswith("[") and inside.endswith("]"):
                inside = inside[1:-1]
            parts = [p.strip().strip('"').strip("'") for p in inside.split(",") if p.strip()]
            kept = [p for p in parts if p in DEPLOYED]
            dropped = [p for p in parts if p not in DEPLOYED]
            arr_repr = "[" + ", ".join(f'"{p}"' for p in kept) + "]"
            new_line = f"{lhs}= {arr_repr}"
            out_lines.append(new_line)
            if dropped:
                # Insert an inline comment on the next line is tricky; instead
                # just print to stdout what changed.
                print(f"  trimmed required_tables: kept {len(kept)} / dropped {len(dropped)} -> {', '.join(dropped)}")
            i += 1
            continue
        out_lines.append(line)
        i += 1

    new_text = "\n".join(out_lines)
    if not new_text.endswith("\n"):
        new_text += "\n"
    toml_path.write_text(new_text, encoding="utf-8")
    print(f"=> wrote {toml_path}")


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    target = here / "ax2014_v1.toml"
    print(f"=> filtering {target} to deployable required_tables ({len(DEPLOYED)} tables in deployment)")
    filter_required_in_place(target)
