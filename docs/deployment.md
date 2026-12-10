# Deployment runbook

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `ez-v2-review` (repository source branch; no release version is declared) | Audience: deployment owners | Owner: deployment owner (individual/contact to be designated).

## Vercel

The repository configures `dashboard/app/main.py` as the serverless FastAPI app. The `dashboard/vercel.json` schedule requests `/api/cron/weekly` on Mondays at 07:00 UTC (`0 7 * * 1`), which starts the Grant Finder agent, collects finished agent runs and then runs Gmail ingestion in one invocation (see [grant-finder-agent.md](grant-finder-agent.md)); `/api/cron/grant-finder/collect` runs Mondays at 13:00 UTC, giving the agent six hours to finish; the next weekly run also collects anything still outstanding. `/api/cron/ingest` remains available for an ingestion-only run. This is repository configuration, not a guarantee that a Vercel project has deployed it, enabled Cron, or is successfully invoking it. Each invocation processes up to `GMAIL_BATCH_SIZE` labelled messages (production: 20) within `GMAIL_BATCH_TIME_BUDGET_SECONDS` (production: 270). Vercel sends `CRON_SECRET` as a bearer token on scheduled invocations; the route rejects requests without it. To run everything by hand, use **Settings → Cron Jobs → Run** on `/api/cron/weekly` in Vercel.

Before deployment:

1. Configure an HTTPS Supabase project.
2. Apply the schema and migrations to the target database.
3. Configure API and worker database users or roles.
4. Configure required environment secrets in Vercel.
5. Set `AUTH_COOKIE_SECURE=true`.
6. Set `CORS_ORIGINS` only if a separate origin serves the dashboard.
7. Configure Gmail OAuth and private attachment storage if ingestion is enabled.
8. Set `CRON_SECRET` to a random value of at least 32 characters.

Vercel Cron must send the configured bearer secret to the scheduled route.

## Verification

After deployment:

1. Verify `GET /api/health`.
2. Verify login and logout.
3. Verify the dashboard loads without CSP or CORS errors. `dashboard/vercel.json` declares CSP, while FastAPI middleware adds baseline headers separately. Compare the deployed response with both sources. Both `dashboard/vercel.json` and FastAPI middleware currently configure `Referrer-Policy: no-referrer`; verify the effective deployed response rather than assuming source configuration is active. See [Security and privacy](security-and-privacy.md).
4. Verify opportunity and pipeline database requests.
5. Run the cron route manually with the secret.
6. Verify a controlled ingestion run and attachment storage.
7. Exercise the retry and dead-letter states with controlled failures.
8. Verify the Cron schedule is active and compare incoming labelled messages with completed ingestion runs to detect backlog growth.

## Rollback

Rollback the application deployment in Vercel, then verify database migrations remain backward-compatible before reversing schema changes. Do not reverse migrations without a reviewed data-preservation plan.
