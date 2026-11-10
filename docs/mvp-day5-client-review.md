# Client preview readiness

The active client preview is the `dashboard_2` application deployed as a
single Vercel project with Supabase. Do not use the legacy `grant-pipeline`
service or the retired Railway deployment instructions.

## Deploy and verify the preview

1. Import the repository into Vercel and set **Root Directory** to
   `dashboard_2`.
2. Configure the staging values from [`dashboard_2/README.md`](../dashboard_2/README.md),
   including distinct `API_DATABASE_URL` and `WORKER_DATABASE_URL` credentials,
   Supabase Auth and Storage settings, Gmail and Gemini credentials, and a
   strong `CRON_SECRET`. Keep all credentials server-side.
3. Set `AUTH_COOKIE_SECURE=true` and deploy.
4. Verify `/api/health` succeeds. Confirm unauthenticated requests to
   `/api/opportunities` and `/api/ingestion-runs` are rejected.
5. Sign in with an administrator-provisioned Supabase Auth account. Confirm
   the opportunity list and detail pages load from the staging database.
6. Test one staging message through the bounded ingestion flow. Confirm its
   run state is visible and a subsequent run does not duplicate completed
   work.
7. Share the preview URL only with intended reviewers. Do not include
   credentials in the URL or browser-facing configuration.

## Client walkthrough

1. Show live opportunities and their details from Supabase; disclose when the
   staging database is empty.
2. Review grant deadlines, award amounts, requirements, and document metadata
   against source evidence. Extraction is a draft and requires human review.
3. Explain that raw email and attachments stay in private Supabase Storage;
   the dashboard currently shows document metadata rather than downloads.
4. Distinguish live API-backed views from any remaining illustrative demo
   screens.
5. Collect feedback separately from production access or data changes.

## Readiness checklist

- [ ] Vercel project root is `dashboard_2`.
- [ ] Staging Supabase roles, Auth, schema, and private Storage are configured.
- [ ] Vercel secrets use separate read-only API and worker database roles.
- [ ] Health, unauthenticated access rejection, and signed-in UI are verified.
- [ ] One bounded staging ingestion and idempotent retry are verified.
- [ ] Only intended reviewers can sign in; no secret is exposed to the browser.
