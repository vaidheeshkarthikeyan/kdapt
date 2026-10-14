"""Generate concise business descriptions for every column in an MDL.

One LLM call per table -- the prompt receives table name, table-level
description, and the full column list (with types). The model returns a
JSON object mapping column_name -> 1-sentence description.

Output: nested JSON keyed by the deployed table name (underscored, like
AX_DB_CustTable), then by column name.

Usage:
    python DBaccess/generate_column_descriptions.py \\
        --mdl DBaccess/output/schema.mdl.json \\
        --table-descriptions data/auto_descriptions.json.disabled \\
        --out data/auto_column_descriptions.json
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
except ImportError:
    print("openai package required. pip install openai", file=sys.stderr)
    sys.exit(1)


SYSTEM_PROMPT = """You write concise, factual one-sentence descriptions of database
columns in a Microsoft Dynamics AX-style ERP schema.

For each column, capture:
- What real-world thing the column represents
- The unit, scale, or convention if non-obvious (e.g. "amount in transaction currency", "0=No, 1=Yes")
- The natural-language term an analyst would use ("customer account number", "fiscal period end date")

Conventions in this schema you should recognize:
- ACCOUNTNUM / VENDACCOUNT / CUSTACCOUNT -> business account identifiers
- RECID -> internal surrogate primary key (system-generated)
- PARTITION, DATAAREAID -> multi-tenant partitioning columns
- *DATE / *DATETIME -> date / timestamp
- AMOUNT* / *CUR / *MST -> monetary, transaction vs functional currency
- QTY* -> quantity
- *ID suffix -> business identifier (e.g. SALESID, PURCHID)
- *NUM suffix -> numeric identifier or running sequence
- _RU, _BR, _IN, _MX etc. -> country-specific localization columns
- *TYPE / *STATUS / *MODE -> coded enum values

Rules:
- Output JSON object: keys are exact column names from the input, values are descriptions.
- Each description: ONE sentence, 5-25 words. No quotes around it. No preamble.
- If a column is opaque (no signal from name/context), say so briefly: "Internal flag, semantics unclear."
- Do NOT mention data types, primary key status, or constraints in the description.
- Do NOT invent business rules beyond what the column name suggests.
- Include EVERY column from the input. Do not skip any.
"""


def transform_table_name(dotted: str) -> str:
    """AX_DB.CustTable -> AX_DB_CustTable"""
    return dotted.replace(".", "_")


def build_user_prompt(table_name: str, table_desc: str, columns: list[dict]) -> str:
    cols_text = "\n".join(
        f"- {c.get('name','')} ({c.get('type','?')})"
        for c in columns
        if c.get("name")
    )
    return (
        f"Table: {table_name}\n"
        f"Table description: {table_desc or '(none provided)'}\n\n"
        f"Columns:\n{cols_text}\n\n"
        "Return JSON: keys = exact column names above, values = one-sentence descriptions."
    )


async def describe_table_columns(
    client: AsyncOpenAI,
    model: str,
    table_name: str,
    table_desc: str,
    columns: list[dict],
    sem: asyncio.Semaphore,
) -> tuple[str, dict[str, str] | str]:
    """Returns (table_name, {col_name: desc} | error_string)."""
    if not columns:
        return table_name, {}

    user = build_user_prompt(table_name, table_desc, columns)
    async with sem:
        try:
            resp = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user},
                ],
                response_format={"type": "json_object"},
                temperature=0,
                seed=0,
                max_tokens=4000,
            )
            raw = resp.choices[0].message.content or "{}"
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                return table_name, f"__ERROR__: response was not a JSON object"
            # Normalize: only keep keys that match a known column name
            known = {c["name"] for c in columns if c.get("name")}
            cleaned: dict[str, str] = {}
            for k, v in parsed.items():
                if k in known and isinstance(v, str) and v.strip():
                    cleaned[k] = re.sub(r"\s+", " ", v.strip()).strip('"').strip("'")
            return table_name, cleaned
        except Exception as e:
            return table_name, f"__ERROR__: {type(e).__name__}: {e}"


async def main_async(args) -> int:
    mdl = json.loads(Path(args.mdl).read_text(encoding="utf-8"))
    models = mdl.get("models", [])
    if not models:
        print(f"no models in {args.mdl}", file=sys.stderr)
        return 2

    table_descs = {}
    if args.table_descriptions:
        td_path = Path(args.table_descriptions)
        if td_path.exists():
            table_descs = json.loads(td_path.read_text(encoding="utf-8"))
            print(f"=> loaded {len(table_descs)} table-level descriptions from {td_path}")

    out_path = Path(args.out)

    # Resume support
    existing: dict[str, dict[str, str]] = {}
    if out_path.exists() and not args.overwrite:
        try:
            existing = json.loads(out_path.read_text(encoding="utf-8"))
            print(f"=> resuming: {len(existing)} tables already processed")
        except Exception:
            existing = {}

    todo: list[tuple[str, str, list[dict]]] = []
    for m in models:
        dotted = m.get("name") or ""
        if not dotted:
            continue
        flat = transform_table_name(dotted)
        if flat in existing and existing[flat]:
            continue
        cols = m.get("columns") or []
        if not cols:
            continue
        td = table_descs.get(flat) or table_descs.get(dotted) or ""
        todo.append((flat, td, cols))

    if args.limit:
        todo = todo[: args.limit]

    print(f"=> tables to process: {len(todo)}")
    print(f"=> model: {args.model}  concurrency: {args.concurrency}")
    if not todo:
        print("=> nothing to do")
        return 0

    api_key = args.api_key or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("OPENAI_API_KEY not set", file=sys.stderr)
        return 2

    client = AsyncOpenAI(api_key=api_key)
    sem = asyncio.Semaphore(args.concurrency)

    results: dict[str, dict[str, str]] = dict(existing)
    errors = 0
    completed = 0
    total_cols_done = 0

    tasks = [describe_table_columns(client, args.model, n, td, cols, sem) for n, td, cols in todo]

    for coro in asyncio.as_completed(tasks):
        name, payload = await coro
        completed += 1
        if isinstance(payload, str) and payload.startswith("__ERROR__"):
            errors += 1
            print(f"  [{completed:>3}/{len(todo)}] ! {name}: {payload}")
            continue
        results[name] = payload
        total_cols_done += len(payload)
        sample_col = next(iter(payload), None)
        sample_desc = payload.get(sample_col, "")[:80] if sample_col else ""
        print(f"  [{completed:>3}/{len(todo)}]   {name}  ({len(payload)} cols)  e.g. {sample_col}: {sample_desc!r}")
        # Save every 5 tables
        if completed % 5 == 0 or completed == len(todo):
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    print()
    print(f"=> wrote {len(results)} tables / {sum(len(v) for v in results.values())} column descriptions to {out_path}  ({errors} errors)")
    return 0 if errors == 0 else 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mdl", default="DBaccess/output/schema.mdl.json")
    p.add_argument("--table-descriptions", default="data/auto_descriptions.json.disabled")
    p.add_argument("--out", default="data/auto_column_descriptions.json")
    p.add_argument("--model", default="gpt-4.1-mini-2025-04-14")
    p.add_argument("--concurrency", type=int, default=8)
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--overwrite", action="store_true", help="Re-process tables already in the output file")
    p.add_argument("--api-key", default=None)
    args = p.parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
