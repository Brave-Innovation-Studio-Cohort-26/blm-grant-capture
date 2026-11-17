# Operations runbook

## Scheduled ingestion

The cron route claims and processes one pending message per invocation. Scheduled runs do not process a backlog as one batch.

Monitor ingestion run counts and states, Gmail API errors, extraction failures, attachment storage failures, and database connection failures.

## Retry policy

Failed runs use delays of 60, 120, 240, 480, and 960 seconds, capped at one hour. At attempt five, the run moves to `dead_letter` and is not retried automatically.

An administrator can retry a failed or dead-letter run:

```text
POST /api/ingestion-runs/{message_id}/retry
```

Review the source message and attachment state before retrying a dead-letter run.

## Backups and recovery

Back up operational records and private attachments according to organizational recovery objectives. Restore database and storage changes together where message provenance must remain consistent.

Before production restoration:

1. Stop scheduled ingestion.
2. Snapshot the current database and storage state.
3. Restore or stage the recovery copy.
4. Verify migrations and database role grants.
5. Run `/api/health`.
6. Re-enable cron only after a controlled smoke test.
