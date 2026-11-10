# Grant Capture System — Current Architecture

## Overview

[`dashboard_2`](../../../../../dashboard_2/) is the active application. It
provides the dashboard, authenticated FastAPI endpoints, and bounded scheduled
ingestion from one Vercel project. Supabase provides PostgreSQL, Auth, and
private S3-compatible object storage.

The older `grant-pipeline/` directory is retained for reference and is not
part of the supported runtime or deployment.

## Runtime flow

1. Vercel Cron invokes `/api/cron/ingest` on the configured daily schedule.
2. The authenticated handler claims at most one Gmail message through
   `grants.ingestion_runs`, providing idempotency and retry/recovery state.
3. The worker stores source email and attachments in private Supabase Storage,
   extracts and validates opportunity data, and writes records using the
   `grants_app` database role.
4. Signed-in dashboard users request opportunity and ingestion-run data through
   FastAPI. The API uses the separate read-only `grants_api` database role.
5. Supabase Auth sessions are held in secure, HttpOnly cookies in deployed
   environments. Browser code does not access Postgres or private Storage
   directly.

## Service boundaries

- **Dashboard:** `dashboard_2/public/`; static client files served by Vercel.
- **API and cron handlers:** `dashboard_2/app/api/`; FastAPI routes and
  authenticated scheduled ingestion.
- **Processing:** `dashboard_2/app/ingestion/`,
  `dashboard_2/app/extraction/`, and
  `dashboard_2/app/orchestration/`.
- **Persistence:** `dashboard_2/app/db/` and
  `dashboard_2/supabase/schema.sql`.
- **Deployment configuration:** `dashboard_2/vercel.json`.

## Operational constraints

- One message is processed per scheduled invocation to bound work within
  serverless function limits.
- Use separate least-privilege database credentials for API reads and worker
  writes.
- Keep source emails and attachments in a private bucket; the dashboard
  exposes metadata only.
- Validate the end-to-end flow with staging Gmail, Supabase, and provider
  credentials before production use.
- Review extracted grant facts against their source; LLM output is not
  authoritative.
