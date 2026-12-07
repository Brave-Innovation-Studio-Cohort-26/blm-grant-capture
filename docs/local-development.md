# Local development

> **Document control** — Last verified: 2026-11-17 | Applicable revision: `851b648` (source baseline; no release version is declared) | Audience: developers setting up the project locally | Owner: developer experience owner (individual/contact to be designated).

## Prerequisites

- Python 3.12 (default development version). CI is configured to test Python 3.12–3.14; support on 3.13 and 3.14 remains provisional until those matrix jobs pass.
- Node.js 20 or later
- PostgreSQL for API and integration tests
- Supabase project credentials for auth and hosted database workflows
- Gmail OAuth credentials only for live ingestion

## Setup

```powershell
cd dashboard
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Start the API:

```powershell
py -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://127.0.0.1:8000/`.

## Environment variables

| Variable | Required | Purpose |
| --- | --- | --- |
| `API_DATABASE_URL` | API and database workflows | Web API SQLAlchemy connection |
| `WORKER_DATABASE_URL` | Worker and ingestion workflows | Worker SQLAlchemy connection |
| `SUPABASE_URL` | Authentication | Supabase Auth project URL |
| `SUPABASE_ANON_KEY` | Authentication | Supabase Auth anon key |
| `CRON_SECRET` | Scheduled ingestion | Bearer secret; minimum 32 characters |
| `AUTH_COOKIE_SECURE` | Production | Set `true` in production; `false` only for local HTTP |
| `CORS_ORIGINS` | Separate frontend origins | Comma-separated exact origins |
| `GMAIL_CLIENT_ID` | Gmail ingestion | OAuth client ID |
| `GMAIL_CLIENT_SECRET` | Gmail ingestion | OAuth client secret |
| `GMAIL_REFRESH_TOKEN` | Gmail ingestion | Gmail refresh token |
| `GMAIL_LABEL` | Optional | Gmail label; default `opportunities` |
| `GMAIL_SCAN_MAX_PAGES` | Optional | Maximum scan pages; default 10 |
| `GMAIL_BATCH_SIZE` | Optional | Maximum messages per worker invocation; default 5, maximum 20 |
| `GMAIL_BATCH_TIME_BUDGET_SECONDS` | Optional | Stop starting additional messages after this many seconds; default 240, maximum 270 |
| `LLM_PROVIDER` | Optional | `claude`, `gemini`, or `ollama`; default `claude` |
| `ANTHROPIC_API_KEY` | Claude extraction | Anthropic API key |
| `ANTHROPIC_MODEL` | Optional | Default `claude-opus-5-5` |
| `ANTHROPIC_EFFORT` | Optional | `low`/`medium`/`high`/`xhigh`/`max`; default `high` |
| `GEMINI_API_KEY` | Gemini extraction | Gemini API key |
| `GEMINI_MODEL` | Optional | Default `gemini-2.5-flash` |
| `OLLAMA_URL` | Ollama extraction | Ollama base URL |
| `OLLAMA_MODEL` | Ollama extraction | Ollama model |
| `OLLAMA_CONTEXT` | Optional | Ollama context size |
| `OLLAMA_TIMEOUT` | Optional | Timeout in seconds |
| `SUPABASE_STORAGE_BUCKET` | Attachment storage | Private storage bucket |
| `SUPABASE_S3_ENDPOINT` | Attachment storage | S3-compatible endpoint |
| `SUPABASE_S3_ACCESS_KEY` | Attachment storage | Storage access key |
| `SUPABASE_S3_SECRET_KEY` | Attachment storage | Storage secret key |
| `SUPABASE_S3_REGION` | Optional | Default `us-east-1` |
| `LOG_LEVEL` | Optional | Python log level; default `INFO` |

Never commit real credentials. `.env` is excluded from source control. Keep separate local, staging, and production credentials; never point local test commands at shared or production databases.

## Database setup

Apply `dashboard/supabase/schema.sql`, then the numbered migrations in `dashboard/supabase/migrations/` in order.


## Run the worker locally

From the `dashboard` directory, after configuring Gmail, LLM, storage, and worker database settings:

```powershell
py app/run_worker.py
```

The worker processes a bounded batch (default up to 5 messages) and stops starting new messages at the configured time budget. For ordinary development, use fixtures and tests rather than a live Gmail mailbox. A live run writes raw email and attachments to the configured private Supabase Storage bucket and persists opportunities to the worker database.

## Local dashboard and API

The static dashboard is served by FastAPI at `http://127.0.0.1:8000/`. Interactive API documentation is available at `http://127.0.0.1:8000/docs`. The API uses the read-only database URL; mutation routes and the worker use the separate worker database URL.

## Pull request workflow

- Use `ez-v2-review` as the implementation/source-of-truth branch.
- Use `dev-review` as the staging branch.
- Create a focused feature branch from the current source-of-truth commit and open a PR targeting `ez-v2-review`.
- Do not push feature work directly to either shared branch.
- Merge only after required CI checks and review pass; deploy to staging separately and verify the deployed commit SHA before production consideration.
