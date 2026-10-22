# Grant pipeline

Reads GrantStation alerts from Gmail, stores each email in the Railway bucket,
extracts grant opportunities with Gemini, checks them in code, and saves them
to `grants.opportunities`, `grants.requirements` and `grants.documents` with
status `needs_review`. Nothing is sent to a funder.

```text
run_pipeline
  gmail_client      list labelled emails, skip those with a processed/ marker
  ingest_message    store .eml + attachments in the bucket, parse the email
  process_message   email + PDF text -> Gemini -> validation -> save (one transaction)
                    then write processed/<gmail_id> to the bucket
```

## Environment variables

| Variable | Needed for | Notes |
| --- | --- | --- |
| `DATABASE_URL` | always | On Railway use the `grants_app` role, not `postgres` |
| `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN` | Gmail | Created by the auth step below |
| `GMAIL_LABEL` | Gmail | Default `opportunities` |
| `GMAIL_MAX_MESSAGES` | Gmail | Newest N labelled emails checked per run, default 50 |
| `GEMINI_API_KEY` | extraction | |
| `GEMINI_MODEL` | extraction | Default `gemini-2.5-flash` |
| `LLM_PROVIDER` | extraction | `gemini` (default) or `ollama` to test with a local model |
| `OLLAMA_MODEL`, `OLLAMA_URL` | extraction | Default `llama3.1:8b` at `host.docker.internal:11434` (use `localhost` outside Docker) |
| `BUCKET`, `ENDPOINT`, `ACCESS_KEY_ID`, `SECRET_ACCESS_KEY`, `REGION` | storage | From the Railway bucket. If `BUCKET` is empty, files go to `./data` |

Copy `grant-pipeline/.env.example` to `grant-pipeline/.env` (gitignored) and
set `DATABASE_URL`. URL-encode special characters in the password. For the
safe Supabase schema bootstrap, see
[`db/supabase_mvp_bootstrap.sql`](../db/supabase_mvp_bootstrap.sql).

## Run the dashboard API locally

The API is a separate web process from the scheduled ingestion worker. To use
the Supabase database in `grant-pipeline/.env`, run from `grant-pipeline`:

```bash
py -3 -m pip install -r requirements.txt
py -3 -m uvicorn app.main:app --reload
```

The initial read-only endpoints are `GET /api/health`,
`GET /api/opportunities`, and `GET /api/opportunities/{opportunity_id}`.
Interactive API docs are available at `http://127.0.0.1:8000/docs`. Test
`http://127.0.0.1:8000/api/health` first; it runs `SELECT 1` against the
configured database. Before starting, set `API_ACCESS_TOKEN` to a unique
random value at least 32 characters long in the ignored `grant-pipeline/.env`.
Generate one with:

```powershell
py -3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

The opportunities endpoints require this token as a bearer credential. The
dashboard asks for it and stores it only in the current browser tab's
`sessionStorage`. The health endpoint remains public and reports no database
details. Keep the API local until deployed behind HTTPS with a secret token.

For an isolated local Postgres instance instead of Supabase, start the
Compose API with `docker compose --env-file grant-pipeline/.env up --build -d api`;
it uses the Compose database, not `DATABASE_URL` from `grant-pipeline/.env`.
That file must contain a strong `API_ACCESS_TOKEN`.

Install test dependencies with `pip install -r requirements-dev.txt`, then run
`pytest` from `grant-pipeline`.

## Connect the dashboard to the API

Keep the API running in one terminal. In a second terminal, serve the existing
dashboard from the repository root:

```powershell
Set-Location .\dashboard\demo
py -3 -m http.server 8001 --bind 127.0.0.1
```

Open `http://127.0.0.1:8001/?api=1` to use live Supabase opportunities. The
dashboard's [`api-config.js`](../dashboard/demo/api-config.js) defaults to the
local API at `http://127.0.0.1:8000/api`. For deployment, set
`window.GRANT_API_BASE` there to the trusted HTTPS API URL and redeploy. The
API destination is deliberately not read from a query parameter so a crafted
link cannot redirect the bearer token to another server.

The dashboard list supports search, status filtering, pagination, and viewing
requirements/documents. Without `?api=1`, it stays in its original demo mode.
Only the opportunity list and details are live; the remaining dashboard
metrics and application workflows are explicitly labeled demo data.

Enter the same `API_ACCESS_TOKEN` in the dashboard prompt. The CORS allow-list
defaults to the local dashboard origins; in deployment, set `CORS_ORIGINS` to
the exact trusted HTTPS frontend origin(s), not `*`.

## Private preview deployment checklist

Follow [`docs/mvp-day5-client-review.md`](../docs/mvp-day5-client-review.md)
for deployment configuration and the review walkthrough. The pipeline remains
a six-hour cron service; do not change its start command. Create a **separate
Railway web service** from this repository for the API:

1. Set its root directory to `grant-pipeline` and Railway config file to
   `railway.api.json`.
2. Set `DATABASE_URL` to the Supabase project URL or Postgres URI, plus
   `SUPABASE_DB_PASSWORD` and `SUPABASE_DB_USER=grants_app`.
3. Generate a distinct random `API_ACCESS_TOKEN` of at least 32 characters
   and set it as a Railway secret. Share it with the reviewer out-of-band.
4. Set `CORS_ORIGINS` to the exact HTTPS origin that serves the dashboard.
5. Confirm Railway terminates HTTPS, `/api/health` returns 200, and an
   unauthenticated `GET /api/opportunities` returns 401 before sharing the
   dashboard URL.
6. Deploy a separate static dashboard service from the repository root using
   `railway.web.json`. Set the trusted API URL in
   `dashboard/demo/api-config.js`, then open the web service domain with
   `?api=1` and re-check authenticated list/detail behavior.

For a Vercel + Supabase deployment, including the API's serverless database
pooling settings and migration of the Gmail/LLM worker and its object storage,
see [`docs/railway-to-vercel-supabase-runbook.md`](../docs/railway-to-vercel-supabase-runbook.md).

This is a single shared reviewer token, not individual accounts; anyone given
the token can see all rows available to the API. Rotate it after the review.
Do not put the Supabase password or API token in frontend source, query strings,
committed files, or browser local storage.

## Gmail refresh token (one-off, on your machine)

Download the OAuth client JSON from Google Cloud as `grant-pipeline/credentials.json`, then:

```bash
cd grant-pipeline
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
DATABASE_URL=unused python -m app.ingestion.gmail_client --auth
```

Sign in as the grant mailbox. The three `GMAIL_*` values are written to `.env`.

## Run locally in Docker

```bash
docker compose up -d db                # Postgres with db/migrations loaded
docker compose run --rm pipeline       # one pipeline run
docker compose exec db psql -U postgres -d blm_grant_capture \
  -c 'select opportunity_id, title, deadline, award_amount, status from grants.opportunities'
docker compose down -v                 # wipe the local database
```

To test without Gemini, run `ollama pull llama3.1:8b`, keep Ollama open, and use
`docker compose run --rm -e LLM_PROVIDER=ollama pipeline`.

Local runs use the Docker database and `grant-pipeline/data/`, never Railway.
Delete `grant-pipeline/data/processed/` to make the pipeline re-read emails.

## Deploy on Railway

1. New service from this repo, root directory `grant-pipeline`. `railway.json`
   builds the Dockerfile and runs it as a cron job every 6 hours (UTC).
2. Set the variables above on the service. Reference the Postgres and bucket
   variables rather than pasting them.
3. Check the first run under the service's deployments and logs. A run that
   exits 1 had at least one email fail; it is retried on the next run.
