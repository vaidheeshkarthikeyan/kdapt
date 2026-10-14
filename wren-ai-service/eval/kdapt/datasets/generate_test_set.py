"""Generate a diverse-difficulty test set against the actually-deployed
schema by asking an LLM to author questions.

The model receives the full list of deployed tables (names + descriptions)
plus FK adjacency, and is asked to produce questions in four difficulty
tiers: easy / medium / hard / very_hard. Every claimed `required_tables`
must exist in the deployed set; the script filters out any hallucinated
names and rejects any question whose ground-truth shrinks below the tier
minimum.

Usage:
    python wren-ai-service/eval/kdapt/datasets/generate_test_set.py \\
        --table-descriptions data/auto_descriptions.json.disabled \\
        --fk-adjacency data/fk_adjacency.json \\
        --out wren-ai-service/eval/kdapt/datasets/ax2014_v2.toml \\
        --easy 10 --medium 12 --hard 10 --very-hard 6
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import textwrap
from pathlib import Path

try:
    from openai import AsyncOpenAI
except ImportError:
    print("openai package required. pip install openai", file=sys.stderr)
    sys.exit(1)


SYSTEM_PROMPT = """You are a senior data analyst writing realistic business questions for an evaluation suite that tests a text-to-SQL retrieval system.

You will receive:
- A list of all deployed tables (name + short description)
- A foreign-key adjacency map (which tables join to which)
- A target tier and count of questions to generate

For each question, you must return:
- A natural-language business question (1-3 sentences, written like a real analyst asking a BI tool)
- A list of `required_tables` -- only the tables a sensible SQL answer would JOIN against. Use EXACT table names from the deployed list. Do NOT invent table names.

Tier definitions:
- easy:       requires 1-3 tables. Single fact, lookup, or simple aggregate.
- medium:     requires 4-10 tables. Header + lines + 2-3 lookups, or one transaction chain.
- hard:       requires 11-25 tables. Multi-domain query (e.g. sales + customer + invoice + warehouse + tax).
- very_hard:  requires 26+ tables. A wide "360-degree" entity report or operational dashboard.

Rules:
- Use the descriptions to ground each question in real business semantics.
- Use the FK adjacency to choose realistically joinable tables. Don't list tables that don't connect.
- Phrase broad questions imperatively: "For each customer, return ..." or "Generate one query that returns ...". Avoid noun-phrase questions like "Customer 360 report:" -- they get classified as conversational by some intent classifiers.
- Vary the domains across questions: don't generate 10 customer questions.
- For very_hard questions, sibling tables (e.g. _Jour + _Trans pairs, header + line) must each appear in required_tables.
- Output VALID JSON. The shape is: {"questions": [{"tier":"...", "domain":"...", "question":"...", "required_tables":["TableA","TableB",...], "notes":"..."}]}
- The `notes` field is a one-sentence rationale for why these tables and not others. Keep it under 100 chars.
"""


def build_user_prompt(
    deployed: dict[str, str],
    adjacency: dict[str, list[str]],
    tier: str,
    count: int,
    tier_min: int,
    tier_max: int | None,
) -> str:
    # Sort tables alphabetically, format as `Name: description`
    bare = {n.replace("AX_DB_", "", 1): d for n, d in deployed.items()}
    catalog = "\n".join(f"- {k}: {v[:140]}" for k, v in sorted(bare.items()))

    # Adjacency: as `Name -> n1, n2, ...`
    adj_lines = []
    for t in sorted(adjacency.keys()):
        if t.replace("AX_DB_", "") not in bare:
            continue
        nbrs = [n.replace("AX_DB_", "") for n in adjacency[t] if n.replace("AX_DB_", "") in bare]
        if nbrs:
            adj_lines.append(f"- {t.replace('AX_DB_','')}: {', '.join(nbrs[:10])}{'  ...' if len(nbrs) > 10 else ''}")
    adj_text = "\n".join(adj_lines)

    max_clause = f"<= {tier_max}" if tier_max is not None else ">= 26"
    return f"""### Deployed Tables ({len(bare)} total) ###
{catalog}

### Foreign-Key Adjacency (tables that join via shared columns) ###
{adj_text}

### Generation Task ###
Produce exactly {count} questions of tier "{tier}".
Each question's required_tables must have count >= {tier_min} and {max_clause}.
Return only the JSON. Do not preamble.
"""


async def gen_for_tier(
    client: AsyncOpenAI,
    model: str,
    deployed: dict[str, str],
    adjacency: dict[str, list[str]],
    tier: str,
    count: int,
    tier_min: int,
    tier_max: int | None,
) -> list[dict]:
    print(f"=> generating {count} {tier} questions...")
    user = build_user_prompt(deployed, adjacency, tier, count, tier_min, tier_max)
    resp = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ],
        response_format={"type": "json_object"},
        temperature=0.4,  # a little spread to vary domains
        seed=0,
        max_tokens=8000,
    )
    raw = resp.choices[0].message.content or "{}"
    try:
        parsed = json.loads(raw)
    except Exception as e:
        print(f"  ! could not parse response: {e}")
        return []
    qs = parsed.get("questions", [])
    if not isinstance(qs, list):
        return []

    # Validate: required_tables must all be in deployed set
    bare_deployed = {n.replace("AX_DB_", "", 1) for n in deployed}
    valid: list[dict] = []
    dropped = 0
    for q in qs:
        rq = q.get("required_tables") or []
        kept = [t for t in rq if t in bare_deployed]
        missed = [t for t in rq if t not in bare_deployed]
        if missed:
            print(f"   - dropped {len(missed)} hallucinated names from a question: {missed[:3]}...")
        if len(kept) < tier_min:
            dropped += 1
            continue
        if tier_max is not None and len(kept) > tier_max:
            # Trim down to tier_max
            kept = kept[:tier_max]
        q["required_tables"] = kept
        q["tier"] = tier
        valid.append(q)
    print(f"   {len(valid)}/{len(qs)} questions valid ({dropped} dropped on size)")
    return valid


def write_toml(out_path: Path, all_qs: list[dict]) -> None:
    lines: list[str] = []
    lines.append("# KDAPT auto-generated retrieval-quality test set — KDAPT_AX2014_DB_v2")
    lines.append("# Generated by wren-ai-service/eval/kdapt/datasets/generate_test_set.py")
    lines.append("# Each required_tables list was validated against the deployed schema.")
    lines.append("")
    lines.append("[meta]")
    lines.append('dataset_id    = "ax2014_v2"')
    lines.append('database      = "KDAPT_AX2014_DB_v2"')
    lines.append('description   = "LLM-generated, validated against deployed 117-table schema"')
    lines.append('schema_prefix = "AX_DB_"')
    lines.append("")

    # number questions starting from q01
    for i, q in enumerate(all_qs, 1):
        qid = f"q{i:02d}"
        lines.append("[[questions]]")
        lines.append(f'id              = "{qid}"')
        lines.append(f'tier            = "{q.get("tier", "unknown")}"')
        dom = q.get("domain", "")
        lines.append(f'domain          = {json.dumps(dom)}')
        q_text = q.get("question", "")
        lines.append(f'question        = {json.dumps(q_text)}')
        req = q.get("required_tables", [])
        arr = "[" + ", ".join(json.dumps(t) for t in req) + "]"
        lines.append(f'required_tables = {arr}')
        opt = q.get("optional_tables", [])
        oarr = "[" + ", ".join(json.dumps(t) for t in opt) + "]"
        lines.append(f'optional_tables = {oarr}')
        note = q.get("notes", "")
        lines.append(f'notes           = {json.dumps(note)}')
        lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")


async def main_async(args) -> int:
    api_key = args.api_key or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("OPENAI_API_KEY not set", file=sys.stderr)
        return 2

    # Load the actually-deployed table names + descriptions from Qdrant via
    # the side-car file as a stand-in. The side-car has descriptions keyed
    # by deployed underscored names which is what we want.
    td = json.loads(Path(args.table_descriptions).read_text(encoding="utf-8"))
    adj = json.loads(Path(args.fk_adjacency).read_text(encoding="utf-8"))

    # Filter to actually-deployed (matches the curated list)
    deploy_csv = Path(args.deployment_plan)
    import csv
    deployed_names = {f"AX_DB_{r['table_name']}" for r in csv.DictReader(deploy_csv.open(encoding='utf-8')) if r['decision'].startswith('INCLUDE')}
    deployed = {n: td[n] for n in deployed_names if n in td}
    print(f"=> deployed tables with descriptions: {len(deployed)}")

    client = AsyncOpenAI(api_key=api_key)
    all_qs: list[dict] = []

    # Run tier generations sequentially to keep prompts independent
    for tier, count, tmin, tmax in [
        ("easy", args.easy, 1, 3),
        ("medium", args.medium, 4, 10),
        ("hard", args.hard, 11, 25),
        ("very_hard", args.very_hard, 26, None),
    ]:
        qs = await gen_for_tier(client, args.model, deployed, adj, tier, count, tmin, tmax)
        all_qs.extend(qs)

    print()
    print(f"=> total valid questions: {len(all_qs)}")
    out_path = Path(args.out)
    write_toml(out_path, all_qs)
    print(f"=> wrote {out_path}")
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--table-descriptions", default="data/auto_descriptions.json.disabled")
    p.add_argument("--fk-adjacency", default="data/fk_adjacency.json")
    p.add_argument("--deployment-plan", default="DBaccess/output/deployment_plan.csv")
    p.add_argument("--out", default="wren-ai-service/eval/kdapt/datasets/ax2014_v2.toml")
    p.add_argument("--model", default="gpt-4.1-2025-04-14")
    p.add_argument("--easy", type=int, default=10)
    p.add_argument("--medium", type=int, default=12)
    p.add_argument("--hard", type=int, default=10)
    p.add_argument("--very-hard", type=int, default=6)
    p.add_argument("--api-key", default=None)
    args = p.parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
