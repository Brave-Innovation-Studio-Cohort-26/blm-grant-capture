# Railway to Vercel + Supabase migration runbook

This guide describes how to move the grant-capture dashboard and API from
Railway to Vercel, keep Supabase as the system of record, and move the Gmail /
LLM ingestion workflow without losing emails, attachments, or retry state.

The migration is not complete just because the dashboard is on Vercel. The
current scheduled worker is a separate container workload and depends on object
storage as well as Postgres.

## Recommended target

| Responsibility | Target | Notes |
| --- | --- | --- |
| Static dashboard | Vercel | Project root: `dashboard/demo`; static files only |
| FastAPI read API | Vercel Python Function | Project root: `grant-pipeline`; connects to Supabase Postgres |
| Opportunities, requirements, documents | Supabase Postgres | Keep the existing `grants` schema and data |
| Raw emails, attachments, processed markers | Supabase Storage (private S3-compatible bucket) or another S3-compatible provider | Preserve object keys while copying objects |
| Scheduled Gmail + LLM ingestion | A scheduled container job, such as Google Cloud Run Jobs + Cloud Scheduler | Reuse `grant-pipeline/Dockerfile`; do not run the unbounded batch in a web request |

This target removes Railway while using Vercel for the user-facing web/API
services. Vercel Cron is an option only if the ingestion is changed to short,
bounded jobs and the account's schedule and function limits meet the workload.
The existing worker processes up to 50 emails in one run and can call an LLM
multiple times per email, so it is not currently a safe Vercel Function job.

## Current implementation

The application already has this data path:

1. [`gmail_client.py`](../grant-pipeline/app/ingestion/gmail_client.py) reads
   messages with Gmail's read-only OAuth scope and selects messages carrying
   `GMAIL_LABEL` (default: `opportunities`).
2. [`ingest_message.py`](../grant-pipeline/app/orchestration/ingest_message.py)
   saves each raw `.eml` file and its attachments to object storage, then parses
   the email. Parsers currently recognize GrantStation Insider and New Funder
   Alert formats; other mail is still passed to the LLM with no parser hints.
3. [`process_message.py`](../grant-pipeline/app/orchestration/process_message.py)
   sends email/PDF text to the configured LLM, validates structured results,
   and saves opportunities, requirements, and document metadata in one database
   transaction.
4. [`service.py`](../grant-pipeline/app/opportunities/service.py) merges
   matching opportunities rather than blindly creating duplicates. New records
   start as `needs_review` (or `expired` when the deadline has passed).
5. [`run_pipeline.py`](../grant-pipeline/app/run_pipeline.py) writes a
   `processed/<gmail-message-id>` marker to object storage only after the
   database transaction succeeds. Failed messages are retried on a later run.

The database contract is
`grants.opportunities`, `grants.requirements`, and `grants.documents`. The
non-destructive setup is in
[`supabase_mvp_bootstrap.sql`](../db/supabase_mvp_bootstrap.sql). It gives
`grants_app` read/write database privileges and RLS policies for backend
connections. The browser should continue to call the FastAPI API; do not put
database credentials, a Supabase service-role key, or direct Postgres
credentials in frontend code.

The FastAPI endpoints currently expose a read-only opportunity list/detail
contract protected by a shared bearer token. There is no deployed ingestion
trigger endpoint. The dashboard's authenticated API mode uses `?api=1`; its
trusted API base URL is set in `dashboard/demo/api-config.js`, not in a query
parameter. The bearer token is entered in the browser and kept in tab-scoped
session storage.

## Phase 0: prepare safely

1. **Keep Railway running during migration.** Do not disable its API, worker,
   or bucket until their replacements have passed the cutover checks.
2. **Confirm which Railway services and data are in use.** Inventory the API,
   web, scheduled pipeline, bucket contents, cron schedule, logs, and secrets.
   Confirm the existing cron schedule (currently every six hours) and when it
   last completed successfully.
3. **Confirm the Supabase database is the production system of record.** Verify
   the expected tables, existing row counts, indexes, RLS policies, and the
   `grants_app` role. Back up the database before any credential, role, or
   schema changes.
4. **Do not run the destructive schema reset.**
   [`001_recreate_grants_schema.sql`](../db/migrations/001_recreate_grants_schema.sql)
   drops the `grants` schema. Do not run it against hosted Supabase. Do not
   re-run the bootstrap as a migration if the existing schema is not a clean
   match; inspect and reconcile differences first.
5. **Create a separate staging path.** Prefer a staging Supabase project and a
   controlled Gmail label/mailbox. Do not test ingestion against the live
   opportunity table or the production label until the dry run is approved.
6. **Back up the object bucket.** Copy raw emails, attachments, and
   `processed/` markers or verify they can be reconstructed. The marker set is
   what prevents already ingested Gmail messages from being processed again.

## Phase 1: configure Supabase for serverless and worker access

### Database connection

1. In the Supabase dashboard, open **Connect** and copy the **Transaction
   pooler** URI for the project. Use the correct role username for a shared
   pooler (normally `<role>.<project-ref>`), the pooler host shown by Supabase,
   and port `6543`. Require SSL. Do not try to derive the pooler hostname from
   the project region.
2. Use the least-privilege `grants_app` role for the ingestion worker. The
   existing code needs inserts and updates for opportunities, requirements,
   and documents. Set its password through the approved secure Supabase
   administration path and store it only as a deployment secret.
3. For the Vercel API, preferably create a separate `grants_api` role with
   `SELECT` only on the three required tables and matching RLS policies. The
   current bootstrap provisions only `grants_app` with write permissions, so
   this role must be added and tested before configuring the API to use it.
   This limits damage if the read API is compromised.
4. Update [`database.py`](../grant-pipeline/app/db/database.py) before
   deploying the API:
   - It currently supports a Supabase project URL (which builds a **direct**
     database host) or a PostgreSQL URI, but does not configure the serverless
     pool size or disable prepared statements.
   - Use the exact transaction-pooler URI as `DATABASE_URL`.
   - With SQLAlchemy/Psycopg 3, use a one-connection local pool
     (`pool_size=1`, `max_overflow=0`) and
     `connect_args={"prepare_threshold": None}` for transaction-pooler
     compatibility. Keep the engine at module scope, as it is today.
   - Verify the chosen Psycopg/SQLAlchemy versions and test with the actual
     pooler URI before deployment. Do not log the URI.
5. Test a `SELECT 1` connection and the API health endpoint from staging. Test
   a worker write against staging as well; a successful health query alone
   does not prove write permissions or RLS are correct.

Supabase recommends the transaction pooler for serverless functions and
documents its limitations, including prepared-statement behavior, in
[Connecting to Postgres](https://supabase.com/docs/guides/database/connecting-to-postgres).
Psycopg exposes `prepare_threshold` in its
[connection API](https://www.psycopg.org/psycopg3/docs/api/connections.html).

### Object storage

The worker currently uses Railway's S3-compatible bucket through `BUCKET`,
`ENDPOINT`, `ACCESS_KEY_ID`, `SECRET_ACCESS_KEY`, and `REGION`. If Railway is
being retired:

1. Create a **private** Supabase Storage bucket for this workflow. Enable/use
   Supabase's S3 protocol and obtain its S3 endpoint, access key, secret, and
   region from the Supabase dashboard.
2. Configure the worker's existing storage adapter with those values. Do not
   use a public bucket. Do not substitute a Supabase anon key or service-role
   key for S3 credentials.
3. Copy existing objects while preserving their full keys:
   - `emails/{gmail_message_id}/message.eml`
   - `emails/{gmail_message_id}/attachments/{filename}`
   - `processed/{gmail_message_id}`
4. Compare object counts and sizes. Verify the worker can `put`, `head`, `get`,
   and check for an existing marker with the new endpoint. The current adapter
   checks the upload with `head_object`.
5. Preserve old and new buckets until the worker has been running successfully
   against the new bucket. Database `s3_object_key` values are keys, not bucket
   URLs, so keeping the keys unchanged avoids rewriting document rows.

Supabase documents its S3 compatibility and supported operations in
[Storage S3 Compatibility](https://supabase.com/docs/guides/storage/s3/compatibility).
Local filesystem storage (`./data`) is only a development fallback; it is not
durable storage for Vercel Functions.

## Phase 2: deploy the FastAPI API to Vercel

Create a Vercel project connected to this Git repository:

1. Set **Root Directory** to `grant-pipeline`.
2. Use the Python/FastAPI framework detection. The FastAPI instance is
   `app` in `app/main.py`; the `requirements.txt` is already in this project
   root. Vercel's Python runtime supports ASGI applications such as FastAPI.
3. Configure environment variables separately for **Preview** and
   **Production**:

   | Variable | Value |
   | --- | --- |
   | `DATABASE_URL` | Supabase transaction-pooler URI for the API role |
   | `API_ACCESS_TOKEN` | Fresh random value, at least 32 characters |
   | `CORS_ORIGINS` | Exact dashboard HTTPS origin(s), comma-separated; no wildcard |
   | `LOG_LEVEL` | `INFO` or the approved production level |

   `SUPABASE_DB_PASSWORD` and `SUPABASE_DB_USER` are only needed when using the
   project-URL shortcut. Prefer the full pooler URI in `DATABASE_URL`; do not
   also set the password separately. Never put database values in the
   dashboard project.
4. Deploy to a Preview URL first. Verify:
   - `GET https://<api-preview>/api/health` returns HTTP 200.
   - An unauthenticated `GET /api/opportunities` returns HTTP 401.
   - A request with `Authorization: Bearer <token>` returns HTTP 200.
   - Invalid IDs return 404, invalid pagination is rejected, and list/detail
     results match the staging database.
   - The API cannot write when configured with `grants_api`.
5. After production domain assignment, add only its origin to the dashboard
   project's allowed `CORS_ORIGINS`. If preview browser testing is needed, add
   the specific trusted preview origin temporarily and remove it afterward.

Vercel's current
[FastAPI deployment guide](https://vercel.com/docs/frameworks/backend/fastapi)
and [Python runtime guide](https://vercel.com/docs/functions/runtimes/python)
describe the supported entrypoint and dependency setup. Confirm current
function limits for the selected plan before deployment.

## Phase 3: deploy the static dashboard

Create a second Vercel project from the same repository:

1. Set **Root Directory** to `dashboard/demo`.
2. Configure it as a static site. The directory contains `index.html`,
   `app.js`, `styles.css`, `fixtures.js`, and the public `api-config.js`; it
   needs no API credentials or database dependency.
3. Set `window.GRANT_API_BASE` in `api-config.js` to the trusted HTTPS API URL
   (for example, `https://<api-domain>/api`) before deploying the dashboard.
   The dashboard intentionally ignores `apiBase` query parameters so a
   crafted link cannot redirect the bearer token.
4. After assigning its HTTPS domain, set the API project's `CORS_ORIGINS` to
   that exact origin and redeploy the API.
5. Open the dashboard in live mode, for example:

   ```text
   https://<dashboard-domain>/?api=1
   ```

   Never include the bearer token, database password, Gmail credentials, or
   LLM key in a URL.
6. Enter the API bearer token at the sign-in prompt. It should be entered by
   the reviewer out of band and stored only in the current tab's
   `sessionStorage`.
7. Confirm the opportunity list and detail work from the deployed domain.
   Only these views are live; the other dashboard panels remain illustrative.

The shared bearer token is a lightweight private-preview gate, not user
accounts. Anyone who receives it can use the API. Keep the preview private,
rotate the token after review, and plan real user authentication before a
public launch.

## Phase 4: move the scheduled ingestion worker

### Recommended: move the container to a scheduled job

Use a platform that can run the existing Python container as a scheduled job.
For example, deploy `grant-pipeline/Dockerfile` as a Google Cloud Run Job and
schedule it with Cloud Scheduler. The container already runs
`python -m app.run_pipeline` and can be reused; no web server is required.

Configure these secrets/variables on the job:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Supabase PostgreSQL URI using `grants_app` and the selected pooler |
| `GMAIL_CLIENT_ID` | OAuth client ID for the grant mailbox |
| `GMAIL_CLIENT_SECRET` | OAuth client secret |
| `GMAIL_REFRESH_TOKEN` | Gmail read-only refresh token |
| `GMAIL_LABEL` | Label queried by the worker; default `opportunities` |
| `GMAIL_MAX_MESSAGES` | Maximum newest labeled messages checked per run; default `50` |
| `GEMINI_API_KEY` | LLM provider key |
| `GEMINI_MODEL` | Optional model override; default `gemini-2.5-flash` |
| `LLM_PROVIDER` | Use `gemini` in deployment; `ollama` is for a reachable local model |
| `BUCKET`, `ENDPOINT`, `ACCESS_KEY_ID`, `SECRET_ACCESS_KEY`, `REGION` | Private S3-compatible storage |

Use the platform's secret manager for credentials; do not store them in source,
Docker build arguments, a committed `.env`, or logs. Set the job's timeout to
allow the measured batch duration and set concurrency to one initially so two
runs do not race on the same Gmail messages. Keep logs and alerts for nonzero
exits. Set a schedule that does not overlap the Railway worker during cutover.

### Vercel Cron is not a drop-in replacement for this worker

Vercel Cron makes an HTTP GET request to a Function. There is currently no
deployed HTTP ingestion trigger in this repository, and `run_pipeline` is a
loop over as many as 50 messages. A Vercel endpoint would need a new
authenticated trigger, bounded work, concurrency protection, and durable retry
state before it could safely replace the container job.

Also account for plan constraints: current Vercel documentation lists Hobby
Cron as at most once per day, while this Railway worker currently runs every
six hours. Function durations also apply to Cron invocations (currently up to
300 seconds on Hobby, 800 seconds on Pro/Enterprise, with an extended
1800-second Beta limit). Verify the current
[Cron usage and pricing](https://vercel.com/docs/cron-jobs/usage-and-pricing)
and [Function limits](https://vercel.com/docs/functions/limitations) for the
account before choosing this design. An LLM call can be retried and long email
digests can make the current batch exceed a request lifetime.

If the team later wants Vercel to orchestrate ingestion, redesign as small
durable jobs: a cron-triggered authenticated enqueue operation, one message
per job, idempotency keyed by Gmail message ID, explicit retry/dead-letter
handling, and a durable queue/worker. Do not expose an unauthenticated
endpoint that starts the whole pipeline.

### Validate the email-to-database workflow

Run the following only against staging first:

1. Apply the approved Gmail label to one controlled test email from a
   supported source. Confirm the Gmail OAuth account and label query return
   that message.
2. Run the worker once. Confirm logs identify the message without printing
   its body, credentials, or token.
3. Confirm the raw email and attachments appear in the private bucket under
   the expected keys.
4. Confirm the LLM extraction is schema-valid and the opportunity is in
   `grants.opportunities` with `needs_review`. Confirm requirements and
   document metadata are associated with the correct opportunity.
5. Confirm the evidence quote check and deadline/amount validation behavior.
   Treat LLM output as a draft: a human must review it before relying on it.
6. Run the worker a second time and confirm the processed marker prevents
   duplicate ingestion. Test failure/retry behavior using a controlled
   staging-only failure.
7. Confirm the Vercel API can read the new opportunity and the dashboard can
   show its details without exposing raw email contents, object keys, or
   storage credentials.
8. Confirm the logs, alerting, backup, and retention policy for email contents
   and attachments are acceptable to the organization.

The worker sends source email/PDF text to the configured LLM provider. Before
enabling real mail, approve that provider's privacy, retention, and data
processing terms for the contents being sent. Do not treat schema validation
as proof that the extracted facts are correct.

## Cutover order and rollback

1. Deploy and validate Vercel API in Preview against staging Supabase.
2. Deploy and validate the Vercel dashboard against that Preview API.
3. Deploy the scheduled worker against staging Supabase and the replacement
   private bucket; verify one complete cycle and a retry.
4. Back up production Postgres and copy production bucket objects, retaining
   the same keys. Compare counts and verify representative objects.
5. Configure Vercel Production with production secrets; run API checks.
6. Configure the new worker with production secrets and pause the Railway
   cron immediately before enabling the replacement schedule. Avoid overlap.
7. Run one controlled production cycle and verify rows, object keys, markers,
   and dashboard results.
8. Keep Railway services and bucket read-only/available during the rollback
   window. If a production check fails, pause the new scheduler and resume the
   previous Railway worker; do not delete either data set.
9. After an agreed stable period, revoke old credentials, remove old bucket
   access, and cancel Railway services only after confirming no other
   application depends on them.

If the Railway bucket is retained temporarily, the web/API can move first and
the worker can keep using Railway's bucket until the object migration is
validated. That is a transition state, not a complete Railway exit.

## Production acceptance checklist

- [ ] Vercel API and dashboard use separate project roots and HTTPS domains.
- [ ] Production API uses the Supabase transaction pooler with serverless
      connection settings; health, auth, list, detail, and error checks pass.
- [ ] API database role is read-only where practical; worker role has only the
      grants needed to ingest and maintain opportunity data.
- [ ] CORS permits only the trusted dashboard origin(s).
- [ ] No credential is present in frontend files, query parameters, build
      output, or logs.
- [ ] Worker schedule and execution timeout fit actual measured workload.
- [ ] Worker is single-run/concurrency protected and has useful failure alerts.
- [ ] Raw emails, attachments, and processed markers are stored durably and
      privately; backup and retention are defined.
- [ ] A controlled email was parsed, validated, committed, and displayed from
      Supabase; rerunning did not duplicate it.
- [ ] A human-review step is understood; the LLM does not submit applications
      or contact funders.
- [ ] Railway remains available until rollback is no longer needed.

## Official references

- [Vercel: Python API migration from Railway](https://vercel.com/kb/guide/migrate-a-python-api-from-railway-to-vercel)
- [Vercel: FastAPI deployment](https://vercel.com/docs/frameworks/backend/fastapi)
- [Vercel: Python runtime](https://vercel.com/docs/functions/runtimes/python)
- [Vercel: Cron jobs](https://vercel.com/docs/cron-jobs)
- [Vercel: Cron usage and pricing](https://vercel.com/docs/cron-jobs/usage-and-pricing)
- [Vercel: Function limits](https://vercel.com/docs/functions/limitations)
- [Supabase: Connecting to Postgres](https://supabase.com/docs/guides/database/connecting-to-postgres)
- [Supabase: Storage S3 compatibility](https://supabase.com/docs/guides/storage/s3/compatibility)
- [Psycopg: Connection API](https://www.psycopg.org/psycopg3/docs/api/connections.html)
