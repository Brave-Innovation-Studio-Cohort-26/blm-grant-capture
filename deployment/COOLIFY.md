# Coolify deployment: staging first

This repository branch currently deploys a FastAPI application with a static HTML/JavaScript dashboard and a bounded Python ingestion worker. It does not contain a Next.js app or a Redis/Celery queue. Keep this deployment aligned with the code that exists; do not add Next.js, Redis, Node-RED, or a second database as part of this migration.

## 1. Prerequisites

- A VPS running a supported Linux distribution with Docker available through Coolify.
- A Supabase Cloud project and its existing schema/migrations.
- Gmail OAuth credentials and a Gemini API key (or the configured Ollama endpoint).
- A domain/subdomain for staging, for example staging-grants.example.org.

Suggested starting VPS: 4 vCPU, 8 GB RAM, 120 GB NVMe. This is an initial sizing estimate, not a provider commitment. The current workload is mostly API requests and one bounded ingestion job; monitor CPU, memory, and job duration before scaling.

## 2. Prepare staging secrets

1. Copy `dashboard/.env.example` to `dashboard/.env` on the server. Do not commit `dashboard/.env`.
2. Set `API_DATABASE_URL` and `WORKER_DATABASE_URL` to the SSL-enabled Supabase transaction-pooler connection strings for the staging Supabase project. The application validates the Supabase pooler hostname, port 6543, and `sslmode=require`.
3. Set `SUPABASE_URL` and `SUPABASE_ANON_KEY` for that same staging project.
4. Set Gmail OAuth values, Gmail label, Gemini key/model, and private Storage S3 credentials if document storage is enabled.
5. Generate a unique `CRON_SECRET` of at least 32 characters. Keep it out of browser code and logs.
6. Set `AUTH_COOKIE_SECURE=true` for HTTPS. Leave `CORS_ORIGINS` empty for the same-origin dashboard.
7. Do not use production Gmail refresh tokens or production database credentials in staging unless explicitly approved. Prefer a test Gmail label/mailbox and a separate staging Supabase project.

## 3. Create the Coolify resource

1. Connect the GitHub repository and select branch `ez-dev-v2`.
2. Use Docker Compose deployment with Compose file `compose.staging.yaml`.
3. Set the working directory to the repository root.
4. Configure the staging domain on the `web` service, target port `8000`, with HTTPS enabled.
5. Make sure Coolify injects or makes available `dashboard/.env` at the path referenced by the Compose `env_file`. If the Coolify resource does not mount this file, use Coolify's environment-variable interface and remove the Compose `env_file` reference for that deployment.
6. Deploy and wait for the health check at `/api/health` to pass.

The application serves both API routes and static dashboard files from the same FastAPI process, so route the domain to one service; do not expose a separate static server.

## 4. Schedule ingestion

The existing `dashboard/app/run_worker.py` runs one bounded ingestion attempt and exits. It is not a long-running queue consumer.

Create a Coolify Scheduled Task using the same repository/resource and environment, with command:

```bash
docker compose -f compose.staging.yaml run --rm worker
```

Start with the current Vercel schedule's cadence (daily at 07:00 UTC) only after validating the staging Gmail label and idempotency. Confirm the schedule's timezone in Coolify. Avoid simultaneously running Vercel Cron and the Coolify task against the same mailbox/database during testing; two schedulers can race even if message claiming provides some protection.

The `/api/cron/ingest` endpoint remains available and requires `Authorization: Bearer <CRON_SECRET>`. If an external scheduler calls it, use HTTPS and the secret header. Do not make the endpoint unauthenticated.

## 5. Staging acceptance checklist

- [ ] HTTPS works and the dashboard loads.
- [ ] `/api/health` returns `{"status":"ok"}` and confirms database connectivity.
- [ ] Login works; secure cookies are set over HTTPS.
- [ ] Opportunity, pipeline, application, and reporting API flows work.
- [ ] A test Gmail message is ingested exactly once.
- [ ] Original email and attachments are stored in the intended private Supabase Storage bucket.
- [ ] Extraction succeeds with the selected LLM provider; invalid output is rejected safely.
- [ ] Worker logs show a clean `processed` or `idle` result.
- [ ] Cron endpoint rejects missing/incorrect bearer secrets.
- [ ] Supabase RLS and role restrictions are verified using non-admin test accounts.
- [ ] Database and Storage backup/restore procedures are documented and tested.

## 6. Production cutover

1. Keep Vercel production active while staging is validated.
2. Export and record Vercel environment settings securely; do not copy secrets into Git.
3. Confirm production Supabase schema is current and take/verify a restorable backup. Database backups do not automatically guarantee object Storage backup coverage.
4. Deploy the same tested commit to a separate Coolify production resource with production secrets and production domain.
5. Disable the Vercel Cron schedule before enabling the Coolify scheduled task against production. Ensure only one scheduler is active.
6. Test login, health, API reads/writes, one controlled ingestion, Storage access, and logs.
7. Update Supabase Auth redirect/site URL settings and any Google OAuth authorized redirect/origin settings to the production domain where applicable.
8. Keep Vercel available for rollback until the agreed observation period passes. Rollback means restoring the prior Vercel routing and scheduler ownership; do not run both schedulers concurrently.

## 7. Important architecture notes

- Supabase Cloud remains the database, Auth, and Storage provider. Do not run PostgreSQL/Supabase containers on this VPS.
- The app currently uses SQLAlchemy directly against Supabase's transaction pooler. Keep the separate API and worker database roles/URLs and grant only the permissions each role needs.
- Do not put a Supabase service-role key in frontend JavaScript. The current example uses the anon key; validate RLS policies for every user-facing table and storage bucket.
- No Redis/Celery queue exists in this branch. Add one only when the workload requires persistent queued jobs, retries, concurrency controls, or multiple worker types.
- No Next.js application exists in this branch. If a Next.js frontend/backend is introduced later, treat it as a separate planned architecture change rather than assuming it is present.
- The Docker image is stateless. User documents and operational records should live in Supabase/Postgres/Storage, not in the container filesystem.
