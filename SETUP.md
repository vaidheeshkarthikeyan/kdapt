# KDAPT Setup Guide (Windows, Docker, Gemini)

A complete walkthrough: from a fresh clone to a working KDAPT with the demo databases loaded.
Commands are PowerShell. Paths assume the repo is at `C:\Users\<you>\Development\AI\KDAPT_2.0\kdapt`.

**What you get:** `wren-ui` (web app, port 3000), `wren-ai-service` (LLM / text-to-SQL, 5555), `kdapt-auth` (login and roles, 8090), `wren-engine` + `ibis-server` (query engine), `qdrant` (vector store), `postgres-kdapt` (app metadata), `demo-db` (demo data, host port from `DEMO_DB_PORT`), plus `darts-prediction`, `supply-planner` and `prompt-edit`.

---

## Part 1. Prerequisites

| Need | Notes |
| --- | --- |
| Docker Desktop (Compose v2) | Give it at least 8 GB RAM (Settings, Resources). Turn on the WSL 2 backend. |
| Git | |
| Python 3.10+ | Only for loading the demo data (Part 6). |
| Gemini API key | Create one in [Google AI Studio](https://aistudio.google.com/apikey). OpenAI also works (see 4b). |
| Free ports | 3000, 5555, 8090, 8080, 8081, 8100, plus your `DEMO_DB_PORT`. |

The first build downloads and builds several images and can take 15 to 40 minutes.

## Part 2. Get the code

```powershell
git clone https://github.com/vaidheeshkarthikeyan/kdapt.git
cd kdapt
```

**Windows line endings (important).** Git on Windows may convert `*.sh` files to CRLF. Linux containers cannot run them, and `wren-ai-service` then crash-loops with `exec /app/entrypoint.sh: no such file or directory`. The repo's `.gitattributes` forces LF for `*.sh`, so a fresh clone is fine. If you cloned earlier, convert them from the repo root:

```powershell
Get-ChildItem -Recurse -Filter *.sh -File | Where-Object FullName -notmatch 'node_modules' | ForEach-Object { $t = [IO.File]::ReadAllText($_.FullName); [IO.File]::WriteAllText($_.FullName, ($t -replace "`r`n","`n")) }
```

## Part 3. Configure `docker\.env`

```powershell
cd docker
Copy-Item .env.example .env
notepad .env
```

`.env.example` is only a template and is committed to git. Real values go in `.env` (gitignored). **Never put keys in `.env.example`.**

Set these:

| Variable | Value |
| --- | --- |
| `GEMINI_API_KEY` | Your Gemini key (leave `OPENAI_API_KEY` empty when using Gemini). |
| `AUTH_REQUIRED` | `true` (login enforced). **Required for the demo-data builder in Part 6.** It is baked into the UI at build time, so rebuild `wren-ui` if you change it later. |
| `JWT_SECRET` | Long random string: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `INTERNAL_API_TOKEN` | Another long random string (required when `AUTH_REQUIRED=true`). |
| `KDAPT_AUTH_BOOTSTRAP_ADMIN_EMAIL` and `..._PASSWORD` | Your first admin login. Created on first start only. Changing the password here later does not reset it. |
| `DEMO_DB_PASSWORD` and `DEMO_READER_PASSWORD` | Any passwords. `demo_owner` (the generators) and `demo_reader` (the UI) use them. They are applied when the `demo-db` volume is first created. |
| `DEMO_DB_PORT` | Host port for the demo database (default `5433`). If Docker later says `ports are not available ... forbidden by its access permissions`, Windows has reserved it. Pick another, for example `15433`. |

Optional: `HOST_PORT` (UI port), `PUBLIC_URL` and `AUTH_PROVIDERS` for SSO (see `docker\SSO_AND_HTTPS.md`), `USER_UUID` (telemetry id), `ALLOW_SELF_SIGNUP`.

## Part 4. Configure the LLM: `docker\config.yaml`

The AI service reads `docker\config.yaml` (mounted read-only into the container).

```powershell
Copy-Item config.example.yaml config.yaml
notepad config.yaml
```

### 4a. Gemini

1. Replace the `type: llm` block (the first block) with Gemini models. Keep one model with `alias: default`, because every pipe uses `litellm_llm.default`:
   ```yaml
   type: llm
   provider: litellm_llm
   timeout: 120
   models:
     - alias: default
       model: gemini/gemini-2.5-flash       # use a model your key can access
       context_window_size: 1000000
       kwargs:
         max_tokens: 8192                   # Gemini 2.5 uses part of this for thinking
         n: 1
         seed: 0
         temperature: 0
     - alias: pro                           # optional: point a pipe at litellm_llm.pro
       model: gemini/gemini-2.5-pro
       context_window_size: 1000000
       kwargs: { max_tokens: 8192, n: 1, seed: 0, temperature: 0 }
   ```
   Do not use OpenAI-only settings (`max_completion_tokens`, `reasoning_effort`).
2. Replace the embedder block:
   ```yaml
   type: embedder
   provider: litellm_embedder
   models:
     - model: gemini/text-embedding-004
       alias: default
       timeout: 120
   ```
3. In the `document_store` block set the vector size to match the embedder:
   ```yaml
   embedding_model_dim: 768      # text-embedding-004 = 768; OpenAI text-embedding-3-large = 3072
   ```
4. Leave the `pipeline` section as it is. It must include every pipe the code uses, including `sql_expression`. Otherwise the AI service exits at start with `KeyError: 'sql_expression'`. `config.example.yaml` already contains it. The older files under `wren-ai-service\docs\config_examples\` do not, so always start from `docker\config.example.yaml`.

Model names change. To list the ones your key can use:
```powershell
$k = "<YOUR_KEY>"
(Invoke-RestMethod "https://generativelanguage.googleapis.com/v1beta/models?key=$k&pageSize=100").models | Where-Object { $_.supportedGenerationMethods -contains "generateContent" } | Select-Object -ExpandProperty name
```
Use the names without the `models/` prefix, and add `gemini/` in front.

### 4b. OpenAI instead

`config.example.yaml` is already set up for OpenAI (`gpt-4.1-*`, `gpt-5-*`, `text-embedding-3-large`, 3072 dimensions). Set `OPENAI_API_KEY` in `.env` and leave `config.yaml` as copied.

> Changing the embedding model later changes the vector size. Update `embedding_model_dim`, restart `wren-ai-service` and re-deploy your model in the UI.

## Part 5. Build and start the stack

Run from `kdapt\docker`:

```powershell
docker compose --env-file .env build
docker compose --env-file .env up -d
docker compose --env-file .env ps
```

### 5.1 Create the `wren_ui` database (first start only)

`wren-ui` keeps its data in a `wren_ui` database inside `postgres-kdapt`, but the Postgres container only creates `kdapt`. On a fresh install `wren-ui` restarts in a loop with `database "wren_ui" does not exist`, and http://localhost:3000 refuses connections. Create it once:

```powershell
docker exec wrenai-postgres-kdapt-1 psql -U wrenai -d kdapt -c "CREATE DATABASE wren_ui"
docker compose --env-file .env up -d --force-recreate wren-ui
```

(The container name is `<COMPOSE_PROJECT_NAME>-postgres-kdapt-1`; the project name is `wrenai` by default.) The tables are created automatically on startup.

### 5.2 Which databases exist

| Database | Server (container) | Purpose | Created by |
| --- | --- | --- | --- |
| `kdapt` | `postgres-kdapt` | Users and roles (`kdapt-auth`) | Automatically (`POSTGRES_DB`) |
| `wren_ui` | `postgres-kdapt` | UI metadata: projects, models, threads | **You, step 5.1**; tables via migrations on start |
| `kdapt_demo` | `demo-db` | Demo business data (4 industries) | Automatically (empty); data loaded in Part 6 |
| Qdrant collections | `qdrant` | Vector index of your deployed model | Created when you click **Deploy** |

### 5.3 Check that everything is healthy

```powershell
docker ps --format "table {{.Names}}\t{{.Status}}"     # nothing should say Restarting
docker logs --tail 30 wrenai-wren-ai-service-1         # expect: Application startup complete
docker logs --tail 20 wrenai-wren-ui-1                 # expect: Ready
docker logs --tail 20 wrenai-kdapt-auth-1              # expect: healthz 200 OK
```

Normal on a fresh install: `USING FALLBACK PROMPT ...`, `SQL pairs file not found`, `Langfuse client is disabled`, and `Forcing deployment ... No project found`.

### 5.4 Create the admin account

`kdapt-auth` creates the bootstrap admin on startup if it does not exist. If you set `KDAPT_AUTH_BOOTSTRAP_ADMIN_EMAIL` and `..._PASSWORD` after the first start, restart it:

```powershell
docker compose --env-file .env up -d --force-recreate kdapt-auth
```

If you changed `AUTH_REQUIRED`, rebuild the UI as well:

```powershell
docker compose --env-file .env build wren-ui
docker compose --env-file .env up -d --force-recreate wren-ui
```

### 5.5 First login

Open http://localhost:3000 and sign in with the bootstrap admin email and password. Additional users are added under **Settings, Users and Roles**.

## Part 6. Load the demo databases (optional, recommended)

This fills `kdapt_demo` with synthetic data for four industries and creates a ready-to-use ModelSet for each in the UI:

| Key | Industry | Schemas |
| --- | --- | --- |
| `mfg` | Manufacturing (Dynamics AX) | `ax_mfg` |
| `wholesale` | Wholesale (Sage) | `sage`, `kdapt_plan` |
| `retail` | Retail (SAP Business One) | `sapb1_retail` |
| `hotel` | Hospitality (Opera, Simphony, SAP B1) | `opera`, `simphony`, `sapb1_hotel` |

**Requirements:** the Docker stack is running and healthy, `AUTH_REQUIRED=true`, an admin exists (Part 5.4), and `wren-ai-service` works with your Gemini key (the build asks questions through the AI).

```powershell
cd ..\DBaccess                      # from kdapt\docker
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install psycopg2-binary pandas numpy requests
```

The scripts read `docker\.env` automatically (`DEMO_DB_HOST`, `DEMO_DB_PORT`, `DEMO_DB_PASSWORD`, and the admin login). To use a different admin, set `KDAPT_ADMIN_EMAIL` and `KDAPT_ADMIN_PASSWORD`.

`--as-of` is the demo date, normally yesterday. Start with one industry:

```powershell
# data + ModelSet only (no LLM calls), about a few minutes
python build_demo.py --verticals retail --as-of 2026-12-02 --steps generate,setup --reset
```

Then, once you see it work, run the rest. These steps call the AI and use Gemini quota:

```powershell
python build_demo.py --verticals retail --steps knowledge,check      # seed instructions + SQL pairs, ask the 10 demo questions
python build_demo.py --as-of 2026-12-02 --reset                      # everything, all four industries (about 45 min)
python build_demo.py --steps threads                                 # save example question threads (about 10 min per industry)
```

Steps run in this order: `generate`, `setup`, `knowledge`, `check`, `threads`. Each generator checks that its storylines landed and stops without committing if not. Per-industry notes are in `DBaccess\demo_*\README.md`, and the demo questions are in `DBaccess\DEMO_PLAYBOOK.md`.

If a step fails with a free-tier quota error (429), wait or use a paid key, then re-run the same command.

Connect to the demo DB directly (optional):

```powershell
docker exec -it wrenai-demo-db-1 psql -U demo_owner -d kdapt_demo
```

## Part 7. Use your own database instead

In the UI choose **Connect a data source** (Postgres, MySQL, Oracle, SQL Server, BigQuery, Snowflake, and others). From inside Docker, a database on your PC is `host.docker.internal`, not `localhost`. Then:

1. Select tables and define relationships in the modeling page.
2. Click **Deploy**. This indexes the schema into Qdrant with the Gemini embedder.
3. Ask a question on the Home page.

## Part 8. Smoke test

1. Open the demo ModelSet you built (or deploy your own model).
2. Ask: *What was our on-time delivery to customers by month?* (manufacturing) or *How are sales trending by store?* (retail).
3. Expect SQL, a result table and a chart in 15 to 50 seconds.
4. If it fails, check `docker logs -f wrenai-wren-ai-service-1` while you ask. A 404 on the model means the name is not available to your key, and a 429 is a quota limit.

## Part 9. Day-to-day commands (from `kdapt\docker`)

```powershell
docker compose --env-file .env up -d                                    # start
docker compose --env-file .env down                                     # stop (data kept)
docker compose --env-file .env logs -f wren-ai-service                  # follow logs
docker compose --env-file .env up -d --force-recreate wren-ai-service   # after editing config.yaml or .env
docker compose --env-file .env build wren-ui                            # rebuild after UI code or build-arg changes
docker compose --env-file .env down -v                                  # stop AND delete all data volumes (destructive; redo 5.1, 5.4 and Part 6)
```

Optional HTTPS reverse proxy (Caddy): `docker compose --env-file .env --profile proxy up -d`. See `SSO_AND_HTTPS.md`.

## Part 10. Troubleshooting

| Problem | Fix |
| --- | --- |
| `ports are not available ... forbidden by its access permissions` | Windows reserved the port. Change `DEMO_DB_PORT` (or the port named in the error) in `.env`. Check reserved ranges: `netsh int ipv4 show excludedportrange protocol=tcp`. |
| `localhost:3000` refused to connect | `docker ps`. If `wren-ui` is `Restarting`, run `docker logs wrenai-wren-ui-1`. Usually the missing `wren_ui` database (5.1). |
| `wren-ai-service` restarting with `exec /app/entrypoint.sh: no such file or directory` | CRLF line endings in `.sh` files. Convert to LF (Part 2) and run `docker compose --env-file .env build wren-ai-service`. |
| `wren-ai-service` exits with `KeyError: 'sql_expression'` (or another pipe) | `config.yaml` is missing a pipe. Copy it from `docker\config.example.yaml` and recreate the service. |
| `GEMINI_API_KEY` ignored | It must be in `docker\.env` (not `.env.example`). Recreate `wren-ai-service`. |
| Qdrant or dimension errors on Deploy | `embedding_model_dim` must match the embedder (768 for Gemini, 3072 for OpenAI). Fix, restart `wren-ai-service`, re-deploy. |
| Cannot sign in | Set `KDAPT_AUTH_BOOTSTRAP_ADMIN_EMAIL` and `..._PASSWORD`, then recreate `kdapt-auth` (5.4). The admin is created only if the email does not exist. |
| `build_demo.py`: "Set KDAPT_ADMIN_EMAIL and KDAPT_ADMIN_PASSWORD" or login failure | Admin not set or `AUTH_REQUIRED` is not `true`. Fix `.env`, rebuild `wren-ui` (5.4). |
| `build_demo.py`: cannot connect to the database | Stack not running, or `DEMO_DB_HOST`/`DEMO_DB_PORT`/`DEMO_DB_PASSWORD` in `.env` do not match the running `demo-db`. If you changed `DEMO_DB_PASSWORD` after the volume existed, recreate the volume: `docker compose --env-file .env down` then `docker volume rm wrenai_demo_pgdata` (check the exact name with `docker volume ls`) and `up -d`. |
| Oracle query issues | See `QUICK_START_ORACLE_DEBUG.md` and `BUILD_REQUIREMENTS.md` in the repo root. |

## Part 11. Other docs

- `docker\README.md`: services, volumes, networking
- `docker\SSO_AND_HTTPS.md`: Microsoft/Google sign-in and HTTPS
- `DBaccess\DEMO_PLAYBOOK.md`: demo script per industry
- `kdapt-prediction-service\*`: standalone prediction service docs
- `deployment\README.md`: Kubernetes
