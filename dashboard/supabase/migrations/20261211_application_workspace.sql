-- Application workspace, submission evidence, correspondence and post-award obligations.
ALTER TABLE grants.grant_applications ADD COLUMN IF NOT EXISTS portal_url text;
-- Apply after the existing numbered migrations. Private object storage remains in Supabase Storage.
CREATE TABLE IF NOT EXISTS grants.application_documents (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 application_id bigint NOT NULL REFERENCES grants.grant_applications(id) ON DELETE CASCADE,
 filename text NOT NULL, object_key text NOT NULL UNIQUE, content_type text NOT NULL,
 size_bytes bigint NOT NULL CHECK (size_bytes > 0), category text NOT NULL DEFAULT 'supporting',
 version integer NOT NULL DEFAULT 1 CHECK (version > 0), uploaded_by uuid,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS application_documents_app_idx ON grants.application_documents(application_id, created_at);
CREATE TABLE IF NOT EXISTS grants.application_budgets (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 application_id bigint NOT NULL REFERENCES grants.grant_applications(id) ON DELETE CASCADE,
 version integer NOT NULL DEFAULT 1, line_items jsonb NOT NULL DEFAULT '[]'::jsonb,
 narrative text, requested_total numeric(12,2) NOT NULL DEFAULT 0 CHECK(requested_total >= 0),
 created_by uuid, created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(application_id, version)
);
CREATE TABLE IF NOT EXISTS grants.application_submissions (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 application_id bigint NOT NULL REFERENCES grants.grant_applications(id) ON DELETE CASCADE,
 channel text NOT NULL CHECK(channel IN ('portal','email','other')),
 destination text NOT NULL, submitted_at timestamptz NOT NULL,
 confirmation_reference text, evidence_document_id bigint REFERENCES grants.application_documents(id),
 package_document_id bigint REFERENCES grants.application_documents(id),
 submitted_by uuid, notes text, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS application_submissions_app_idx ON grants.application_submissions(application_id, submitted_at DESC);
CREATE TABLE IF NOT EXISTS grants.application_correspondence (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 application_id bigint NOT NULL REFERENCES grants.grant_applications(id) ON DELETE CASCADE,
 direction text NOT NULL CHECK(direction IN ('incoming','outgoing')),
 channel text NOT NULL, contact text, subject text, summary text NOT NULL,
 occurred_at timestamptz NOT NULL DEFAULT now(), follow_up_due date,
 follow_up_owner uuid, completed_at timestamptz, created_by uuid,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS application_correspondence_app_idx ON grants.application_correspondence(application_id, occurred_at DESC);
CREATE TABLE IF NOT EXISTS grants.grant_obligations (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 application_id bigint NOT NULL REFERENCES grants.grant_applications(id) ON DELETE CASCADE,
 title text NOT NULL, description text, obligation_type text NOT NULL DEFAULT 'report',
 due_date date, owner_id uuid, status text NOT NULL DEFAULT 'pending'
   CHECK(status IN ('pending','in_progress','submitted','accepted','overdue','waived')),
 evidence_document_id bigint REFERENCES grants.application_documents(id),
 completed_at timestamptz, created_by uuid, created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS grant_obligations_due_idx ON grants.grant_obligations(status,due_date);
GRANT SELECT, INSERT, UPDATE, DELETE ON grants.application_documents, grants.application_budgets,
 grants.application_submissions, grants.application_correspondence, grants.grant_obligations TO grants_app;
GRANT SELECT ON grants.application_documents, grants.application_budgets,
 grants.application_submissions, grants.application_correspondence, grants.grant_obligations TO grants_api;
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA grants TO grants_app;
ALTER TABLE grants.application_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.application_budgets ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.application_submissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.application_correspondence ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.grant_obligations ENABLE ROW LEVEL SECURITY;
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['application_documents','application_budgets','application_submissions','application_correspondence','grant_obligations'] LOOP
  EXECUTE format('DROP POLICY IF EXISTS grants_app_backend_access ON grants.%I',t);
  EXECUTE format('CREATE POLICY grants_app_backend_access ON grants.%I FOR ALL TO grants_app USING (true) WITH CHECK (true)',t);
  EXECUTE format('DROP POLICY IF EXISTS grants_api_read_access ON grants.%I',t);
  EXECUTE format('CREATE POLICY grants_api_read_access ON grants.%I FOR SELECT TO grants_api USING (true)',t);
 END LOOP;
END $$;


-- Reusable organization profile, application narrative drafts, and internal review.
CREATE TABLE IF NOT EXISTS grants.organization_profiles (
 id smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
 legal_name text NOT NULL DEFAULT '',
 mission text NOT NULL DEFAULT '',
 ein text NOT NULL DEFAULT '',
 address jsonb NOT NULL DEFAULT '{}'::jsonb,
 contact jsonb NOT NULL DEFAULT '{}'::jsonb,
 programs jsonb NOT NULL DEFAULT '[]'::jsonb,
 standard_answers jsonb NOT NULL DEFAULT '{}'::jsonb,
 updated_by uuid,
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS grants.application_narratives (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 application_id bigint NOT NULL REFERENCES grants.grant_applications(id) ON DELETE CASCADE,
 sections jsonb NOT NULL DEFAULT '{}'::jsonb,
 version integer NOT NULL DEFAULT 1,
 created_by uuid,
 created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(application_id, version)
);
CREATE TABLE IF NOT EXISTS grants.application_reviews (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 application_id bigint NOT NULL REFERENCES grants.grant_applications(id) ON DELETE CASCADE,
 reviewer_id uuid NOT NULL,
 decision text NOT NULL CHECK (decision IN ('changes_requested','approved')),
 comments text,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS application_reviews_app_idx ON grants.application_reviews(application_id, created_at DESC);
GRANT SELECT, INSERT, UPDATE, DELETE ON grants.organization_profiles, grants.application_narratives, grants.application_reviews TO grants_app;
GRANT SELECT ON grants.organization_profiles, grants.application_narratives, grants.application_reviews TO grants_api;
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA grants TO grants_app;
ALTER TABLE grants.organization_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.application_narratives ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.application_reviews ENABLE ROW LEVEL SECURITY;
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['organization_profiles','application_narratives','application_reviews'] LOOP
  EXECUTE format('DROP POLICY IF EXISTS grants_app_backend_access ON grants.%I',t);
  EXECUTE format('CREATE POLICY grants_app_backend_access ON grants.%I FOR ALL TO grants_app USING (true) WITH CHECK (true)',t);
  EXECUTE format('DROP POLICY IF EXISTS grants_api_read_access ON grants.%I',t);
  EXECUTE format('CREATE POLICY grants_api_read_access ON grants.%I FOR SELECT TO grants_api USING (true)',t);
 END LOOP;
END $$;
