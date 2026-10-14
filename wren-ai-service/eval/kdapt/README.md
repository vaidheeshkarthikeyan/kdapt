# KDAPT Retrieval-Quality Eval Harness

A deterministic, zero-dependency evaluator for measuring **how many of the right tables the retrieval pipeline surfaces** for a given natural-language question.

This is **Batch 0** of the Qdrant retrieval redesign. Every later improvement (raising `table_retrieval_size`, FK-graph expansion, hybrid search, HyDE, etc.) gets compared back against this baseline.

## What it measures

For each test question, the harness:

1. Sends the question to `/v1/asks` on a running `wren-ai-service`.
2. Polls `/v1/asks/{query_id}/result` until status reaches `planning` — at that point the pipeline has populated `retrieved_tables` ([wren-ai-service/src/web/v1/services/ask.py:399](../../src/web/v1/services/ask.py#L399)).
3. **Cancels the request** before SQL generation runs, so each question is cheap (no SQL-gen LLM call).
4. Compares the retrieved table set against the hand-curated `required_tables` / `optional_tables` in the test dataset.

### Metrics

For each question:

- **recall** = `|retrieved ∩ required| / |required|`   — *did we get every table needed to answer?*
- **precision** = `|retrieved ∩ (required ∪ optional)| / |retrieved|`   — *was retrieval focused, or did it dump everything?*
- **F1** of the two.
- **passed** = recall == 1.0
- **critical_miss** = recall < 0.5

Aggregated by tier (easy / medium / hard / very_hard) and overall.

These are **deterministic set comparisons** — no LLM-as-judge. Different runs on the same retrieval config will produce identical metrics, which is the whole point: it lets us A/B compare retrieval variants without LLM-judge noise.

## What it does *not* measure

- SQL correctness — out of scope. If the right tables make it to the LLM, that's a *necessary* condition for correct SQL; correctness is a separate downstream concern.
- Retrieval *before* the column-pruner runs. The `retrieved_tables` field reflects the final list passed to SQL generation, after any LLM-based pruning. To compare retrieval-only behavior, run with `--enable-column-pruning` off (the default).

## Prerequisites

1. **`wren-ai-service` running** at a known URL (default `http://localhost:5555` — confirm with `docker ps`).
2. **Your AX2014 project indexed** — the test set assumes the `KDAPT_AX2014_DB_v2` schema is loaded into Qdrant. If you haven't indexed it yet, the retrieval will return empty / wrong tables and every question will fail.
3. **Python 3.11+** (uses stdlib `tomllib`). No `pip install` needed.

### Finding your `mdl_hash`

The `mdl_hash` identifies a specific indexed project (MDL) version. The most reliable source is the wren-ui deploy log:

```bash
docker logs axmodel-wren-ui-1 --tail 2000 2>&1 | grep -E "Deploy wren AI success, hash:" | tail -1
```

You'll see a line like `Wren AI: Deploy wren AI success, hash: fa1c3bd9...` — that's the currently-active hash. Re-running this after every model re-deploy gives you the latest.

You can also cross-check on the AI service side:

```bash
docker logs axmodel-wren-ai-service-1 --since 5m 2>&1 | grep "semantics-preparations/" | tail -1
```

The hash in the URL is the one wren-ui is currently polling against.

| Container | Default port (host) |
|---|---|
| `axmodel-wren-ai-service-1` | `5555` |
| `axmodel-wren-ui-1` | `3000` |
| `axmodel-qdrant-1` | not exposed (internal) |
| `axmodel-prompt-edit-1` | `8081` |

## Running

```bash
cd wren-ai-service/eval/kdapt

python run_retrieval_eval.py \
    --mdl-hash YOUR_MDL_HASH_HERE \
    --project-id YOUR_PROJECT_ID \
    --tag batch0-baseline
```

Both `--mdl-hash` and `--project-id` are required. **`project_id` is the KDAPT multi-model isolation key** ([db_schema_retrieval.py:153-158](../../src/pipelines/retrieval/db_schema_retrieval.py#L153-L158) refuses to retrieve without it — by design, to prevent cross-project leakage). Find your project_id with:

```bash
docker logs axmodel-wren-ai-service-1 --tail 500 2>&1 | grep "project_id=" | tail -3
```

You'll see lines like `[ask] query_id=... project_id='7' ...` — that integer-as-string is what you want.

For your current deployment that's:

```bash
python run_retrieval_eval.py \
    --mdl-hash fa1c3bd922a009b48c8e8d271d1e93ae036e7096 \
    --project-id 7 \
    --tag batch0-baseline
```

(Re-run the `docker logs ... | grep "Deploy wren AI success"` one-liner above if you re-deploy the model.)

Common options:

| Flag | Default | What it does |
|---|---|---|
| `--dataset` | `datasets/ax2014_v1.toml` | Which test set to run |
| `--service-url` | `http://localhost:5556` | wren-ai-service base URL |
| `--mdl-hash` | *required* | mdl_hash of the indexed project |
| `--project-id` | *required* | KDAPT multi-model isolation key (for AX2014, `7`) |
| `--enable-column-pruning` | off | Turn on LLM column pruning (matches `config.yaml` flag) |
| `--tag` | `run` | Short label for this run (folder name suffix) |
| `--only` | *all* | Run a subset: `--only q01,q12,q19` |
| `--max-wait-s` | `120` | Per-question polling timeout |

## Output

Each run creates `outputs/{TIMESTAMP}_{TAG}/` with:

- `results.json` — full per-question data (retrieved tables, scores, errors, run config). **This is what you diff between runs.**
- `report.md` — human-readable summary with per-tier metrics and a "Failures" section.
- `raw_responses.jsonl` — line-per-question log written as the run progresses (useful if a run crashes mid-way).

The console output looks like:

```
OK [ 1/19] q01 easy      recall=1.00 prec=1.00 req= 1 got= 8 t=2.3s
OK [ 2/19] q02 easy      recall=1.00 prec=0.50 req= 1 got= 2 t=1.9s
...
-- [12/19] q12 hard      recall=0.78 prec=0.40 req= 9 got=10 t=3.1s
!! [19/19] q19 very_hard recall=0.21 prec=0.90 req=43 got=10 t=2.8s

OVERALL: n=19  recall=0.62  precision=0.65  f1=0.62  pass=0.42  critmiss=0.21
```

Legend: `OK` = recall 1.0, `--` = partial, `!!` = critical miss (recall < 0.5).

## The test set: `datasets/ax2014_v1.toml`

19 hand-curated questions across four tiers (5 easy / 6 medium / 5 hard / 3 very_hard), authored from the FK-component groupings in [`DBaccess/output/v2_groupings.txt`](../../../DBaccess/output/v2_groupings.txt). Each question has:

- `required_tables` — must appear in retrieval for the answer to be possible (recall denominator).
- `optional_tables` — reasonable to retrieve but not required (kept out of the "extraneous" set so they don't punish precision).
- `notes` — why this question is in the set and what it stresses.

The flagship is **`q19`**, which targets exactly the 43-table `InventTable` component — the explicit goal of the retrieval redesign. With the current `table_retrieval_size=10` ([docker/config.yaml#L189](../../../docker/config.yaml#L189)) it should score ~10/43 ≈ 0.23 recall. That number is the baseline we beat.

The "narrow" hard question **`q16`** ("Open AR balance per customer") is the precision stress test: only 3 tables are required, but a naive retriever pulls many customer-adjacent tables. If raising `table_retrieval_size` to 50 hurts q16's precision without an LLM-based table-selector to compensate, that's a tell.

## Workflow: comparing runs

The intended use is:

```bash
# 1. Capture today's baseline
python run_retrieval_eval.py --mdl-hash $HASH --tag batch0-baseline

# 2. Apply Batch 1 changes (config-only):
#    table_retrieval_size: 10 -> 50
#    enable_column_pruning: false -> true
#    (edit docker/config.yaml, restart wren-ai-service)

# 3. Re-run
python run_retrieval_eval.py --mdl-hash $HASH --tag batch1-config-bumps --enable-column-pruning

# 4. Diff the two results.json files (or eyeball the report.md per-tier tables)
```

`results.json` is the durable record — keep one per batch in `outputs/` and you have a clean retrieval-quality history of every change.

## Editing the test set

The TOML is intentionally easy to edit by hand. To add a question:

```toml
[[questions]]
id              = "q20"
tier            = "medium"            # easy | medium | hard | very_hard
domain          = "..."
question        = "Plain English question."
required_tables = ["TableA", "TableB"]
optional_tables = ["TableC"]          # optional — soften precision
notes           = "Why this question is in the set."
```

Table names are normalized for comparison (case-insensitive, schema prefix stripped), so `"AX_DB.CustTable"` and `"custtable"` match.

## Known limitations

- **End-to-end ask path is used**, so questions still pay for: rephrasing, intent classification, historical-question retrieval, and the column pruner if enabled. That's ~3–8s/question. If we ever want a sub-second tight loop, the next step is a library-direct mode that calls `DbSchemaRetrieval.run()` without the surrounding pipeline.
- **Ground truth is human judgment**, and 19 questions is a small sample. Treat the per-tier averages as directional signal, not statistical evidence. Add more questions over time.
- **No multi-turn / follow-up coverage** in v1 of the dataset. Easy to add via the `histories` field of `/v1/asks` if needed.
