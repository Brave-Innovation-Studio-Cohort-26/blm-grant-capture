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

### Automatic application links

`/api/cron/application-links` runs daily at 09:00 UTC. It takes up to `APPLICATION_LINK_BATCH_SIZE` active grants (default 10, maximum 20, `0` turns it off), searches the web for where to apply, and saves the link on the grant and its unsubmitted applications. Existing grants are worked through the same way, so no separate backfill is needed.

- It needs `ANTHROPIC_API_KEY` and web search enabled for that Claude organization. Each grant uses up to three web searches plus model tokens, billed to that key. `APPLICATION_LINK_MODEL` sets the model.
- A link is saved only if the page was really opened and contains the quote given as proof. Otherwise the grant is marked as not found and searched again after 60 days. Failed searches are retried after a day.
- A link a person entered is never replaced. Automatic links are labelled in the dashboard and should be checked before applying.
- GrantStation is never opened or searched.
- Review the first batch before raising the batch size: `SELECT title, funder, application_url, application_url_kind, application_url_status, application_url_note FROM grants.opportunities WHERE application_url_checked_at IS NOT NULL;`. Token and search counts are in the function logs.

### Automatic database migrations

Every production build runs `dashboard/scripts/migrate.py` before the new version goes live. It applies each new file in `dashboard/supabase/migrations/` in filename order and records it in `grants.schema_migrations`. If a migration fails, all pending migrations are rolled back, the build fails, and the previous version stays live. Preview builds skip this step.

One-time setup, in the Vercel project that serves production:

1. Add `MIGRATION_DATABASE_URL`, marked Sensitive, for the **Production** environment only. Use the Supabase transaction-pooler URI for the `postgres` owner role (port 6543, `sslmode=require`). The API and worker roles cannot change the schema.
2. Confirm **Settings → Build and Deployment → Build Command** is not overridden. A dashboard override replaces the command in `pyproject.toml`.
3. Redeploy and check that the build log says `Database is up to date.` or lists the applied files. A `MIGRATION_DATABASE_URL is not set` warning means migrations did not run.

Writing a migration:

- Name it `YYYYMMDD_description.sql`, dated after the newest existing file, and add it to `tests/validate_postgres_migrations.py`.
- Never edit a file after it has been applied; add a new one. An edited file stops the deployment.
- Keep it compatible with the version that is still live, because the database changes shortly before the code does.
- Do not use statements that cannot run in a transaction, such as `CREATE INDEX CONCURRENTLY`.
- Rolling back a deployment does not undo its migrations.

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
