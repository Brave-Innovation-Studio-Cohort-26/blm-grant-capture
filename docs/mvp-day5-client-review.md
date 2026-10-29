# Day 5: client preview readiness

## Preview status

The dashboard/API flow has passed local browser and Supabase checks. The
Supabase opportunities table is currently empty, so the live view shows its
empty state until real or explicitly approved sample records are available.
The hosted client preview is **not ready to share** until the two Railway
services below are deployed and checked over HTTPS.

## Deploy the API without changing the ingestion cron

Keep the existing pipeline service unchanged. In Railway, create a separate
service from the same repository:

1. Set the service root directory to `grant-pipeline`.
2. Select `railway.api.json` as its Railway config file. It points to
   `Dockerfile.api`, uses `/api/health` for the deployment health check, and
   does not configure a cron schedule.
3. Set service variables/secrets:
   - `DATABASE_URL`: Supabase project URL or PostgreSQL connection URI.
   - `SUPABASE_DB_PASSWORD`: password for the `grants_app` database role when
     using the project URL.
   - `SUPABASE_DB_USER`: `grants_app` (unless the connection URI already sets
     the role; keep it consistent).
   - `API_ACCESS_TOKEN`: a newly generated random value at least 32 characters
     long, different from the local development token.
   - `CORS_ORIGINS`: the exact HTTPS origin of the dashboard service, without
     a path or trailing slash.
4. Generate a Railway HTTPS domain for the service. Verify
   `https://<api-domain>/api/health` returns `{"status":"ok"}` and unauthenticated
   `GET /api/opportunities` returns HTTP 401.

## Deploy the dashboard

1. Create a second Railway service from the repository root (not
   `grant-pipeline`).
2. Select `railway.web.json`, which builds `Dockerfile.web` and serves only the
   static demo dashboard. The frontend container receives no database
   credential or API token.
3. Generate an HTTPS domain for this service.
4. Set the API's `CORS_ORIGINS` to exactly this dashboard origin, redeploy the
   API if needed. Set `window.GRANT_API_BASE` in
   `dashboard/demo/api-config.js` to `https://<api-domain>/api`, then deploy the
   dashboard. Open `https://<web-domain>/?api=1`.
5. Sign in with the API token shared out-of-band. Confirm the opportunity list
   and detail work. Never put the token in that URL.

## 5–10 minute walkthrough

1. Explain which fields are real: the live grant list and detail come from
   Supabase; the surrounding metrics and application/analytics panels remain
   illustrative.
2. Show that access requires the private preview token and sign out at the end.
3. Search for a funder or grant title; apply a status filter; move between
   result pages if enough records exist.
4. Open a grant and review its deadline, award amount, requirements, and
   document filenames. No private storage key or file download is exposed.
5. Be candid if the live table is empty. Do not imply that demo metrics,
   scores, calendar dates, or application stages are backed by production data.
6. Capture client feedback and record requests separately from this MVP scope.

## Client sharing checklist

- [ ] Both Railway services deployed with HTTPS and the correct config files.
- [ ] API health is 200; unauthenticated opportunity requests are 401.
- [ ] Authenticated requests succeed from the deployed dashboard origin.
- [ ] `CORS_ORIGINS` contains only the actual trusted dashboard origin.
- [ ] No database password or API token appears in source, query parameters,
  browser local storage, or deployment logs.
- [ ] Use real or client-approved sample grant data; otherwise disclose the
  empty live table.
- [ ] Send the URL and access token separately; rotate the token after review.

## Known limitations

- One shared bearer token, not individual reviewer identities or roles.
- No write/status-change controls, audit trail, or authentication recovery.
- Opportunity list/detail are live; dashboard metrics, scoring, calendar,
  applications, exports, and analytics remain demo-only.
- Documents show filenames only; there is no download or upload flow.
- No real opportunity records are currently seeded in Supabase.
- No deployed service has yet been validated; this repository workspace has no
  Railway or Docker CLI credentials/tools.
