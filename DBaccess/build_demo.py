"""
Build the KDAPT industry demos: data -> wren-ui ModelSet -> knowledge -> checks.

Each industry ("vertical") is one ModelSet over schemas in the local demo
database (kdapt_demo, service demo-db). Steps, in order:
  generate   run the vertical's data generator (--as-of = demo date)
  setup      create/refresh the ModelSet: data source, tables, relationships, deploy
  knowledge  seed business instructions + verified SQL pairs (each test-run first)
  check      ask the vertical's demo questions through the real AI pipeline
  threads    ask the graded question set (easy/medium/complex) like a user, check
             each answer against the question's reference query, keep the threads
             that are correct (a wrong one is deleted and a spare question of the
             same level takes its place), then the forecast questions, running the
             Forecast tab on each. --fresh first deletes every thread in the ModelSet.

Examples:
  python build_demo.py --as-of 2026-11-20 --reset                 # everything
  python build_demo.py --verticals wholesale --steps setup,knowledge
  python build_demo.py --verticals retail,hotel --steps check
  python build_demo.py --steps threads                          # refresh saved threads
  python build_demo.py --steps threads --fresh                  # empty the ModelSets first
  python build_demo.py --verticals mfg --steps setup --recreate-modelset

Needs the Docker stack running (wren-ui on localhost:3000, demo-db on
127.0.0.1:DEMO_DB_PORT). Login: KDAPT_ADMIN_EMAIL / KDAPT_ADMIN_PASSWORD
(defaults to the bootstrap admin in docker/.env).
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from demo_common.env import setting  # noqa: E402
from demo_common.verify import compare, run_reference  # noqa: E402
from demo_common.wren import WrenClient, WrenError  # noqa: E402

DATA_SOURCE_NAME = "KDAPT Demo (local)"
STEPS = ["generate", "setup", "knowledge", "check", "threads"]


@dataclass
class Vertical:
    folder: str
    model_set: str
    schemas: list[str]
    generator: str = "generate.py"
    post_generate: list[str] = field(default_factory=list)
    exclude_tables: set[str] = field(default_factory=set)

    @property
    def path(self) -> Path:
        return HERE / self.folder


VERTICALS = {
    "mfg": Vertical("demo_manufacturing", "Manufacturing (Dynamics AX)", ["ax_mfg"]),
    "wholesale": Vertical("supply_chain", "Wholesale (Sage)", ["sage", "kdapt_plan"],
                          generator="generate_sc_data.py", post_generate=["run_planning.py"],
                          exclude_tables={"kdapt_plan.planning_run"}),
    "retail": Vertical("demo_retail", "Retail (SAP Business One)", ["sapb1_retail"]),
    "hotel": Vertical("demo_hospitality", "Hospitality (Opera + Simphony + SAP B1)",
                      ["opera", "simphony", "sapb1_hotel"]),
}


def load_knowledge(key: str, v: Vertical):
    spec = importlib.util.spec_from_file_location(f"knowledge_{key}", v.path / "knowledge.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_script(v: Vertical, script: str, args: list[str]) -> None:
    cmd = [sys.executable, str(v.path / script), *args]
    print(f"  $ {script} {' '.join(args)}")
    subprocess.run(cmd, cwd=v.path, check=True)


# ── steps ────────────────────────────────────────────────────────────────────
def step_generate(key: str, v: Vertical, args) -> None:
    gen_args = ["--as-of", args.as_of.isoformat()] + (["--reset"] if args.reset else [])
    run_script(v, v.generator, gen_args)
    for script in v.post_generate:
        run_script(v, script, [])


def step_setup(key: str, v: Vertical, args, w: WrenClient) -> int:
    w.model_set = None
    ds = w.ensure_data_source(
        DATA_SOURCE_NAME, host="demo-db", port=5432, database=setting("DEMO_DB_NAME", "kdapt_demo"),
        user="demo_reader", password=setting("DEMO_READER_PASSWORD", required=True),
    )
    ms = w.find_model_set(v.model_set)
    if ms and args.recreate_modelset:
        print(f"  deleting ModelSet {v.model_set!r} (id {ms})")
        w.delete_model_set(ms)
        ms = None
    if ms is None:
        ms = w.create_model_set(v.model_set, ds)
        w.use(ms)
        tables = w.save_tables(v.schemas, exclude=v.exclude_tables)
        rels = w.save_relations()
        print(f"  created ModelSet {v.model_set!r} (id {ms}): {len(tables)} tables, {rels} relationships")
    else:
        w.use(ms)
        print(f"  ModelSet {v.model_set!r} exists (id {ms}); redeploying "
              "(use --recreate-modelset after table changes)")
    t0 = time.time()
    w.deploy()
    print(f"  deployed in {time.time() - t0:.0f}s")
    return ms


def step_knowledge(key: str, v: Vertical, w: WrenClient) -> None:
    k = load_knowledge(key, v)
    added_i = w.seed_instructions(k.INSTRUCTIONS)
    added_p, failures = w.seed_sql_pairs(k.SQL_PAIRS)
    print(f"  instructions: {added_i} added ({len(k.INSTRUCTIONS)} total); "
          f"SQL pairs: {added_p} added, {len(k.SQL_PAIRS) - len(failures)}/{len(k.SQL_PAIRS)} verified")
    for f in failures:
        print(f"    FAILED: {f[:300]}")


def step_check(key: str, v: Vertical, w: WrenClient) -> dict:
    k = load_knowledge(key, v)
    results = []
    for q in k.DEMO_QUESTIONS:
        r = w.ask(q)
        results.append(r)
        mark = "ok " if r["status"] == "FINISHED" else "XX "
        detail = f"{len(r['columns'])} cols" if r["status"] == "FINISHED" else (r.get("error") or {}).get("message", "")
        print(f"  {mark} [{r['seconds']:>3}s] {q}  ->  {r['status']} {str(detail)[:120]}")
    ok = sum(r["status"] == "FINISHED" for r in results)
    out = HERE / "output" / f"demo_check_{key}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print(f"  {ok}/{len(results)} demo questions answered with runnable SQL (details: {out.name})")
    return {"ok": ok, "total": len(results)}


def pick_forecast_columns(columns: list[str], rows: list[list]) -> tuple[str | None, str | None]:
    """First column whose values are dates; the numeric column named *total*, else the first numeric one."""
    import datetime as _dt
    def is_date(v):
        if not isinstance(v, str) or len(v) < 8:
            return False
        try:
            _dt.date.fromisoformat(v[:10])
            return True
        except ValueError:
            return False
    date_col = next((c for i, c in enumerate(columns) if rows and all(is_date(r[i]) for r in rows)), None)
    numeric = [c for i, c in enumerate(columns) if c != date_col and rows
               and all(isinstance(r[i], (int, float)) and not isinstance(r[i], bool) for r in rows)]
    # With several measures (e.g. food, beverage, total) forecast the total.
    num_col = next((c for c in numeric if "total" in c.lower()), numeric[0] if numeric else None)
    return date_col, num_col


def _ask_verified(w: WrenClient, spec: dict) -> dict:
    """Ask one graded question and check the answer against its reference query."""
    r = w.create_answered_thread(spec["q"])
    r.update(level=spec["level"], spare=bool(spec.get("spare")))
    if r["status"] != "OK":
        r["verified"], r["verify_reason"] = False, f"not answered: {r['status']} {r.get('error') or ''}"
        return r
    try:
        ref_cols, ref_rows = run_reference(spec["ref"])
        ok, why = compare(ref_cols, ref_rows, r["columns"], r.get("all_rows") or r["rows"],
                          keys=spec.get("keys"), ordered=spec.get("ordered", False))
    except Exception as exc:  # a broken reference query is our bug, not the AI's
        ok, why = False, f"reference query failed: {exc}"
    r["verified"], r["verify_reason"] = ok, why
    r["reference_rows"] = len(ref_rows) if ok or "reference" not in why else None
    return r


def step_threads(key: str, v: Vertical, w: WrenClient, fresh: bool = False) -> dict:
    k = load_knowledge(key, v)
    graded = k.GRADED_QUESTIONS
    forecasts = getattr(k, "FORECAST_QUESTIONS", [])
    wanted = {g["q"] for g in graded} | {q for q, _, _ in forecasts}
    old = [t for t in w.list_threads() if fresh or t["summary"] in wanted]
    for t in old:
        w.delete_thread(t["id"])
    if old:
        print(f"  removed {len(old)} {'threads (fresh start)' if fresh else 'earlier copies of these threads'}")

    results = []
    spares = [g for g in graded if g.get("spare")]

    def run(spec: dict) -> dict:
        r = _ask_verified(w, spec)
        results.append(r)
        mark = "ok " if r["verified"] else "XX "
        print(f"  {mark}[{r['seconds']:>3}s] {spec['level']:<7}{' (spare)' if spec.get('spare') else ''} "
              f"{spec['q']}\n        -> {r['verify_reason'][:220]}", flush=True)
        if not r["verified"] and r.get("thread_id"):
            w.delete_thread(r["thread_id"])  # keep only correct answers in the ModelSet
        return r

    for spec in [g for g in graded if not g.get("spare")]:
        if run(spec)["verified"]:
            continue
        # replace with a spare of the same level, else any remaining spare
        while spares:
            pick = next((g for g in spares if g["level"] == spec["level"]), spares[0])
            spares.remove(pick)
            if run(pick)["verified"]:
                break

    for q, freq, periods in forecasts:
        r = w.create_answered_thread(q)
        r.update(level="forecast", frequency=freq, periods=periods, verified=None)
        if r["status"] == "OK":
            date_col, target_col = pick_forecast_columns(r["columns"], r["rows"])
            if date_col and target_col:
                f = w.generate_forecast(r["response_id"], date_column=date_col, target_column=target_col,
                                        frequency=freq, periods=periods)
                r["forecast"] = {"date_column": date_col, "target_column": target_col, **f}
                if f["status"] != "FINISHED":
                    r["status"] = "FORECAST_" + str(f["status"])
            else:
                r["status"] = "NO_DATE_OR_NUMBER_COLUMN"
        results.append(r)
        fc = r.get("forecast") or {}
        print(f"  {'ok ' if r['status'] == 'OK' else 'XX '} [{r['seconds'] + fc.get('seconds', 0):>3}s] forecast {q}  ->  "
              f"{r['status']} {r['row_count']} rows, {freq} x{periods} on {fc.get('target_column')} "
              f"{(fc.get('error') or r.get('error') or '')}", flush=True)

    kept = [r for r in results if r.get("verified")]
    fc_ok = sum(r["level"] == "forecast" and r["status"] == "OK" for r in results)
    out = HERE / "output" / f"demo_threads_{key}.json"
    out.parent.mkdir(exist_ok=True)
    for r in results:
        r.pop("all_rows", None)  # keep the report small; the sample in "rows" stays
    out.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    levels = {lv: sum(r["level"] == lv for r in kept) for lv in ("easy", "medium", "complex")}
    print(f"  {len(kept)} verified threads kept ({levels['easy']} easy, {levels['medium']} medium, "
          f"{levels['complex']} complex), {sum(r.get('verified') is False for r in results)} rejected, "
          f"{fc_ok}/{len(forecasts)} forecasts (details: {out.name})")
    return {"ok": len(kept), "total": sum(not g.get("spare") for g in graded), "forecasts": fc_ok}


def main() -> int:
    p = argparse.ArgumentParser(description="Build the KDAPT industry demo ModelSets.")
    p.add_argument("--verticals", default="all", help=f"comma list of {', '.join(VERTICALS)} or 'all'")
    p.add_argument("--steps", default=",".join(STEPS), help=f"comma list of {', '.join(STEPS)}")
    p.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.date.today(),
                   help="demo date the data is generated for (default today)")
    p.add_argument("--reset", action="store_true", help="drop and regenerate existing demo schemas")
    p.add_argument("--recreate-modelset", action="store_true",
                   help="delete and recreate existing ModelSets (needed after table changes)")
    p.add_argument("--fresh", action="store_true",
                   help="threads step: delete every thread in the ModelSet before asking")
    args = p.parse_args()

    keys = list(VERTICALS) if args.verticals == "all" else args.verticals.split(",")
    steps = args.steps.split(",")
    unknown = [k for k in keys if k not in VERTICALS] + [s for s in steps if s not in STEPS]
    if unknown:
        p.error(f"unknown vertical/step: {unknown}")
    keys = [k for k in keys if (VERTICALS[k].path / "knowledge.py").exists()
            or print(f"skipping {k}: {VERTICALS[k].folder}/ not built yet")]

    w = WrenClient() if set(steps) & {"setup", "knowledge", "check", "threads"} else None
    summary, thread_summary = {}, {}
    for key in keys:
        v = VERTICALS[key]
        print(f"\n=== {key}: {v.model_set} ===")
        if "generate" in steps:
            step_generate(key, v, args)
        if w is not None:
            ms = w.find_model_set(v.model_set)
            if "setup" in steps:
                ms = step_setup(key, v, args, w)
            if ms is None:
                print("  no ModelSet yet - run the setup step first")
                continue
            w.use(ms)
            try:
                if "knowledge" in steps:
                    step_knowledge(key, v, w)
                if "check" in steps:
                    summary[key] = step_check(key, v, w)
                if "threads" in steps:
                    thread_summary[key] = step_threads(key, v, w, fresh=args.fresh)
            except WrenError as exc:
                print(f"  ERROR: {exc}")
    if summary:
        print("\nDemo question check:", ", ".join(f"{k} {s['ok']}/{s['total']}" for k, s in summary.items()))
    if thread_summary:
        print("Saved threads:", ", ".join(f"{k} {s['ok']}/{s['total']}" for k, s in thread_summary.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
