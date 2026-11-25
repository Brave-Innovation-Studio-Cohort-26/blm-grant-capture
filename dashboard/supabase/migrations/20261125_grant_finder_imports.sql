BEGIN;

-- Staged bulk Grant Finder imports and source-preserving structured records.
-- Safe additive migration: no existing opportunity, application, or audit rows are changed.
ALTER TABLE grants.opportunities
    ADD COLUMN IF NOT EXISTS support_type text NOT NULL DEFAULT 'cash_grant';

DO $migration$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'opportunities_support_type_check'
          AND conrelid = 'grants.opportunities'::regclass
    ) THEN
        ALTER TABLE grants.opportunities
            ADD CONSTRAINT opportunities_support_type_check
            CHECK (support_type IN ('cash_grant', 'in_kind_donation', 'sponsorship', 'other'));
    END IF;
END
$migration$;
ALTER TABLE grants.audit_events
    DROP CONSTRAINT IF EXISTS audit_events_entity_type_check,
    DROP CONSTRAINT IF EXISTS audit_events_action_check;
ALTER TABLE grants.audit_events
    ADD CONSTRAINT audit_events_entity_type_check
        CHECK (entity_type IN ('opportunity', 'application', 'receipt', 'grant_import_batch')),
    ADD CONSTRAINT audit_events_action_check
        CHECK (action IN ('create', 'update', 'decision', 'receipt_recorded', 'bulk_import_create', 'bulk_import_commit'));

CREATE TABLE IF NOT EXISTS grants.grant_import_batches (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    filename text NOT NULL,
    content_type text NOT NULL,
    file_sha256 text NOT NULL UNIQUE,
    source_file bytea NOT NULL,
    status text NOT NULL DEFAULT 'preview'
        CHECK (status IN ('preview', 'committed', 'failed')),
    preview_records jsonb NOT NULL DEFAULT '[]'::jsonb,
    warnings jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_by text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    committed_at timestamptz
);

CREATE TABLE IF NOT EXISTS grants.grant_finder_records (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    import_batch_id bigint NOT NULL
        REFERENCES grants.grant_import_batches(id) ON DELETE RESTRICT,
    opportunity_id bigint NOT NULL
        REFERENCES grants.opportunities(opportunity_id) ON DELETE RESTRICT,
    identity_key text NOT NULL UNIQUE,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS grant_finder_records_opportunity_idx
    ON grants.grant_finder_records(opportunity_id);
CREATE INDEX IF NOT EXISTS grant_import_batches_created_at_idx
    ON grants.grant_import_batches(created_at DESC);

REVOKE ALL ON grants.grant_import_batches, grants.grant_finder_records FROM PUBLIC;
DO $migration$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        REVOKE ALL ON grants.grant_import_batches, grants.grant_finder_records FROM anon;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
        REVOKE ALL ON grants.grant_import_batches, grants.grant_finder_records FROM authenticated;
    END IF;
END
$migration$;
GRANT SELECT, INSERT, UPDATE ON grants.grant_import_batches, grants.grant_finder_records TO grants_app;
REVOKE ALL ON grants.grant_import_batches, grants.grant_finder_records FROM grants_api;
GRANT SELECT (
    id, filename, content_type, file_sha256, status, preview_records,
    warnings, created_by, created_at, committed_at
) ON grants.grant_import_batches TO grants_api;
GRANT SELECT ON grants.grant_finder_records TO grants_api;
GRANT USAGE, SELECT, UPDATE ON SEQUENCE
    grants.grant_import_batches_id_seq,
    grants.grant_finder_records_id_seq
TO grants_app;

ALTER TABLE grants.grant_import_batches ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.grant_finder_records ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS grant_import_batches_app_access ON grants.grant_import_batches;
CREATE POLICY grant_import_batches_app_access ON grants.grant_import_batches
    FOR ALL TO grants_app USING (true) WITH CHECK (true);
DROP POLICY IF EXISTS grant_finder_records_app_access ON grants.grant_finder_records;
CREATE POLICY grant_finder_records_app_access ON grants.grant_finder_records
    FOR ALL TO grants_app USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS grant_import_batches_api_read ON grants.grant_import_batches;
CREATE POLICY grant_import_batches_api_read ON grants.grant_import_batches
    FOR SELECT TO grants_api USING (true);
DROP POLICY IF EXISTS grant_finder_records_api_read ON grants.grant_finder_records;
CREATE POLICY grant_finder_records_api_read ON grants.grant_finder_records
    FOR SELECT TO grants_api USING (true);

COMMIT;
