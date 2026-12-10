# Operations runbook

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `ez-v2-review` (repository source branch; hosting/storage procedures require environment verification) | Audience: service and database operators | Owner: service operations owner (individual/contact to be designated).

## Scheduled ingestion

The cron route processes a bounded batch per invocation: default `GMAIL_BATCH_SIZE=5`, with a default 240-second batch time budget. It stops starting new messages when either limit is reached; an in-flight message is not preempted. The repository configuration requests one invocation weekly on Mondays at 07:00 UTC; production raises the batch to 20 messages with a 270-second budget. If the labelled inbox receives more than one run can process in a week, the remainder waits for the next run; trigger extra runs from **Vercel → Settings → Cron Jobs → Run**. Failed messages are retried on later runs, so with a weekly schedule a message can take up to five weeks to reach `dead_letter`. Verify schedule activation and tune the scheduler only after confirming the hosting plan/runtime limits; do not promise an SLA from repository configuration alone.

Monitor ingestion run counts and states, Gmail API errors, extraction failures, attachment storage failures, and database connection failures.

## Retry policy

The policy's delay formula starts at 60 seconds and doubles, capped at one hour. With the configured maximum of five attempts, retries after failures 1–4 are due after 60, 120, 240, and 480 seconds. The fifth failed attempt moves the run to `dead_letter`; there is no 960-second automatic retry. A dead-letter run is not retried automatically.

## Inspect and safely retry a failed ingestion run

The dashboard's **Ingestion activity** table shows recent status, start time, attempts, opportunity count, and last error. It does not expose a retry button or the Gmail message ID. The retry API is administrator-only.

1. In **Ingestion activity**, note the failed/dead-letter status, attempts, last error, and approximate start time.
2. As an administrator, use an approved authenticated API client to request `GET /api/ingestion-runs?limit=100`. Match the run by start time and failure details; record its `gmail_message_id`, `status`, `attempts`, `next_retry_at`, and `last_error`. The endpoint returns at most the latest 100 runs; if the run is older, ask the database/service operator to locate it rather than querying production with an unapproved tool.
3. Inspect the related Gmail message using the approved read-only account. Do not copy message bodies, attachments, or credentials into a ticket.
4. If object storage is configured, have an authorized storage operator check the private bucket for:
   - `emails/<message_id>/message.eml`
   - `emails/<message_id>/attachments/<sanitized_filename>`
   
   Use Supabase Storage or the organization's approved S3-compatible admin client. Verify only the required object's presence and metadata unless content inspection is approved. Never make the bucket public to troubleshoot.
5. Identify and resolve the underlying failure (for example, provider availability, configuration, or missing stored input). Do not retry repeatedly while the cause remains.
6. Retry only when the run status is `failed` or `dead_letter`:

```text
POST /api/ingestion-runs/{message_id}/retry
```

The request uses the authenticated administrator session. A successful response resembles `{"message_id":"<id>","status":"pending"}`. This resets the attempt count and prior error fields; it does not process the email immediately.

7. Verify the run is picked up by a subsequent approved worker/Cron invocation (an admin can trigger one immediately with **Run ingestion now** in the Ingestion activity panel) and check its new status, error, and opportunity count. Each invocation processes up to the configured batch size and time budget. A failed message is recorded and later eligible messages in the same batch are still attempted; investigate repeated failures rather than looping retries.

If a message ID is not in the latest-run listing, or if you cannot verify storage access, escalate to the service/database owner. Do not paste session cookies or storage secrets into documentation or support messages.

## Database backup and restore

The exact managed-database backup/PITR options depend on the organization's Supabase plan and configuration. Confirm that coverage with the Supabase project owner; a PostgreSQL database backup does **not** by itself back up the private object-storage bucket. Define retention, encryption, recovery-point objective (RPO), and recovery-time objective (RTO) before relying on backups.

The following is a PostgreSQL `pg_dump`/`pg_restore` template for a **disposable isolated restore target**. It assumes PostgreSQL client tools are installed and connection URIs are supplied through protected environment variables. Do not paste credentials into shell commands or restore over production without an approved incident plan.

PowerShell backup (replace the destination path and set `SOURCE_DATABASE_URL` from the approved secret store):

```powershell
$backup = Join-Path $PWD ("grants-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".dump")
pg_dump --format=custom --no-owner --no-acl --schema=grants --dbname="$env:SOURCE_DATABASE_URL" --file="$backup"
if ($LASTEXITCODE -ne 0) { throw "pg_dump failed; do not treat the backup as complete." }
Get-FileHash -Algorithm SHA256 $backup
```

Store the dump and hash in the approved encrypted backup location with restricted access. Record which database and timestamp it represents.

Restore into a newly created **isolated** PostgreSQL database (set `RESTORE_DATABASE_URL` only after verifying it points at that disposable target):

```powershell
pg_restore --clean --if-exists --no-owner --no-acl --dbname="$env:RESTORE_DATABASE_URL" "$backup"
if ($LASTEXITCODE -ne 0) { throw "pg_restore failed; keep the target isolated and investigate." }
```

Then apply/verify the expected schema and migrations, database role grants, and row-level-security policies; run the migration validator and application tests against the isolated restore; verify representative records and storage references. The dump does not contain attachment objects: restore the bucket separately using the organization's approved Supabase Storage backup procedure and verify object keys. Do not reconnect production traffic until the service owner approves the restore and a cutover plan.

## Backups and recovery

Back up operational records and private attachments according to organizational recovery objectives. Restore database and storage changes together where message provenance must remain consistent.

Before production restoration:

1. Pause scheduled ingestion in the hosting environment and confirm no new ingestion runs are starting. The repository schedule alone does not pause an already deployed Cron.
2. Snapshot the current database and storage state.
3. Restore or stage the recovery copy.
4. Verify migrations and database role grants.
5. Run `/api/health`.
6. Re-enable cron only after a controlled smoke test.

## Escalation ownership

| Problem | First owner |
| --- | --- |
| Login, account, or role access | Workspace administrator |
| Grant fit, application status, award decision, or uncertain policy | Foundation grant workflow owner |
| Gmail, LLM provider, ingestion run, or attachment storage | Service operations owner |
| Deployment, CSP/response headers, or outage | Deployment/service owner; security contact for suspected exposure |
| Database restore or storage recovery | Supabase project/database owner plus service owner |

Individual names and contact channels are not configured in this repository. The organization must publish the appropriate names and approved contact method before using this runbook as an incident procedure.
