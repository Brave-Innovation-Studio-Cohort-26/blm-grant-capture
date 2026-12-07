-- Bound Gmail ingestion retries and make failed runs observable and manageable.
-- Apply once as the database owner after the existing schema and migrations.
BEGIN;

ALTER TABLE grants.ingestion_runs
    ADD COLUMN IF NOT EXISTS next_retry_at timestamptz;

ALTER TABLE grants.ingestion_runs
    DROP CONSTRAINT IF EXISTS ingestion_runs_status_check;
ALTER TABLE grants.ingestion_runs
    ADD CONSTRAINT ingestion_runs_status_check
    CHECK (status IN ('pending', 'processing', 'failed', 'dead_letter', 'processed'));

UPDATE grants.ingestion_runs
SET status = 'dead_letter', next_retry_at = NULL
WHERE status = 'failed' AND attempts >= 5;

UPDATE grants.ingestion_runs
SET next_retry_at = now()
WHERE status = 'failed' AND next_retry_at IS NULL;

CREATE INDEX IF NOT EXISTS ingestion_runs_retry_idx
    ON grants.ingestion_runs (status, next_retry_at, started_at);

COMMIT;
