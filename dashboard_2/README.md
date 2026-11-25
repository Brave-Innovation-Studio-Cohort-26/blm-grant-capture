# Grant Capture Dashboard 2

`dashboard_2` is a self-contained deployment that does not depend on Railway.
The dashboard, read-only API, and bounded scheduled ingestion all run through
Vercel. Supabase provides PostgreSQL, Auth, and private object storage.

The browser reads live opportunity and ingestion-run data through authenticated
API routes. Application workflows, analytics, and other demo-only screens are
hidden in live mode; append `?api=0` to open the illustrative fixture demo.

## Architecture

```text
Vercel Cron -> authenticated FastAPI handler -> bounded ingestion pipeline
                                                    |
                           +------------------------+---------------------+
                           v                                              v
                  Supabase Storage                               Supabase Postgres
                  (private source files)                       (grants + run state)

Browser -> Vercel static dashboard -> read-only FastAPI API -> grants_api
                      |
                      +-> Supabase Auth (individual user sessions)
```

The scheduled handler processes at most one message per cron invocation. Its
`grants.ingestion_runs` row is an atomic claim that provides idempotency,
retry tracking, and recovery of runs stuck in `processing` for more than
15 minutes. A failed message is eligible for retry at the next run. The
Vercel schedule runs daily at 07:00 UTC. Change the schedule in `vercel.json`
only when the Vercel plan supports the desired frequency.

The API and cron handler use separate database credentials, even though both
run in the same Vercel project. The API process does not initialize a worker
database connection. The browser receives neither database credentials nor
Supabase API keys. Login and refresh tokens are held in `HttpOnly`,
`SameSite=Strict` cookies.

## Requirements

- Python 3.12 or newer for local development.
- A Vercel project rooted at `dashboard_2`, with Cron support and the required
  function duration for ingestion.
- A Supabase project with Auth, the grants schema, a transaction pooler, and
  a private S3-compatible Storage bucket.
- Gmail read-only OAuth credentials and an Anthropic API key (Claude extraction).

## Supabase setup

1. In the Supabase SQL Editor, run [`supabase/schema.sql`](./supabase/schema.sql)
   as the project database owner. It creates the grant tables, ingestion-run
   state, database roles, and grants API read access to operational run data.
   The script does not create or alter Supabase Auth users.
2. Set unique passwords for `grants_api` and `grants_app` through Supabase role
   administration. Keep these credentials out of SQL history and source
   control.
3. Create and enable S3 compatibility for a **private** Supabase Storage
   bucket. Keep its endpoint and access credentials in Vercel's server-side
   environment only.
4. Use Supabase Auth for individual dashboard accounts. Disable public sign-up
   and invite/provision only intended reviewers through the Supabase dashboard.
   Configure the project's email/password sign-in and email-confirmation
   policy as required by the organization.
5. Use the transaction-pooler URIs from Supabase Connect (port `6543`, SSL
   required). Set `API_DATABASE_URL` to the `grants_api` URI and
   `WORKER_DATABASE_URL` to the `grants_app` URI as separate server-side Vercel
   environment variables.
6. Test the SQL bootstrap, both roles, Auth sign-in, and private bucket access
   in a non-production project before using production mail.

The dashboard API role can select opportunities, requirements, documents, and
ingestion-run status. The worker role can write those tables. The browser has
no direct database or Storage access.

## Environment variables

Copy [`.env.example`](./.env.example) to `.env` for local development. The
repository ignores `.env`.

| Variable | Vercel | Description |
| --- | ---: | --- |
| `API_DATABASE_URL` | Required | Supabase pooler URI for read-only `grants_api` |
| `WORKER_DATABASE_URL` | Required | Supabase pooler URI for write-capable `grants_app`; used only by Cron processing |
| `SUPABASE_URL` | Required | Supabase project URL for Auth |
| `SUPABASE_ANON_KEY` | Required | Supabase anon key used server-side for Auth |
| `CRON_SECRET` | Required | Random secret of at least 32 characters; Vercel sends it as a Bearer token to the scheduled route |
| `AUTH_COOKIE_SECURE` | `true` | Keep `true` in production; set `false` only for local HTTP |
| `CORS_ORIGINS` | Optional | Local dashboard origins; same-origin Vercel needs no exception |
| `GMAIL_CLIENT_ID` | Required | Google OAuth client ID |
| `GMAIL_CLIENT_SECRET` | Required | Google OAuth client secret |
| `GMAIL_REFRESH_TOKEN` | Required | Gmail read-only refresh token |
| `GMAIL_LABEL` | Optional | Gmail label; defaults to `opportunities` |
| `GMAIL_SCAN_MAX_PAGES` | Optional | Bounded scan window, 1–20 pages |
| `LLM_PROVIDER` | Optional | `claude` by default; `gemini` or `ollama` as alternatives |
| `ANTHROPIC_API_KEY` | Required | Anthropic API key used for Claude extraction |
| `ANTHROPIC_MODEL` | Optional | Defaults to `claude-opus-5-5` |
| `ANTHROPIC_EFFORT` | Optional | `low`/`medium`/`high`/`xhigh`/`max`; defaults to `high` |
| `GEMINI_API_KEY` | Optional | Gemini API credential, only when `LLM_PROVIDER=gemini` |
| `GEMINI_MODEL` | Optional | Defaults to `gemini-2.5-flash` |
| `OLLAMA_URL` | Optional | Ollama server URL when using that provider |
| `OLLAMA_MODEL` | Optional | Defaults to `llama3.1:8b` |
| `OLLAMA_CONTEXT` | Optional | Defaults to `32768` tokens |
| `OLLAMA_TIMEOUT` | Optional | Defaults to `1800` seconds |
| `SUPABASE_STORAGE_BUCKET` | Required | Private bucket name |
| `SUPABASE_S3_ENDPOINT` | Required | Supabase S3-compatible endpoint |
| `SUPABASE_S3_ACCESS_KEY` | Required | Storage access key |
| `SUPABASE_S3_SECRET_KEY` | Required | Storage secret |
| `SUPABASE_S3_REGION` | Optional | Region shown in Supabase settings |

Set production cookie security to `AUTH_COOKIE_SECURE=true`. Never add database
credentials or Storage keys to Vercel's public environment variables, static
files, or the browser bundle.

## Run locally on Windows

From PowerShell:

```powershell
Set-Location .\dashboard_2
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Fill `.env` with staging credentials. Run the API:

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

In another terminal, serve the dashboard (the static files live in `public/`):

```powershell
Set-Location .\dashboard_2\public
py -3 -m http.server 8001
```

Open <http://127.0.0.1:8001/?api=1> and sign in using a provisioned Supabase
Auth account. Local development uses the API on port 8000; set
`AUTH_COOKIE_SECURE=false` and include the static server origin in
`CORS_ORIGINS`.

To run one bounded worker invocation locally, use a staging mailbox label,
database, and bucket:

```powershell
Set-Location .\dashboard_2
python -m app.run_worker
```

For local worker runs against staging, install Ollama and set
`LLM_PROVIDER=ollama`. Use the `OLLAMA_URL` value reachable from the worker
process; the default `host.docker.internal` is intended for Dockerized local
runs.

Run the test suite from `dashboard_2`:

```powershell
python -m pytest
```

## Deploy

### Vercel dashboard, API, and scheduled ingestion

1. Import the repository as a Vercel project and set **Root Directory** to
   `dashboard_2`.
2. Configure all server-side variables from the table, including separate
   `API_DATABASE_URL` and `WORKER_DATABASE_URL` roles, `CRON_SECRET`, Gmail,
   Anthropic, and private Storage credentials. Do not mark secrets as public.
3. Deploy. The `vercel.json` schedule invokes `/api/cron/ingest` daily at
   07:00 UTC; Vercel authenticates the scheduled request using `CRON_SECRET`.
   The function processes at most one message per invocation.
4. Confirm `/api/health` succeeds and unauthenticated `/api/opportunities` and
   `/api/ingestion-runs` requests return 401.
5. Sign in as a provisioned Supabase Auth user. Confirm opportunities and
   ingestion-run status load through the API.
6. Trigger a staging run and confirm successful messages have processed run
   records and a subsequent run does not duplicate completed messages.

## Operational and security notes

- The one-message cap bounds processing time and makes each scheduled run
  observable. The scan and function duration are bounded by settings and
  `vercel.json`; confirm Vercel plan limits before changing the schedule or
  maximum duration.
- `grants.ingestion_runs` records attempts, stale-run recovery, outcomes, and
  errors. The dashboard exposes recent run state but does not expose Gmail
  message IDs or raw source artifacts.
- Supabase Auth accounts are provisioned by an administrator; public
  registration is not required for this private dashboard.
- Access and refresh tokens are set as `HttpOnly`, `SameSite=Strict` cookies;
  production cookies are `Secure`. The browser cannot read token values.
- Keep raw email and attachments in the private bucket. The dashboard returns
  document filenames, not source downloads.
- LLM extraction is a draft; verify grants and source evidence before acting
  on extracted information.
- Test staging Gmail labels, Supabase projects, and buckets before enabling
  production ingestion.
