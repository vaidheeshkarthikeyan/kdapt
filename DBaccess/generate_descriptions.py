"""Generate concise business descriptions for tables in an MDL.

Used when the source MDL has empty `properties.description` for most tables
(common with reverse-engineered schemas like Dynamics AX). The output is a
side-car JSON keyed by the deployed (underscore-flattened) model name; the
wren-ai-service indexer falls back to this file when the MDL itself has no
description.

Usage:
    python DBaccess/generate_descriptions.py \\
        --mdl DBaccess/output/schema.mdl.json \\
        --out data/auto_descriptions.json

The output path defaults to `data/auto_descriptions.json` because
`data/` is bind-mounted into the wren-ai-service container at /app/data.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path

try:
    from openai import AsyncOpenAI
except ImportError:  # pragma: no cover
    print("openai package required. pip install openai", file=sys.stderr)
    sys.exit(1)

SYSTEM_PROMPT = """You write concise, factual one- or two-sentence business descriptions of database tables.

Focus on:
- What real-world entity or business event the table represents
- The natural-language terms an analyst would use ("open invoices", "packing slip header", "vendor master", "open balance")

For Microsoft Dynamics AX-style schemas, follow these conventions when interpreting names:
- "Table" suffix          -> master / entity record (e.g. CustTable = customer master)
- "Trans" suffix          -> line / per-transaction rows
- "Jour" suffix           -> journal headers (one row per posted document)
- "TransOpen" suffix      -> unsettled / open balance rows
- "Settlement" suffix     -> settlement records linking opens to payments
- "Cust" prefix           -> customer-side
- "Vend" prefix           -> vendor-side
- "Invent" prefix         -> inventory items / movements / dimensions
- "Asset" prefix          -> fixed assets
- "Sales" prefix          -> sales orders
- "Purch" prefix          -> purchase orders
- "BOM"                   -> bills of materials
- "Prod" prefix           -> production orders
- "WMS" prefix            -> warehouse management
- "Ledger" / "GL"         -> general ledger / journal postings
- "Proj" prefix           -> projects
- "Bank" prefix           -> bank accounts / transactions
- "Tax" prefix            -> tax setup
- "Hcm" prefix            -> human capital management / workers
- "PAYM" prefix           -> payment terms / modes

Rules:
- Output the description text only. No quotes. No preamble. No "This table...".
- 1 to 2 sentences. Plain English.
- Mention obvious sibling/header-line relationships if visible in the name.
- Do NOT invent business logic that isn't supported by name + columns.
- Do NOT mention primary keys, data types, or implementation details.
"""


def underscore_name(dotted: str) -> str:
    """Convert MDL dotted ref (AX_DB.CustTable) to deployed flat form (AX_DB_CustTable)."""
    return dotted.replace(".", "_")


def build_user_prompt(name: str, columns: list[dict]) -> str:
    col_names = [c.get("name", "") for c in columns if c.get("name")]
    # Trim very long column lists -- first 40 column names are plenty of signal
    head = col_names[:40]
    tail = f" (+{len(col_names) - 40} more)" if len(col_names) > 40 else ""
    return f"Table: {name}\nColumns: {', '.join(head)}{tail}"


async def describe_one(client: AsyncOpenAI, model: str, name: str, columns: list[dict], sem: asyncio.Semaphore) -> tuple[str, str]:
    user = build_user_prompt(name, columns)
    async with sem:
        try:
            resp = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user},
                ],
                temperature=0,
                seed=0,
                max_tokens=200,
            )
            text = (resp.choices[0].message.content or "").strip()
            # Single-line, strip surrounding quotes if the LLM added them
            text = re.sub(r"\s+", " ", text).strip().strip('"').strip("'")
            return name, text
        except Exception as e:
            return name, f"__ERROR__: {type(e).__name__}: {e}"


async def main_async(args) -> int:
    mdl_path = Path(args.mdl)
    out_path = Path(args.out)

    mdl = json.loads(mdl_path.read_text(encoding="utf-8"))
    models = mdl.get("models", [])
    if not models:
        print(f"no models found in {mdl_path}", file=sys.stderr)
        return 2

    # Decide which tables to (re)describe
    to_describe: list[tuple[str, list[dict]]] = []
    for m in models:
        dotted = m.get("name") or ""
        if not dotted:
            continue
        existing = (m.get("properties") or {}).get("description") or ""
        if existing.strip() and not args.overwrite_existing:
            continue
        to_describe.append((underscore_name(dotted), m.get("columns", []) or []))

    if args.limit:
        to_describe = to_describe[: args.limit]

    print(f"=> MDL: {mdl_path}")
    print(f"=> out: {out_path}")
    print(f"=> total models: {len(models)}; missing descriptions to fill: {len(to_describe)}")
    print(f"=> model: {args.model} (concurrency={args.concurrency})")
    print()

    api_key = args.api_key or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("OPENAI_API_KEY not set (or pass --api-key)", file=sys.stderr)
        return 2

    client = AsyncOpenAI(api_key=api_key)
    sem = asyncio.Semaphore(args.concurrency)

    tasks = [describe_one(client, args.model, n, cols, sem) for n, cols in to_describe]

    results: dict[str, str] = {}
    if out_path.exists() and not args.overwrite_existing:
        try:
            results = json.loads(out_path.read_text(encoding="utf-8"))
            print(f"=> loaded {len(results)} pre-existing descriptions from {out_path}; will only add missing")
            tasks = [t for t, (n, _) in zip(tasks, to_describe) if n not in results]
            to_describe = [(n, c) for n, c in to_describe if n not in results]
            print(f"=> remaining to generate: {len(tasks)}")
        except Exception:
            pass

    errors = 0
    completed = 0
    total = len(tasks)
    for coro in asyncio.as_completed(tasks):
        name, text = await coro
        completed += 1
        if text.startswith("__ERROR__"):
            errors += 1
            print(f"  [{completed:>3}/{total}] ! {name}  {text}")
        else:
            results[name] = text
            short = text[:90] + ("..." if len(text) > 90 else "")
            print(f"  [{completed:>3}/{total}]   {name}  {short}")
        # Save incrementally so a crash doesn't lose work
        if completed % 10 == 0 or completed == total:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    # Final write
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    print()
    print(f"=> wrote {len(results)} descriptions to {out_path}  ({errors} errors)")
    return 0 if errors == 0 else 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mdl", default="DBaccess/output/schema.mdl.json")
    p.add_argument("--out", default="data/auto_descriptions.json")
    p.add_argument("--model", default="gpt-4.1-mini-2025-04-14")
    p.add_argument("--concurrency", type=int, default=8)
    p.add_argument("--limit", type=int, default=None, help="Only process the first N tables (smoke test)")
    p.add_argument("--overwrite-existing", action="store_true", help="Regenerate descriptions even if present in MDL or in the output file")
    p.add_argument("--api-key", default=None, help="OpenAI API key (falls back to $OPENAI_API_KEY)")
    args = p.parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
