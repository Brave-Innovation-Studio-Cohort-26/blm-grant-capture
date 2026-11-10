# Vercel and Supabase deployment

The active application is [`dashboard_2`](../dashboard_2/). Deploy it as one
Vercel project; Supabase provides PostgreSQL, Auth, and private object
storage. The project configuration and detailed setup steps are documented in
[`dashboard_2/README.md`](../dashboard_2/README.md).

## Deployment shape

```text
Browser
  -> Vercel-hosted static dashboard
  -> authenticated FastAPI routes
       -> Supabase Postgres (read-only grants_api role)
       -> Supabase Auth

Vercel Cron
  -> authenticated, bounded FastAPI ingestion handler
       -> Gmail read-only API
       -> Gemini extraction
       -> Supabase Postgres (grants_app worker role)
       -> private Supabase Storage bucket
```

The Vercel project root is `dashboard_2`. Its `vercel.json` schedules one
bounded ingestion invocation per day at 07:00 UTC. Each invocation processes at
most one message and records its outcome in `grants.ingestion_runs`. Verify
the selected Vercel plan supports the configured cron frequency and function
duration before changing either.

## Required deployment checks

- Apply [`dashboard_2/supabase/schema.sql`](../dashboard_2/supabase/schema.sql)
  to a staging project first and provision separate `grants_api` and
  `grants_app` database credentials.
- Use Supabase transaction-pooler URIs with SSL; configure
  `API_DATABASE_URL` and `WORKER_DATABASE_URL` separately.
- Store Supabase Auth, Gmail, Gemini, cron, and S3-compatible Storage secrets
  only in Vercel server-side environment variables.
- Keep the Storage bucket private. The browser must not receive database
  credentials, Storage keys, or privileged Supabase keys.
- Set `AUTH_COOKIE_SECURE=true` in deployed environments and provision
  individual dashboard accounts through Supabase Auth.
- Verify public health behavior, rejected unauthenticated data requests,
  signed-in opportunity access, one staging ingestion, and idempotent retry.

## Legacy source

`grant-pipeline/` is retained only for reference and is not part of this
deployment. Its previous Railway configuration, Docker deployment, and
environment-variable instructions are retired. Do not deploy or make new
changes there; use `dashboard_2/` instead.
