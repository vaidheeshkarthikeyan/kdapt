---
description:
alwaysApply: true
---

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Repo Is

This is **KDAPT's fork of WrenAI** — an open-source GenBI (Generative Business Intelligence) agent. The fork adds custom "Smart Charts" (ECharts/Visx), Oracle database support, an externalized prompts system, a prediction service, and a live prompt-editing UI.

The system is multi-service and runs entirely via Docker Compose in production. The `docker/` directory contains the primary compose file.

---

## Services

| Service                    | Technology                             | Purpose                                  |
| -------------------------- | -------------------------------------- | ---------------------------------------- |
| `wren-ui`                  | Next.js 14, Apollo GraphQL, Ant Design | Web frontend                             |
| `wren-ai-service`          | Python FastAPI, Haystack, Hamilton     | AI/LLM orchestration                     |
| `wren-engine`              | Java (Trino parser) / Rust             | MDL semantic SQL rewriting               |
| `ibis-server`              | Python, Ibis                           | Data source execution (Oracle, PG, etc.) |
| `qdrant`                   | Qdrant                                 | Vector store for RAG                     |
| `prompt-edit`              | Web UI                                 | Live editing of LLM prompts (port 8081)  |
| `kdapt-prediction-service` | Python, gRPC                           | ML time-series forecasting               |
| `postgres-kdapt`           | PostgreSQL                             | Stores kdapt metadata                    |
| `kdapt-auth`               | Python FastAPI, JWT, Postgres          | Identity provider (signup/login/JWT) for multi-user/RBAC (port 8090) |

---

## Running the Stack

From the `docker/` directory:

```bash
# Copy and configure env
cp .env.example .env           # edit with LLM API key etc.
cp config.example.yaml config.yaml  # edit LLM provider config

# Start all services
docker-compose --env-file .env up -d

# Stop all services
docker-compose --env-file .env down

# View logs for a specific service
docker-compose logs -f wren-ai-service
docker-compose logs -f wren-engine
docker-compose logs -f ibis-server
```

> **Critical**: The compose file uses locally-built Oracle-patched images (`wren-engine:Oracle21`, `wren-engine-ibis:Oracle21`). These must be built locally before first use via `rebuild_wren_engine_oracle.bat`.

---

## wren-ui (Next.js Frontend)

Requires Node 18, uses Yarn 4.

```bash
cd wren-ui

yarn                    # install deps
yarn migrate            # run DB migrations (SQLite by default)
yarn dev                # dev server at http://localhost:3000

yarn test               # run Jest unit tests
yarn test -- --testPathPattern=path/to/test  # run a single test file
yarn lint               # tsc type check + eslint
yarn generate-gql       # regenerate GraphQL types from schema
yarn rollback           # rollback last migration
```

The UI defaults to SQLite. For PostgreSQL, set `DB_TYPE=pg` and `PG_URL=postgres://...`. **In the Docker stack wren-ui uses PostgreSQL** (since 2026-10-15): database `wren_ui` in the `postgres-kdapt` container (`kdapt-auth` uses the separate `kdapt` database there). Migrations run automatically at container start. The one-time SQLite → PG copy tool is `docker/migrate/sqlite_to_pg.py`; the pre-switch SQLite file is kept in the `data` volume for rollback (`DB_TYPE: sqlite`).

**Feature flags** are passed as `NEXT_PUBLIC_*` env vars (and build args):

- `NEXT_PUBLIC_NEW_CHARTS_TAB_ENABLED` — shows Smart Charts tab
- `NEXT_PUBLIC_SMART_CHARTS_ENABLED` — enables the Ant Design Plots smart-chart renderer (pre-2026-04 this was `NEXT_PUBLIC_SMART_CHARTS_VISX_ENABLED` when the renderer was Visx)
- `NEXT_PUBLIC_SMART_CHARTS_GEO_ENABLED` — enables geo/choropleth maps
- `NEXT_PUBLIC_SMART_CHARTS_DEBUG` — logs chart selection events to console

---

## wren-ai-service (Python AI Service)

Requires Python 3.12, Poetry 1.8.3, and `just` (task runner).

```bash
cd wren-ai-service

poetry install          # install deps
just init               # generate .env.dev and config.yaml
just up                 # start Qdrant + supporting containers
just start              # run the FastAPI service locally

just test               # run all tests
just down               # stop containers
```

API docs are available at `http://localhost:5556` when running locally.

---

## wren-engine (Java/Rust)

The Java legacy engine lives inside `wren-engine/wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0/wren-core-legacy/`.

```bash
# Run a specific Java test
cd wren-engine/wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0/wren-core-legacy
mvn test -Dtest=TestOracleFetchSyntax

# Run all tests
mvn test
```

---

## Architecture: Request Flow

```
Browser → wren-ui (Next.js + Apollo GraphQL)
               ↓
         wren-ai-service (FastAPI)
          ├── Qdrant (vector search for schema/SQL)
          └── LLM (text-to-SQL, chart gen, etc.)
               ↓
         wren-engine (Java — MDL semantic SQL rewriting)
               ↓
         ibis-server (Python — executes SQL on data source)
               ↓
         Oracle / PostgreSQL / etc.
```

### wren-ai-service Internal Structure

The AI service has four layers (defined in `wren-ai-service/src/`):

1. **API routers** (`web/v1/routers/`) — FastAPI endpoints. All heavy ops use `background_tasks`; clients poll for completion.
2. **Services** (`web/v1/services/`) — Business logic composition (e.g., `AskService`, `ChartService`).
3. **Pipelines** (`pipelines/`) — Hamilton DAG-based RAG pipelines, split into `indexing/`, `retrieval/`, and `generation/`.
4. **Providers** (`providers/`) — Adapters for LLMs, embedders, Qdrant, and the Wren engine.

Startup wires everything in `globals.py` → `create_service_container()`.

### wren-ui Internal Structure

- `src/apollo/server/` — GraphQL server (resolvers, services, repositories)
- `src/apollo/client/graphql/` — Generated Apollo client hooks (from `yarn generate-gql`)
- `src/components/pages/home/promptThread/` — Chat/query UI components
- `src/pages/api/` — Next.js API routes (including `v1/geocode.ts`, `v1/export_csv.ts`)
- `src/apollo/server/backgrounds/` — Background polling trackers for async AI tasks

---

## KDAPT-Specific Features

### Smart Charts ("New Charts")

A parallel chart system alongside upstream's Vega-Lite charts. Key files:

- **AI**: `wren-ai-service/src/pipelines/generation/new_chart_generation.py` and `new_chart_adjustment.py`
- **AI routers**: `wren-ai-service/src/web/v1/routers/new_chart.py` and `new_chart_adjustment.py`
- **UI component**: `wren-ui/src/components/pages/home/promptThread/NewChartAnswer.tsx`
- **UI chart renderer**: `wren-ui/src/components/pages/home/promptThread/VisxSmartChart.tsx`
- **DB schema**: `wren-ui/migrations/20260214100000_add_new_chart_detail_to_thread_response.js` (adds `new_chart_detail` column)

The pipeline returns ECharts `option` JSON plus optional `geo_mapping` for geographic data. The UI handles geo point and choropleth resolution via `/api/v1/geocode`.

### Externalized Prompts System

All LLM system prompts live as `.txt` files under `prompts2/generation/`, which is the folder the Docker stack mounts into wren-ai-service and prompt-edit. `prompts/` is an older copy that nothing mounts; keep it in sync or ignore it. Edit the `.txt` files and restart wren-ai-service (`PROMPT_RELOAD_ALWAYS` is `false` in compose; set it to `true` to skip restarts during development). `prompts2/generation/sql/text_to_sql_rules.txt` holds engine-driven rules (since 2026-11-15): never generate date lists (`generate_series`/`sequence` fail in wren-engine; build periods from the data and self-join for year-over-year), and keep amounts and percentages numeric (no `CONCAT(x,'%')`; percentages 0–100 with a `_pct` alias, which the UI renders with a % sign).

Pattern for adding a new prompt to a pipeline:

```python
from src.utils.prompt_loader import load_prompt

_FALLBACK = """..."""  # hardcoded backup

system_prompt = load_prompt("generation/my_prompt_system.txt", fallback=_FALLBACK)
```

The `prompt-edit` service (port 8081) provides a browser UI for editing these files live.

### Oracle Support

Custom Oracle patches applied to `wren-engine`. The key fixes are in:

- `ibis-server/app/model/metadata/oracle.py` — Oracle metadata queries
- `wren-core-legacy/.../sqlrewrite/WrenPlanner.java` — SQL transformation logging
- `prompts2/generation/sql/text_to_sql_rules.txt` — Oracle-specific SQL rules for the LLM

See `ORACLE_NESTED_SELECT_FIX.md` and `ORACLE_FIX_SUMMARY_V2.md` for current status.

---

## Important Configuration Notes

- `docker/config.yaml` — LLM provider and pipeline config for the AI service
- `docker/.env` — Ports, API keys, platform settings
- The AI service source (`wren-ai-service/src`) is **hot-mounted** in Docker, so Python code changes are reflected without rebuild. Restart the container to pick up changes.
- Prompt files (`prompts2/`) are also hot-mounted. With `PROMPT_RELOAD_ALWAYS=true`, prompts reload on every request.
- Setting `PROMPT_LOG_ENABLED=true` and `PROMPT_LOG_DIR` in the AI service env logs all LLM prompts/responses to disk.
- **Authentication** (`AUTH_REQUIRED=true` since 2026-10-15): kdapt-auth issues JWTs; accounts are limited to `ALLOWED_EMAIL_DOMAINS` (karyatech.com) and are invite-only (`ALLOW_SELF_SIGNUP=false` — admins add users in Settings → Users & Roles). The bootstrap admin comes from `KDAPT_AUTH_BOOTSTRAP_ADMIN_*` and is create-only. In wren-ui every GraphQL root field except `login/signup/logout/me` is guarded in `resolvers.ts` (`requireAuthenticated`); GraphQL takes the **bearer header only**, while REST/stream/download routes under `pages/api/` are wrapped in `withAuth()` (`src/apollo/server/utils/requestAuth.ts`) and also accept the HttpOnly `kdapt_session` cookie set at login (EventSource and download links can't send headers). New API routes must be wrapped in `withAuth`. Browser calls to those routes that can't send the `x-model-set-id` header (EventSource, download links, plain `fetch`) must wrap the URL in `withModelSetParam()` (`src/utils/auth.ts`). Otherwise the server falls back to the account's last-active ModelSet, and a non-admin without one gets 403. This stuck answers in STREAMING until 2026-11-15. **Internal callers**: wren-ai-service calls back into wren-ui GraphQL (`previewSql` SQL dry runs, startup `deploy`) with the `X-Internal-Token` header (`INTERNAL_API_TOKEN` in `.env`); only operations in `INTERNAL_SERVICE_OPERATIONS` (`requestScope.ts`) accept it — add any new service-to-service operation there or it fails with "Please sign in to continue". A non-admin with no role on the active ModelSet has **no** permissions when auth is on. `NEXT_PUBLIC_AUTH_REQUIRED` / `NEXT_PUBLIC_ALLOW_SIGNUP` are baked at build time — rebuild wren-ui after changing them. Internal service ports publish on `INTERNAL_BIND_ADDRESS` (default 127.0.0.1). **SSO**: `AUTH_PROVIDERS=local,microsoft,google` (runtime, kdapt-auth restart only); OIDC logic lives in `kdapt-auth/app/sso.py` (tests: `kdapt-auth/tests/`), browser redirects in `wren-ui/src/pages/api/auth/sso/` (callback hands the token to `/login#sso=…`). Microsoft is pinned to the karyatech.com tenant, Google to the Workspace `hd` claim; first SSO sign-in auto-provisions a no-access account (`SSO_AUTO_PROVISION`). HTTPS: optional Caddy service (`--profile proxy`, `docker/caddy/Caddyfile`) or the server's nginx (`docker/nginx/kdapt.conf.example`); setup steps in `docker/SSO_AND_HTTPS.md`. **Roles** (since 2026-11-15), per ModelSet: EXPLORER = view + ask (browse everything, ask questions and explore answers; follow-ups only on their own threads), ANALYST = + analyze (dashboards, saved reports/drill-downs/full reports, report templates, edit SQL, Supply Chain re-plan), MODELER = + model (Modeling, Knowledge, deploy, saved models, API history), ADMIN = + admin (users, data sources, ModelSets). Every GraphQL root field is mapped in `wren-ui/src/apollo/server/utils/operationPermissions.ts` and enforced in `resolvers.ts`. A test fails if a schema operation is unmapped, and unmapped operations fall back to admin-only. Threads have an owner (`thread.created_by_user_id`); only the owner or an admin may rename or delete one, and threads created before ownership existed are admin-managed. The UI reads `myAccess` (ModelSet context `useAccess().can(...)`) and `Thread.canManage/canEdit` to hide controls; the server enforces the rules regardless. Test logins: two each of `*.analyst@` / `*.explorer@` / `*.modeler@karyatech.com` on the four demo ModelSets.
- **Industry demo data** (since 2026-11-14): four demo ModelSets built by `DBaccess/build_demo.py` (generate → setup → knowledge → check → threads) on the local `demo-db` container, database `kdapt_demo`, one schema per imitated ERP. They are Manufacturing (`ax_mfg`, Dynamics AX-style), Wholesale (`sage` + `kdapt_plan`, the Control Tower), Retail (`sapb1_retail`, SAP B1) and Hospitality (`opera` + `simphony` + `sapb1_hotel`, with cross-system FKs). Each `DBaccess/<folder>/` has `catalog.py`, `generate.py` (seeded, `--as-of`, aborts if its planted storylines don't land) and `knowledge.py` (instructions, verified SQL pairs, 10 demo questions, about 10 graded easy/medium/complex questions saved as answered threads in the ModelSet; each has a reference query and is kept only if the AI's result matches it, checked by `DBaccess/demo_common/verify.py`; `--steps threads --fresh` rebuilds them); the presenter guide is `DBaccess/DEMO_PLAYBOOK.md`. Shared helpers live in `DBaccess/demo_common/`; `wren.py` logs in, encrypts data-source passwords like `encryptor.ts` and always sends `x-model-set-id`. Generators write as `demo_owner` (host port `DEMO_DB_PORT`, default 5433); wren-ui reads as `demo_reader`, which also owns `kdapt_plan` (Control Tower planning runs) and needs REFERENCES grants (`docker/demo-db/roles.sql`), otherwise ibis sees no FKs and relationships come out empty. When the AI replaces part of an answer with `CAST(NULL ...)` placeholders, add a curated KPI view (e.g. `ax_mfg.v_work_center_oee_weekly`, `sapb1_hotel.v_outlet_food_cost_monthly`) rather than more prompt text. `supply-planner` code is baked into its image: rebuild it after changing `supply-planner/app`.
- **LLM models** (2026-11-14): all `docker/config.yaml` tiers use `gpt-6-luna` (OpenAI retired `gpt-4.1-nano`). gpt-6 rejects `max_tokens` (use `max_completion_tokens`) and any non-default temperature, and this litellm version blocks `reasoning_effort` for it. Answers take about 15–40 s (complex ones up to about 90 s).
- **Forecasts** (`darts-prediction`, Forecast tab; fixed 2026-11-14): the image pins `numpy<2`, so `pyarrow` must stay `<20` (`darts-prediction-library/requirements.txt`). Newer pyarrow breaks every model import with "pyarrow requires NumPy 2.0". Rebuild with `docker compose build darts-prediction` after changing its code; it is not hot-mounted. Weekly series: the UI sends `W` (= W-SUN) but SQL weeks start on Monday, so `load_data` anchors `W` on the data's weekday. A forecast question must return one date column and one number per complete period. **Generated SQL LIMITs**: `remove_limit_statement` (`wren-ai-service/src/core/engine.py`) strips only the trailing top-level LIMIT. Before 2026-11-14 it removed LIMITs inside CTEs and subqueries too, which silently changed answers.
- **Drilldown / Full Report row cache** (`fullReportRowsCache` in `wren-ui/src/apollo/server/services/askingService.ts`) holds the up-to-25,000-row result set **in-process, in-memory** keyed by `responseId`. It is **single-replica only** — scaling `wren-ui` horizontally makes each replica keep its own copy (SQL re-runs per replica). Cap is `MAX_FULL_REPORT_ROWS` (default 25000); TTL is `FULL_REPORT_CACHE_TTL_MS` (env, ms, default 10 min). The rows are never persisted to a DB — only drilldown *config* lives in `thread_response.drill_down_detail`. Opening a **saved** drilldown restores the saved pivot config via `restoreThreadResponseDrillDown` (pure DB write, no LLM call).
