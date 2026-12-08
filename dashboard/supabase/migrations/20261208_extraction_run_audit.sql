-- Record extraction provenance without duplicating sensitive source text in Postgres.
-- The exact request snapshot is stored in the existing private Supabase Storage bucket.
BEGIN;

CREATE TABLE IF NOT EXISTS grants.extraction_runs (
    id uuid PRIMARY KEY,
    gmail_message_id text NOT NULL,
    status text NOT NULL CHECK (status IN ('started', 'succeeded', 'failed')),
    input_sha256 text NOT NULL CHECK (input_sha256 ~ '^[0-9a-f]{64}$'),
    input_storage_key text,
    expires_at timestamptz NOT NULL DEFAULT (now() + interval '30 days'),
    snapshot_purged_at timestamptz,
    system_prompt_sha256 text NOT NULL CHECK (system_prompt_sha256 ~ '^[0-9a-f]{64}$'),
    parser_hints_sha256 text NOT NULL CHECK (parser_hints_sha256 ~ '^[0-9a-f]{64}$'),
    prompt_version text NOT NULL,
    provider text NOT NULL,
    model text NOT NULL,
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    opportunity_count integer CHECK (opportunity_count IS NULL OR opportunity_count >= 0),
    error_type text,
    CHECK (
        (status = 'started' AND finished_at IS NULL)
        OR (status IN ('succeeded', 'failed') AND finished_at IS NOT NULL)
    )
);
CREATE INDEX IF NOT EXISTS extraction_runs_message_idx
    ON grants.extraction_runs (gmail_message_id, started_at DESC);

ALTER TABLE grants.extraction_runs ENABLE ROW LEVEL SECURITY;
REVOKE ALL PRIVILEGES ON grants.extraction_runs FROM PUBLIC, grants_api, grants_app;
GRANT SELECT, INSERT, UPDATE ON grants.extraction_runs TO grants_app;
DROP POLICY IF EXISTS grants_app_extraction_runs ON grants.extraction_runs;
CREATE POLICY grants_app_extraction_runs ON grants.extraction_runs
    FOR ALL TO grants_app USING (true) WITH CHECK (true);

COMMIT;
