# Grant Capture Dashboard 2

An isolated Vercel + Supabase version of the grant capture dashboard. Vercel
serves the static dashboard from `public/`, runs the FastAPI API as a Python
Function, and invokes one protected ingestion run per day using Vercel Cron.
Supabase provides PostgreSQL and private object storage. The project is
self-contained under this directory.

The dashboard opens in live API mode and exposes authenticated, read-only
opportunity list/detail endpoints. Append `?api=0` to use the fixture demo
mode. The other dashboard analytics and application workflow panels remain
illustrative demo data.

## Architecture and bounded ingestion

```text
Gmail -> Vercel Cron -> one-message FastAPI function -> Gemini
                                    |                  |
                                    +-> Supabase Storage (private raw files)
                                    +-> Supabase Postgres (grants and run state)
Dashboard browser -> Vercel FastAPI API -> read-only Supabase role
```

Each daily invocation scans at most `GMAIL_SCAN_MAX_PAGES` Gmail pages and
processes at most one message. The `grants.ingestion_runs` table provides
atomic claims, retries, stale-run recovery, and idempotency. Failed messages
remain eligible for retry on the next scheduled invocation. Do not increase
the work per invocation without measuring extraction duration against the
Vercel Function timeout.
With the selected Hobby schedule, maximum successful throughput is one email
per day; a larger backlog requires more frequent Cron invocations on a plan
that supports them.

## Requirements

- Python 3.12 for Vercel; Python 3.12 or newer for local development.
- A Vercel Hobby project for the configured once-daily schedule. Hobby Cron
  scheduling is daily and has up to one-hour timing variance.
- A Supabase project with a transaction-pooler connection, the grants tables,
  and a private Storage bucket with S3 compatibility enabled.
- Gmail read-only OAuth credentials for the account carrying the
  `opportunities` label.
- A Gemini API key.

## Supabase setup

1. Open the Supabase SQL Editor as the project database owner and run
   [`supabase/schema.sql`](./supabase/schema.sql). It creates the
   `grants.opportunities`, `grants.requirements`, `grants.documents`, and
   `grants.ingestion_runs` tables and separate database roles.
2. Set a unique password for `grants_api` and another for `grants_app` through
   the Supabase role administration interface. Do not put passwords in the SQL
   file, query history, or source control.
3. Create a **private** Supabase Storage bucket. Enable S3 compatibility and
   retrieve its endpoint, access key, secret key, and region from Supabase.
   Keep the objects private; the dashboard does not fetch source files.
4. Use the transaction-pooler URI from Supabase Connect (port `6543` with SSL).
   Put the `grants_api` URI in `API_DATABASE_URL` and the `grants_app` URI in
   `WORKER_DATABASE_URL`. The code uses a one-connection pool and disables
   prepared statements for pooler compatibility.
5. Test the SQL bootstrap and both database roles in a non-production project
   before applying to production.

The browser never receives either database URI or a Supabase key. Do not
enable public read access on the grants tables or Storage bucket.

## Environment variables

Copy `.env.example` to `.env` for local development if `.env` does not already
exist. The repository ignores `.env`. Set the following values in Vercel
Project Settings as well:

| Variable | Used by | Description |
| --- | --- | --- |
| `API_DATABASE_URL` | Dashboard API | Supabase transaction-pooler URI for read-only `grants_api` |
| `WORKER_DATABASE_URL` | Cron worker | Supabase transaction-pooler URI for `grants_app` writes |
| `API_ACCESS_TOKEN` | Dashboard API | Random private-preview bearer token, at least 32 characters |
| `CRON_SECRET` | Cron worker | Independent random secret; Vercel sends it in the Authorization header |
| `GMAIL_CLIENT_ID` | Cron worker | Google OAuth client ID |
| `GMAIL_CLIENT_SECRET` | Cron worker | Google OAuth client secret |
| `GMAIL_REFRESH_TOKEN` | Cron worker | Gmail read-only refresh token |
| `GMAIL_LABEL` | Cron worker | Gmail label to scan; defaults to `opportunities` |
| `GMAIL_SCAN_MAX_PAGES` | Cron worker | Bounded scan window; each page contains at most 100 messages |
| `GEMINI_API_KEY` | Cron worker | Gemini API credential |
| `GEMINI_MODEL` | Cron worker | Gemini model; defaults to `gemini-2.5-flash` |
| `SUPABASE_STORAGE_BUCKET` | Cron worker | Name of the private S3-compatible Storage bucket |
| `SUPABASE_S3_ENDPOINT` | Cron worker | S3 endpoint shown in Supabase Storage settings |
| `SUPABASE_S3_ACCESS_KEY` | Cron worker | Supabase Storage S3 access key |
| `SUPABASE_S3_SECRET_KEY` | Cron worker | Supabase Storage S3 secret |
| `SUPABASE_S3_REGION` | Cron worker | Storage region; use the value shown by Supabase |
| `CORS_ORIGINS` | API | Optional comma-separated local origins; same-origin Vercel requests need no CORS exception |

Set secrets in Vercel for Preview and Production separately. Never prefix
secrets with `NEXT_PUBLIC_` or place them in `public/`.

## Run locally on Windows

From a PowerShell terminal:

```powershell
Set-Location .\dashboard_2
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Fill in `.env` with a staging Supabase project and real development
credentials. In one terminal, run the API:

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

In a second terminal, serve the static dashboard:

```powershell
Set-Location .\dashboard_2
py -3 -m http.server 8001
```

Open <http://127.0.0.1:8001/?api=1>, then enter the `API_ACCESS_TOKEN`.
Local browser requests use the API on port 8000; the deployed dashboard uses
the same-origin `/api` path. The protected local cron endpoint is
`GET http://127.0.0.1:8000/api/cron/ingest` with
`Authorization: Bearer <CRON_SECRET>`. Invoke it manually only against
staging.

Run tests from the project directory:

```powershell
python -m pytest
```

## Deploy to Vercel

1. Import this repository as a Vercel project and set **Root Directory** to
   `dashboard_2`. Keep the Framework Preset on automatic detection or select
   FastAPI. The function entry point is `app/main.py`; static files are under
   `public/`.
2. Add all required environment variables from the table above to the
   Production environment. Add the same set to Preview only if Preview uses
   separate staging credentials.
3. Set `CRON_SECRET` to a random value of at least 32 characters. Vercel
   includes it as a Bearer Authorization header for Cron invocations.
4. Deploy and check `/api/health`. An unauthenticated
   `/api/opportunities` request should return 401; the same request with
   `API_ACCESS_TOKEN` should return 200.
5. Check **Settings > Cron Jobs** after deployment. The schedule in
   `vercel.json` is `0 7 * * *` (once daily at 07:00 UTC, with Hobby plan
   timing variance). The endpoint is `/api/cron/ingest`.
6. Test the cron route manually against staging with the `CRON_SECRET`.
   Confirm that one message creates grant records, the raw email and
   attachments land in private Storage, a successful `ingestion_runs` row is
   recorded, and a second run does not duplicate the message.
7. Configure a custom Vercel domain and confirm the dashboard can list and
   open opportunity details. The browser API base is `/api` and does not
   expose database credentials.

Vercel Cron invokes a Function and is not a durable queue. This project
processes one message per daily run to fit Hobby scheduling limits. For a
six-hour schedule, use a Vercel plan that permits it and change the schedule
to `0 */6 * * *`; each invocation remains limited to one message. Review
current [Cron plan limits](https://vercel.com/docs/cron-jobs/usage-and-pricing)
and [FastAPI deployment guidance](https://vercel.com/docs/frameworks/backend/fastapi)
before production rollout.

## Safety notes

- Use staging Gmail labels, Supabase projects, and buckets for initial tests.
- The shared API token is a private-preview gate, not per-user identity.
- The cron endpoint is protected separately by `CRON_SECRET`.
- LLM extraction is a draft; verify grants and evidence before acting on them.
- The worker sends source email and selectable PDF text to Gemini; review
  provider privacy and retention terms before processing real mail.
- This MVP returns document filenames, not downloads, and does not write
  application workflow changes from the dashboard.
