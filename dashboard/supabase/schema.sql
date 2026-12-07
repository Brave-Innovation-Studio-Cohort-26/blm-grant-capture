-- Safe, repeatable bootstrap for a NEW Supabase project.
--
-- This creates the dashboard and capture tables used by the SQLAlchemy models.
-- It never drops or alters existing tables. If an existing opportunities
-- table has a different shape, stop and reconcile it before proceeding.
--
-- Apply using the Supabase SQL Editor as the project database owner. Set the
-- Set both role passwords separately; never commit database URLs or passwords.

CREATE SCHEMA IF NOT EXISTS grants;

CREATE TABLE IF NOT EXISTS grants.opportunities (
    opportunity_id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title                          text NOT NULL,
    funder                         text,
    number_previous_applications   integer NOT NULL DEFAULT 0
                                       CHECK (number_previous_applications >= 0),
    deadline                       date,
    award_amount                   numeric(12,2),
    status                         text NOT NULL DEFAULT 'needs_review'
                                       CHECK (status IN
                                              ('needs_review', 'pending', 'approved',
                                               'rejected', 'in_progress', 'completed',
                                               'expired')),
    created_at                     timestamptz NOT NULL DEFAULT now()
);

DO $$
BEGIN
    IF NOT (
        SELECT count(*) = 8
        FROM information_schema.columns
        WHERE table_schema = 'grants'
          AND table_name = 'opportunities'
          AND column_name IN (
              'opportunity_id', 'title', 'funder',
              'number_previous_applications', 'deadline', 'award_amount',
              'status', 'created_at'
          )
    ) THEN
        RAISE EXCEPTION
            'grants.opportunities does not match the MVP schema; no existing data was changed';
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS grants.requirements (
    id                    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    opportunity_id        bigint NOT NULL
                              REFERENCES grants.opportunities(opportunity_id)
                              ON DELETE CASCADE,
    description           text NOT NULL,
    application_type      text NOT NULL
                              CHECK (application_type IN
                                     ('email_letter', 'web_form', 'application')),
    evidence_text         text,
    ai_rating             smallint CHECK (ai_rating BETWEEN 0 AND 10),
    created_at            timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS grants.documents (
    id                    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    opportunity_id        bigint NOT NULL
                              REFERENCES grants.opportunities(opportunity_id)
                              ON DELETE CASCADE,
    filename              text NOT NULL,
    s3_object_key         text NOT NULL,
    extracted_text        text,
    created_at            timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS grants.ingestion_runs (
    gmail_message_id    text PRIMARY KEY,
    status              text NOT NULL
                            CHECK (status IN
                                   ('pending', 'processing', 'failed', 'dead_letter', 'processed')),
    attempts            integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    started_at          timestamptz,
    next_retry_at       timestamptz,
    processed_at        timestamptz,
    opportunity_count   integer,
    last_error          text
);
CREATE INDEX IF NOT EXISTS ingestion_runs_retry_idx
    ON grants.ingestion_runs (status, next_retry_at, started_at);

DO $$
BEGIN
    IF (
        SELECT count(*) <> 7
        FROM information_schema.columns
        WHERE table_schema = 'grants'
          AND table_name = 'requirements'
          AND column_name IN (
              'id', 'opportunity_id', 'description', 'application_type',
              'evidence_text', 'ai_rating', 'created_at'
          )
    ) THEN
        RAISE EXCEPTION
            'grants.requirements does not match the MVP schema; no existing data was changed';
    END IF;

    IF (
        SELECT count(*) <> 6
        FROM information_schema.columns
        WHERE table_schema = 'grants'
          AND table_name = 'documents'
          AND column_name IN (
              'id', 'opportunity_id', 'filename', 's3_object_key',
              'extracted_text', 'created_at'
          )
    ) THEN
        RAISE EXCEPTION
            'grants.documents does not match the MVP schema; no existing data was changed';
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS opportunities_status_idx
    ON grants.opportunities (status);

CREATE INDEX IF NOT EXISTS opportunities_deadline_idx
    ON grants.opportunities (deadline)
    WHERE deadline IS NOT NULL;

CREATE INDEX IF NOT EXISTS requirements_opportunity_id_idx
    ON grants.requirements (opportunity_id);

CREATE INDEX IF NOT EXISTS documents_opportunity_id_idx
    ON grants.documents (opportunity_id);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'grants_app') THEN
        CREATE ROLE grants_app
            LOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOINHERIT
            NOREPLICATION
            NOBYPASSRLS;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'grants_api') THEN
        CREATE ROLE grants_api
            LOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOINHERIT
            NOREPLICATION
            NOBYPASSRLS;
    END IF;
END
$$;

REVOKE ALL ON SCHEMA grants FROM grants_app;
GRANT USAGE ON SCHEMA grants TO grants_app;
REVOKE ALL ON SCHEMA grants FROM grants_api;
GRANT USAGE ON SCHEMA grants TO grants_api;

REVOKE ALL PRIVILEGES ON TABLE
    grants.opportunities,
    grants.requirements,
    grants.documents,
    grants.ingestion_runs
    FROM grants_app;
GRANT SELECT, INSERT, UPDATE
    ON TABLE grants.opportunities, grants.requirements, grants.documents,
             grants.ingestion_runs
    TO grants_app;

REVOKE ALL PRIVILEGES ON TABLE
    grants.opportunities,
    grants.requirements,
    grants.documents,
    grants.ingestion_runs
    FROM grants_api;
GRANT SELECT
    ON TABLE grants.opportunities, grants.requirements, grants.documents,
             grants.ingestion_runs
    TO grants_api;

REVOKE ALL PRIVILEGES ON SEQUENCE
    grants.opportunities_opportunity_id_seq,
    grants.requirements_id_seq,
    grants.documents_id_seq
    FROM grants_app;
GRANT USAGE, SELECT, UPDATE
    ON SEQUENCE
        grants.opportunities_opportunity_id_seq,
        grants.requirements_id_seq,
        grants.documents_id_seq
    TO grants_app;

-- Supabase enables RLS on tables created in the SQL editor. The API connects
-- as grants_api and the Vercel Cron handler as grants_app, not as browser roles.
ALTER TABLE grants.opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.requirements ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.ingestion_runs ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'grants'
          AND tablename = 'opportunities'
          AND policyname = 'grants_app_backend_access'
    ) THEN
        CREATE POLICY grants_app_backend_access ON grants.opportunities
            FOR ALL TO grants_app USING (true) WITH CHECK (true);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'grants'
          AND tablename = 'requirements'
          AND policyname = 'grants_app_backend_access'
    ) THEN
        CREATE POLICY grants_app_backend_access ON grants.requirements
            FOR ALL TO grants_app USING (true) WITH CHECK (true);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'grants'
          AND tablename = 'documents'
          AND policyname = 'grants_app_backend_access'
    ) THEN
        CREATE POLICY grants_app_backend_access ON grants.documents
            FOR ALL TO grants_app USING (true) WITH CHECK (true);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'grants'
          AND tablename = 'ingestion_runs'
          AND policyname = 'grants_app_backend_access'
    ) THEN
        CREATE POLICY grants_app_backend_access ON grants.ingestion_runs
            FOR ALL TO grants_app USING (true) WITH CHECK (true);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'grants'
          AND tablename = 'opportunities'
          AND policyname = 'grants_api_read_access'
    ) THEN
        CREATE POLICY grants_api_read_access ON grants.opportunities
            FOR SELECT TO grants_api USING (true);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'grants'
          AND tablename = 'requirements'
          AND policyname = 'grants_api_read_access'
    ) THEN
        CREATE POLICY grants_api_read_access ON grants.requirements
            FOR SELECT TO grants_api USING (true);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'grants'
          AND tablename = 'documents'
          AND policyname = 'grants_api_read_access'
    ) THEN
        CREATE POLICY grants_api_read_access ON grants.documents
            FOR SELECT TO grants_api USING (true);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'grants'
          AND tablename = 'ingestion_runs'
          AND policyname = 'grants_api_read_access'
    ) THEN
        CREATE POLICY grants_api_read_access ON grants.ingestion_runs
            FOR SELECT TO grants_api USING (true);
    END IF;
END
$$;

ALTER DEFAULT PRIVILEGES IN SCHEMA grants
    REVOKE ALL ON TABLES FROM grants_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA grants
    GRANT SELECT, INSERT, UPDATE ON TABLES TO grants_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA grants
    REVOKE ALL ON SEQUENCES FROM grants_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA grants
    GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO grants_app;

-- The expected MVP tables should now exist, with no sample data inserted.
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'grants'
  AND table_name IN ('opportunities', 'requirements', 'documents', 'ingestion_runs')
ORDER BY table_name;
