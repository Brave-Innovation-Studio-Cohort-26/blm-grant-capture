# Operations runbook

## Scheduled ingestion

The cron route claims and processes **no more than one** eligible message per invocation; it does not drain a backlog. The current repository configuration requests one invocation daily at 07:00 UTC, but actual schedule activation must be verified in the hosting project. If the labelled inbox receives more than one eligible message per day, a backlog can grow indefinitely. Treat this as a service-capacity limitation and escalate to the service owner; do not promise a processing SLA based on the configured schedule alone.

Monitor ingestion run counts and states, Gmail API errors, extraction failures, attachment storage failures, and database connection failures.

## Retry policy

The policy's delay formula starts at 60 seconds and doubles, capped at one hour. With the configured maximum of five attempts, retries after failures 1–4 are due after 60, 120, 240, and 480 seconds. The fifth failed attempt moves the run to `dead_letter`; there is no 960-second automatic retry. A dead-letter run is not retried automatically.

An administrator can retry a failed or dead-letter run:

```text
POST /api/ingestion-runs/{message_id}/retry
```

Review the source message and attachment state before retrying a dead-letter run.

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
