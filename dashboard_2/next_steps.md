# Dashboard 2: Remaining Staging Steps

This checklist is for validating `dashboard_2` with staging services. It does
not require Railway. Do not use production mail, databases, or storage until
the staging flow has been verified.

## Already completed

- Created a Supabase staging project and applied `supabase/schema.sql`.
- Set passwords for the `grants_api` and `grants_app` database roles.
- Created a private Supabase Storage bucket and S3 credentials.
- Created a staging dashboard reviewer account.
- Configured local Supabase settings in the ignored `.env` file.
- Confirmed `/api/health` returns `{"status":"ok"}` and the dashboard displays
  an empty opportunities list.

Keep `.env`, `credentials.json`, OAuth tokens, passwords, and API keys private.
Never paste their contents into chat, commit them, or put them in browser-facing
variables.

## 1. Set up Gmail read-only OAuth

1. In Google Cloud Console, create or select a staging project and enable the
   Gmail API.
2. Configure the OAuth consent screen. Keep the app in Testing while validating
   staging, and add the Gmail account used for testing as an allowed test user.
3. Create an OAuth client with application type **Desktop app** and download
   its client JSON file.
4. Save that file in the `dashboard_2` folder as `credentials.json`. This file
   is ignored by Git.
5. In the test Gmail account, create a label. The default label is
   `opportunities`; if you use another name, set `GMAIL_LABEL` in `.env` to
   match it exactly.
6. Put exactly one test grant email under that label. Avoid labeling unrelated
   or production messages.
7. From PowerShell, in the `dashboard_2` directory, run:

   ```powershell
   py -3 -m app.ingestion.gmail_client --auth
   ```

8. Complete Google's consent flow for the staging account. The requested scope
   is read-only Gmail access. The command writes the resulting client ID,
   client secret, and refresh token to the ignored `.env` file.
9. Confirm `.env` has `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, and
   `GMAIL_REFRESH_TOKEN`. Do not display or share their values.

If Google reports that the OAuth app is unverified, only continue through the
warning if you control the Cloud project, recognize the app, and intended to
authorize this staging account. Do not authorize a credential from an
untrusted source.

## 2. Configure Claude for staging

1. Create an Anthropic API key at console.anthropic.com in the account intended
   for staging.
2. Add it to `.env` as `ANTHROPIC_API_KEY`.
3. Set `LLM_PROVIDER=claude` (the default). `ANTHROPIC_MODEL` defaults to
   `claude-opus-5-5`; `ANTHROPIC_EFFORT` defaults to `high`. Gemini remains
   available with `LLM_PROVIDER=gemini` and `GEMINI_API_KEY`.
4. Keep the key server-side. Do not add it to static files, HTML, JavaScript,
   or any `NEXT_PUBLIC_` variable.

## 3. Run one controlled ingestion

1. Confirm that the staging `.env` contains the `WORKER_DATABASE_URL` for
   `grants_app`, Gmail credentials, Anthropic key, and private Storage settings.
2. Confirm `GMAIL_LABEL` points only to the label containing the one test
   message.
3. From PowerShell in `dashboard_2`, run:

   ```powershell
   py -3 -m app.run_worker
   ```

4. The command should process at most one message. Review its terminal output
   for a successful result. If it fails, stop and resolve the reported issue
   before retrying.
5. Refresh the dashboard. Verify the opportunity and ingestion-run status are
   visible to the signed-in reviewer.
6. In Supabase, verify the source email and any attachments are in the private
   bucket, and that the extracted grant, requirements, and document references
   are present in the staging database.
7. Review the extracted values and evidence quotes against the source email
   and attachment. Extraction is a draft for human review, not authoritative
   grant information.
8. Run the worker once more with the same message still labeled. Confirm the
   completed message is not processed into duplicate records.

The worker only processes one message per invocation, but repeated manual
invocations can process additional pending messages. Keep the staging label
limited to messages you intend to test.

## 4. Deploy the standalone app to Vercel

Do this after the controlled local run succeeds.

1. Import the repository into Vercel and set **Root Directory** to
   `dashboard_2`.
2. Add the server-side variables from `README.md`. Use separate credentials:
   `API_DATABASE_URL` for the read-only `grants_api` role and
   `WORKER_DATABASE_URL` for the write-capable `grants_app` role.
3. Add a strong, randomly generated `CRON_SECRET` of at least 32 characters.
   Do not use the database password or another service's secret for this.
4. Set `AUTH_COOKIE_SECURE=true` for the deployed site. Configure all Gmail,
   Anthropic, and Storage credentials as server-side secrets; do not expose them
   to the browser.
5. Check the Vercel plan's current cron frequency and function-duration limits.
   `vercel.json` requests a 300-second function duration and schedules
   `/api/cron/ingest` daily at 07:00 UTC; the selected plan must support the
   required limits.
6. Deploy, then verify:
   - `/api/health` returns `{"status":"ok"}`.
   - Unauthenticated `/api/opportunities` and `/api/ingestion-runs` requests
     are rejected.
   - A provisioned reviewer can sign in and view the staging data.
7. Trigger or wait for one scheduled staging run. Confirm it processes no more
   than one message and records the run in the dashboard. Avoid repeated
   manual triggers unless the staging label and message set are intentionally
   prepared for them.

## Before using production data

- Repeat the setup with production resources only after staging tests pass.
- Review account access, database role grants, private bucket permissions,
  retention expectations, and Vercel secrets with the project owner.
- Start production with a narrowly controlled Gmail label and verify each
  resulting opportunity before relying on extracted data.
- Monitor ingestion runs and provider usage. The scheduled job is bounded per
  invocation, but external calls and repeated invocations can still incur
  costs.
