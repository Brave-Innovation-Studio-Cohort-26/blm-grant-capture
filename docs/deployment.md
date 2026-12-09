# Deployment runbook

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `ez-v2-review` (repository source branch; no release version is declared) | Audience: deployment owners | Owner: deployment owner (individual/contact to be designated).

## Vercel

The repository configures `dashboard/app/main.py` as the serverless FastAPI app. The current `dashboard/vercel.json` schedule requests `/api/cron/ingest` daily at 07:00 UTC. This is repository configuration, not a guarantee that a Vercel project has deployed it, enabled Cron, or is successfully invoking it. Each invocation processes a bounded batch: by default, up to 5 eligible messages, subject to the configured 240-second batch time budget. The current repository schedule requests one invocation daily at 07:00 UTC, so the default configured ceiling is 5 messages/day. This is repository configuration, not proof that the hosted Cron is active or healthy.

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
