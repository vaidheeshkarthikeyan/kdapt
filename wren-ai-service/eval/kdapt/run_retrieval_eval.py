"""
Standalone retrieval-quality evaluator for the KDAPT WrenAI fork.

Drives the wren-ai-service /v1/asks endpoint per question, captures the
`retrieved_tables` from the pipeline (available once status reaches "planning"
or later), stops the request before SQL generation runs, then scores recall
and precision against a hand-curated ground-truth table set.

Zero deps: Python 3.11+ stdlib only (urllib, tomllib, json, argparse).

Usage:
    python run_retrieval_eval.py \\
        --dataset datasets/ax2014_v1.toml \\
        --mdl-hash <YOUR_MDL_HASH> \\
        --project-id <YOUR_PROJECT_ID> \\
        --service-url http://localhost:5555 \\
        --tag batch0-baseline
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
import time
import tomllib
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

# Statuses at which `retrieved_tables` is populated. After "searching" the
# service progresses to "planning" once retrieval completes; we poll until we
# see one of these or a terminal state.
_READY_STATUSES = {"planning", "generating", "correcting", "finished"}
_TERMINAL_STATUSES = {"finished", "failed", "stopped"}


def normalize_table(name: str, schema_prefix: str = "") -> str:
    """Strip schema prefix, quoting, and case so ground-truth and retrieval match.

    wren-engine emits table names like '"AX_DB_CustTable"' (schema joined with
    an underscore, double-quoted). MDL views can also appear as '"AX_DB.View"'.
    Ground truth is written as the bare table name ("CustTable").
    """
    if not name:
        return ""
    n = name.strip().strip('"').strip("`").strip("[]")
    if "." in n:
        n = n.rsplit(".", 1)[-1]
    if schema_prefix:
        if n.lower().startswith(schema_prefix.lower()):
            n = n[len(schema_prefix):]
    return n.lower()


@dataclass
class Question:
    id: str
    tier: str
    domain: str
    question: str
    required_tables: list[str]
    optional_tables: list[str] = field(default_factory=list)
    notes: str = ""
    schema_prefix: str = ""

    @property
    def required_norm(self) -> set[str]:
        return {normalize_table(t, self.schema_prefix) for t in self.required_tables}

    @property
    def optional_norm(self) -> set[str]:
        return {normalize_table(t, self.schema_prefix) for t in self.optional_tables}


@dataclass
class QResult:
    q: Question
    status: str
    retrieved_tables: list[str]
    elapsed_s: float
    error: str | None = None
    intent_type: str | None = None

    @property
    def retrieved_norm(self) -> set[str]:
        return {normalize_table(t, self.q.schema_prefix) for t in self.retrieved_tables}

    @property
    def intent_skipped(self) -> bool:
        """True if the pipeline short-circuited before retrieval (GENERAL etc)."""
        return self.intent_type is not None and self.intent_type != "TEXT_TO_SQL"

    def score(self) -> dict:
        retrieved = self.retrieved_norm
        required = self.q.required_norm
        accepted = required | self.q.optional_norm

        hits_required = retrieved & required
        hits_accepted = retrieved & accepted
        missing = sorted(required - retrieved)
        extraneous = sorted(retrieved - accepted)

        recall = len(hits_required) / len(required) if required else 1.0
        precision = (
            len(hits_accepted) / len(retrieved) if retrieved else 0.0
        )
        f1 = (
            2 * recall * precision / (recall + precision)
            if (recall + precision) > 0
            else 0.0
        )
        return {
            "recall": recall,
            "precision": precision,
            "f1": f1,
            "n_required": len(required),
            "n_retrieved": len(retrieved),
            "n_hits_required": len(hits_required),
            "missing_required": missing,
            "extraneous": extraneous,
            "passed": recall == 1.0,
            "critical_miss": recall < 0.5,
        }


def http_json(method: str, url: str, body: dict | None = None, timeout: int = 30) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, {"_raw": raw}


def ask_and_capture(
    service_url: str,
    mdl_hash: str,
    project_id: str,
    question: str,
    *,
    enable_column_pruning: bool,
    poll_interval_s: float = 0.5,
    max_wait_s: float = 120.0,
) -> tuple[str, list[str], str | None, str | None]:
    """Returns (status, retrieved_tables, error_message_or_None, intent_type_or_None).

    intent_type is the `type` field from the response — "TEXT_TO_SQL" means
    retrieval ran; "GENERAL" means the intent classifier short-circuited
    before retrieval. Distinguishing them is important when retrieved_tables
    is empty.
    """
    base = service_url.rstrip("/") + "/v1/asks"

    code, started = http_json(
        "POST",
        base,
        {
            "query": question,
            "mdl_hash": mdl_hash,
            "project_id": project_id,
            "enable_column_pruning": enable_column_pruning,
            "ignore_sql_generation_reasoning": True,
        },
    )
    if code >= 400 or "query_id" not in started:
        return "failed", [], f"POST /asks {code}: {started}", None

    query_id = started["query_id"]
    result_url = f"{base}/{query_id}/result"
    deadline = time.monotonic() + max_wait_s
    last_status = "understanding"
    last_payload: dict = {}

    try:
        while time.monotonic() < deadline:
            code, payload = http_json("GET", result_url, timeout=15)
            if code >= 400:
                return "failed", [], f"GET result {code}: {payload}", None
            last_payload = payload
            last_status = payload.get("status", last_status)

            if last_status in _READY_STATUSES and payload.get("retrieved_tables") is not None:
                return last_status, payload.get("retrieved_tables") or [], None, payload.get("type")

            if last_status in _TERMINAL_STATUSES:
                tables = payload.get("retrieved_tables") or []
                err = None
                if last_status == "failed":
                    err = (payload.get("error") or {}).get("message") or "failed"
                return last_status, tables, err, payload.get("type")

            time.sleep(poll_interval_s)

        return (
            last_status,
            last_payload.get("retrieved_tables") or [],
            f"timed-out after {max_wait_s}s at status={last_status}",
            last_payload.get("type"),
        )
    finally:
        # Best-effort cancel so we don't pay for SQL generation we don't need.
        try:
            http_json(
                "PATCH",
                f"{base}/{query_id}",
                {"status": "stopped"},
                timeout=5,
            )
        except Exception:
            pass


def load_dataset(path: Path, schema_prefix_override: str | None = None) -> tuple[dict, list[Question]]:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    meta = raw.get("meta", {})
    schema_prefix = schema_prefix_override if schema_prefix_override is not None else meta.get("schema_prefix", "")
    qs = [
        Question(
            id=q["id"],
            tier=q.get("tier", "unknown"),
            domain=q.get("domain", ""),
            question=q["question"],
            required_tables=q.get("required_tables", []),
            optional_tables=q.get("optional_tables", []),
            notes=q.get("notes", ""),
            schema_prefix=schema_prefix,
        )
        for q in raw.get("questions", [])
    ]
    return meta, qs


def aggregate(results: list[QResult]) -> dict:
    by_tier: dict[str, list[QResult]] = {}
    for r in results:
        by_tier.setdefault(r.q.tier, []).append(r)

    def mean(xs: list[float]) -> float:
        return sum(xs) / len(xs) if xs else 0.0

    summary = {}
    for tier, rs in by_tier.items():
        scored = [r.score() for r in rs]
        summary[tier] = {
            "n": len(rs),
            "mean_recall": mean([s["recall"] for s in scored]),
            "mean_precision": mean([s["precision"] for s in scored]),
            "mean_f1": mean([s["f1"] for s in scored]),
            "pass_rate": mean([1.0 if s["passed"] else 0.0 for s in scored]),
            "critical_miss_rate": mean([1.0 if s["critical_miss"] else 0.0 for s in scored]),
        }

    all_scored = [r.score() for r in results]
    summary["overall"] = {
        "n": len(results),
        "mean_recall": mean([s["recall"] for s in all_scored]),
        "mean_precision": mean([s["precision"] for s in all_scored]),
        "mean_f1": mean([s["f1"] for s in all_scored]),
        "pass_rate": mean([1.0 if s["passed"] else 0.0 for s in all_scored]),
        "critical_miss_rate": mean([1.0 if s["critical_miss"] else 0.0 for s in all_scored]),
    }
    return summary


def render_markdown(meta: dict, run_config: dict, results: list[QResult], summary: dict) -> str:
    lines: list[str] = []
    lines.append(f"# Retrieval Eval — {meta.get('dataset_id', '?')}")
    lines.append("")
    lines.append(f"- **Run**: `{run_config['tag']}`  at  `{run_config['timestamp']}`")
    lines.append(f"- **Service**: `{run_config['service_url']}`")
    lines.append(f"- **mdl_hash**: `{run_config['mdl_hash']}`")
    lines.append(f"- **project_id**: `{run_config['project_id']}`")
    lines.append(f"- **enable_column_pruning**: `{run_config['enable_column_pruning']}`")
    lines.append(f"- **dataset**: `{run_config['dataset_path']}` ({len(results)} questions)")
    lines.append("")

    lines.append("## Summary")
    lines.append("")
    lines.append("| Tier | N | Recall | Precision | F1 | Pass | CritMiss |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for tier in ("easy", "medium", "hard", "very_hard", "overall"):
        s = summary.get(tier)
        if not s:
            continue
        lines.append(
            f"| {tier} | {s['n']} | {s['mean_recall']:.2f} | {s['mean_precision']:.2f} | "
            f"{s['mean_f1']:.2f} | {s['pass_rate']:.0%} | {s['critical_miss_rate']:.0%} |"
        )
    lines.append("")

    lines.append("## Per-question")
    lines.append("")
    lines.append("| id | tier | type | req | got | hit | recall | prec | missing |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---|")
    for r in results:
        s = r.score()
        missing = ", ".join(s["missing_required"][:8])
        if len(s["missing_required"]) > 8:
            missing += f", +{len(s['missing_required']) - 8}"
        intent_note = "SKIP" if r.intent_skipped else (r.intent_type or "—")
        lines.append(
            f"| {r.q.id} | {r.q.tier} | {intent_note} | {s['n_required']} | {s['n_retrieved']} | "
            f"{s['n_hits_required']} | {s['recall']:.2f} | {s['precision']:.2f} | {missing or '—'} |"
        )
    lines.append("")

    skipped = [r for r in results if r.intent_skipped]
    if skipped:
        lines.append("## Intent-classifier short-circuits")
        lines.append("")
        lines.append("These queries never reached `db_schema_retrieval` — the AI service classified them as non-`TEXT_TO_SQL` (type=GENERAL or similar) and returned without retrieval. Their `recall=0` is a pipeline-routing issue, not a retrieval issue.")
        lines.append("")
        for r in skipped:
            lines.append(f"- **{r.q.id}** ({r.q.tier}, type={r.intent_type}): {r.q.question[:120]}")
        lines.append("")

    lines.append("## Failures (recall < 1.0)")
    lines.append("")
    for r in sorted(results, key=lambda x: x.score()["recall"]):
        s = r.score()
        if s["passed"]:
            continue
        lines.append(f"### {r.q.id} ({r.q.tier}) — recall={s['recall']:.2f}")
        lines.append("")
        lines.append(f"> {r.q.question}")
        lines.append("")
        if s["missing_required"]:
            lines.append(f"- **Missing**: {', '.join(s['missing_required'])}")
        if s["extraneous"]:
            shown = s["extraneous"][:15]
            tail = f" (+{len(s['extraneous']) - 15})" if len(s['extraneous']) > 15 else ""
            lines.append(f"- **Extraneous**: {', '.join(shown)}{tail}")
        if r.error:
            lines.append(f"- **Error**: {r.error}")
        lines.append("")

    return "\n".join(lines)


def slug(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", s).strip("-")[:60] or "run"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", default="datasets/ax2014_v1.toml", help="Path to test-set TOML")
    p.add_argument("--service-url", default="http://localhost:5555", help="wren-ai-service base URL")
    p.add_argument("--mdl-hash", required=True, help="The mdl_hash of the indexed project to evaluate against")
    p.add_argument("--project-id", required=True, help="The project_id (KDAPT multi-model isolation key). Find it in `docker logs axmodel-wren-ai-service-1 | grep \"project_id=\"` — for AX2014 it's '7'.")
    p.add_argument("--enable-column-pruning", action="store_true", help="Enable LLM-based column pruning during retrieval")
    p.add_argument("--output-dir", default="outputs", help="Directory to write results into")
    p.add_argument("--tag", default="run", help="Short label for this run (e.g. 'batch0-baseline')")
    p.add_argument("--max-wait-s", type=float, default=120.0, help="Per-question polling timeout")
    p.add_argument("--poll-interval-s", type=float, default=0.5)
    p.add_argument("--only", default=None, help="Comma-separated question ids to run (e.g. q01,q12)")
    p.add_argument("--schema-prefix", default=None, help="Override the dataset's schema_prefix (e.g. 'AX_DB_'). Stripped from retrieved table names before matching.")
    args = p.parse_args()

    here = Path(__file__).resolve().parent
    dataset_path = (here / args.dataset).resolve() if not Path(args.dataset).is_absolute() else Path(args.dataset)
    if not dataset_path.exists():
        print(f"dataset not found: {dataset_path}", file=sys.stderr)
        return 2

    meta, questions = load_dataset(dataset_path, schema_prefix_override=args.schema_prefix)
    if args.only:
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        questions = [q for q in questions if q.id in wanted]

    timestamp = _dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    run_dir = (here / args.output_dir / f"{timestamp}_{slug(args.tag)}").resolve()
    run_dir.mkdir(parents=True, exist_ok=True)

    effective_prefix = args.schema_prefix if args.schema_prefix is not None else meta.get("schema_prefix", "")
    run_config = {
        "tag": args.tag,
        "timestamp": timestamp,
        "service_url": args.service_url,
        "mdl_hash": args.mdl_hash,
        "project_id": args.project_id,
        "enable_column_pruning": args.enable_column_pruning,
        "schema_prefix": effective_prefix,
        "dataset_path": str(dataset_path.relative_to(here)) if dataset_path.is_relative_to(here) else str(dataset_path),
    }

    print(f"=> dataset: {dataset_path}")
    print(f"=> output : {run_dir}")
    print(f"=> service: {args.service_url}")
    print(f"=> questions: {len(questions)}")
    print("")

    raw_log = (run_dir / "raw_responses.jsonl").open("w", encoding="utf-8")
    results: list[QResult] = []
    try:
        for i, q in enumerate(questions, 1):
            t0 = time.monotonic()
            status, tables, err, intent_type = ask_and_capture(
                args.service_url,
                args.mdl_hash,
                args.project_id,
                q.question,
                enable_column_pruning=args.enable_column_pruning,
                poll_interval_s=args.poll_interval_s,
                max_wait_s=args.max_wait_s,
            )
            elapsed = time.monotonic() - t0
            r = QResult(q=q, status=status, retrieved_tables=tables, elapsed_s=elapsed, error=err, intent_type=intent_type)
            results.append(r)
            s = r.score()
            tag = "OK " if s["passed"] else ("SK " if r.intent_skipped else ("!! " if s["critical_miss"] else "-- "))
            type_note = f" type={intent_type}" if r.intent_skipped else ""
            print(
                f"{tag}[{i:>2}/{len(questions)}] {q.id} {q.tier:<9} "
                f"recall={s['recall']:.2f} prec={s['precision']:.2f} "
                f"req={s['n_required']:>2} got={s['n_retrieved']:>2} "
                f"t={elapsed:.1f}s"
                + type_note
                + (f"  err={err}" if err else "")
            )
            raw_log.write(json.dumps({
                "id": q.id,
                "question": q.question,
                "status": status,
                "intent_type": intent_type,
                "retrieved_tables": tables,
                "required_tables": q.required_tables,
                "optional_tables": q.optional_tables,
                "score": s,
                "elapsed_s": elapsed,
                "error": err,
            }) + "\n")
            raw_log.flush()
    finally:
        raw_log.close()

    summary = aggregate(results)
    out_json = {
        "run_config": run_config,
        "dataset_meta": meta,
        "summary": summary,
        "results": [
            {
                "id": r.q.id,
                "tier": r.q.tier,
                "domain": r.q.domain,
                "question": r.q.question,
                "required_tables": r.q.required_tables,
                "optional_tables": r.q.optional_tables,
                "retrieved_tables": r.retrieved_tables,
                "status": r.status,
                "intent_type": r.intent_type,
                "intent_skipped": r.intent_skipped,
                "elapsed_s": r.elapsed_s,
                "error": r.error,
                "score": r.score(),
            }
            for r in results
        ],
    }
    (run_dir / "results.json").write_text(json.dumps(out_json, indent=2), encoding="utf-8")
    (run_dir / "report.md").write_text(render_markdown(meta, run_config, results, summary), encoding="utf-8")

    print("")
    print(f"=> wrote {run_dir / 'results.json'}")
    print(f"=> wrote {run_dir / 'report.md'}")
    print("")
    o = summary["overall"]
    print(
        f"OVERALL: n={o['n']}  recall={o['mean_recall']:.2f}  precision={o['mean_precision']:.2f}  "
        f"f1={o['mean_f1']:.2f}  pass={o['pass_rate']:.0%}  critmiss={o['critical_miss_rate']:.0%}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
