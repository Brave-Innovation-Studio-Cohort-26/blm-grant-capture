-- Cycle-specific application tracking and auditable installment receipts.
-- Apply once as the database owner after the base schema and pipeline migration.
BEGIN;

CREATE TABLE IF NOT EXISTS grants.grant_applications (
    id bigserial PRIMARY KEY,
    opportunity_id bigint NOT NULL REFERENCES grants.opportunities(opportunity_id) ON DELETE CASCADE,
    application_cycle smallint NOT NULL CHECK (application_cycle BETWEEN 2000 AND 2200),
    draft_status text NOT NULL DEFAULT 'not_started'
        CHECK (draft_status IN ('not_started', 'drafting', 'internal_review',
                                'ready_to_submit', 'submitted', 'blocked', 'withdrawn')),
    outcome text NOT NULL DEFAULT 'pending'
        CHECK (outcome IN ('pending', 'approved', 'denied', 'withdrawn')),
    requested_amount numeric(12,2) CHECK (requested_amount IS NULL OR requested_amount >= 0),
    awarded_amount numeric(12,2) CHECK (awarded_amount IS NULL OR awarded_amount >= 0),
    submitted_at date,
    decision_at date,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (opportunity_id, application_cycle),
    CHECK (draft_status <> 'submitted' OR submitted_at IS NOT NULL)
);

CREATE INDEX IF NOT EXISTS grant_applications_cycle_idx
    ON grants.grant_applications (application_cycle, outcome, draft_status);
CREATE INDEX IF NOT EXISTS grant_applications_opportunity_idx
    ON grants.grant_applications (opportunity_id, application_cycle DESC);

CREATE TABLE IF NOT EXISTS grants.application_status_events (
    id bigserial PRIMARY KEY,
    application_id bigint NOT NULL REFERENCES grants.grant_applications(id) ON DELETE CASCADE,
    actor_id uuid,
    actor_email text,
    field text NOT NULL CHECK (field IN ('draft_status', 'outcome')),
    from_value text,
    to_value text NOT NULL,
    at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS application_status_events_app_idx
    ON grants.application_status_events (application_id, id DESC);

CREATE TABLE IF NOT EXISTS grants.grant_receipts (
    id bigserial PRIMARY KEY,
    application_id bigint NOT NULL REFERENCES grants.grant_applications(id) ON DELETE CASCADE,
    amount numeric(12,2) NOT NULL CHECK (amount > 0),
    received_on date NOT NULL,
    note text,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS grant_receipts_app_idx
    ON grants.grant_receipts (application_id, received_on, id);

-- Preserve previously tracked submitted/awarded/denied pipeline records.
INSERT INTO grants.grant_applications
    (opportunity_id, application_cycle, draft_status, outcome, requested_amount,
     awarded_amount, submitted_at, decision_at, created_at, updated_at)
SELECT opportunity_id,
       CASE WHEN cycle ~ '^(20[0-9]{2}|21[0-9]{2}|2200)$'
            THEN cycle::smallint
            ELSE EXTRACT(YEAR FROM created_at)::smallint END,
       'submitted',
       CASE WHEN outcome = 'won' THEN 'approved'
            WHEN outcome = 'lost' THEN 'denied'
            ELSE 'pending' END,
       NULL,
       CASE WHEN outcome = 'won' THEN award_amount ELSE NULL END,
       CASE WHEN stage >= 3 OR outcome IN ('won', 'lost') THEN created_at::date ELSE NULL END,
       CASE WHEN outcome IN ('won', 'lost') THEN updated_at::date ELSE NULL END,
       created_at, updated_at
FROM grants.opportunities
WHERE stage >= 3 OR outcome IN ('won', 'lost')
ON CONFLICT (opportunity_id, application_cycle) DO NOTHING;

GRANT SELECT, INSERT, UPDATE, DELETE ON grants.grant_applications,
    grants.application_status_events, grants.grant_receipts TO grants_app;
GRANT SELECT ON grants.grant_applications, grants.application_status_events,
    grants.grant_receipts TO grants_api;
GRANT USAGE, SELECT, UPDATE ON SEQUENCE grants.grant_applications_id_seq,
    grants.application_status_events_id_seq, grants.grant_receipts_id_seq TO grants_app;

ALTER TABLE grants.grant_applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.application_status_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.grant_receipts ENABLE ROW LEVEL SECURITY;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['grant_applications', 'application_status_events', 'grant_receipts'] LOOP
    EXECUTE format('DROP POLICY IF EXISTS grants_app_backend_access ON grants.%I', t);
    EXECUTE format('CREATE POLICY grants_app_backend_access ON grants.%I FOR ALL TO grants_app USING (true) WITH CHECK (true)', t);
    EXECUTE format('DROP POLICY IF EXISTS grants_api_read_access ON grants.%I', t);
    EXECUTE format('CREATE POLICY grants_api_read_access ON grants.%I FOR SELECT TO grants_api USING (true)', t);
  END LOOP;
END
$$;

COMMIT;
