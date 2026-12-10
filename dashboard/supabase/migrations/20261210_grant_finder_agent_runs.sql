BEGIN;

-- Tracks scheduled Grant Finder (Claude Managed Agent) sessions and the import
-- preview each one produced. Additive only: no existing rows are changed.
-- Agent results land as a normal grant_import_batches preview; nothing reaches
-- grants.opportunities until a contributor confirms that preview.
CREATE TABLE IF NOT EXISTS grants.grant_finder_runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_id text NOT NULL UNIQUE,
    status text NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'imported', 'no_records', 'failed')),
    import_batch_id bigint
        REFERENCES grants.grant_import_batches(id) ON DELETE RESTRICT,
    accepted_count integer NOT NULL DEFAULT 0,
    rejected_count integer NOT NULL DEFAULT 0,
    last_error text,
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);

CREATE INDEX IF NOT EXISTS grant_finder_runs_status_idx
    ON grants.grant_finder_runs(status, started_at DESC);

REVOKE ALL ON grants.grant_finder_runs FROM PUBLIC;
DO $migration$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        REVOKE ALL ON grants.grant_finder_runs FROM anon;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
        REVOKE ALL ON grants.grant_finder_runs FROM authenticated;
    END IF;
END
$migration$;
GRANT SELECT, INSERT, UPDATE ON grants.grant_finder_runs TO grants_app;
GRANT SELECT ON grants.grant_finder_runs TO grants_api;
GRANT USAGE, SELECT ON SEQUENCE grants.grant_finder_runs_id_seq TO grants_app;

ALTER TABLE grants.grant_finder_runs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS grant_finder_runs_app_access ON grants.grant_finder_runs;
CREATE POLICY grant_finder_runs_app_access ON grants.grant_finder_runs
    FOR ALL TO grants_app USING (true) WITH CHECK (true);
DROP POLICY IF EXISTS grant_finder_runs_api_read ON grants.grant_finder_runs;
CREATE POLICY grant_finder_runs_api_read ON grants.grant_finder_runs
    FOR SELECT TO grants_api USING (true);

COMMIT;
