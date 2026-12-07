-- Nine-stage grant pipeline and roles. Run once in the Supabase SQL Editor as the
-- database owner, AFTER supabase/schema.sql. Idempotent; never drops data.
-- Mapping: existing rows start at stage 0 (New Suspects); status "needs_review"
-- is the same human-review checkpoint.
BEGIN;

ALTER TABLE grants.opportunities
    ADD COLUMN IF NOT EXISTS stage smallint NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS outcome text NOT NULL DEFAULT 'pending',
    ADD COLUMN IF NOT EXISTS reviewed boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS qualified boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS program text NOT NULL DEFAULT 'General/Other',
    ADD COLUMN IF NOT EXISTS cycle text,
    ADD COLUMN IF NOT EXISTS timeline text,
    ADD COLUMN IF NOT EXISTS decision_process text,
    ADD COLUMN IF NOT EXISTS notes text,
    ADD COLUMN IF NOT EXISTS source text NOT NULL DEFAULT 'Email ingestion',
    ADD COLUMN IF NOT EXISTS version integer NOT NULL DEFAULT 1,
    ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();

-- Stage rules enforced by the database as a last line of defense.
ALTER TABLE grants.opportunities
    DROP CONSTRAINT IF EXISTS opportunities_stage_check,
    DROP CONSTRAINT IF EXISTS opportunities_outcome_check,
    DROP CONSTRAINT IF EXISTS opportunities_program_check,
    DROP CONSTRAINT IF EXISTS opportunities_cycle_check,
    DROP CONSTRAINT IF EXISTS opportunities_gate_review_check,
    DROP CONSTRAINT IF EXISTS opportunities_gate_qualify_check,
    DROP CONSTRAINT IF EXISTS opportunities_gate_award_check;
ALTER TABLE grants.opportunities
    ADD CONSTRAINT opportunities_stage_check CHECK (stage BETWEEN 0 AND 8),
    ADD CONSTRAINT opportunities_outcome_check CHECK (outcome IN ('pending', 'won', 'lost')),
    ADD CONSTRAINT opportunities_program_check CHECK (
        program IN ('Brave Friends', 'Brave Pets', 'Brayden’s Books', 'General/Other')),
    ADD CONSTRAINT opportunities_cycle_check CHECK (cycle IS NULL OR cycle ~ '^[0-9]{4}$'),
    ADD CONSTRAINT opportunities_gate_review_check CHECK (stage < 1 OR reviewed),
    ADD CONSTRAINT opportunities_gate_qualify_check CHECK (
        stage < 2 OR (qualified AND deadline IS NOT NULL AND award_amount IS NOT NULL
                      AND timeline IS NOT NULL AND decision_process IS NOT NULL)),
    ADD CONSTRAINT opportunities_gate_award_check CHECK (stage < 6 OR outcome = 'won');

CREATE INDEX IF NOT EXISTS opportunities_stage_idx ON grants.opportunities (stage);

CREATE TABLE IF NOT EXISTS grants.pipeline_tasks (
    id bigserial PRIMARY KEY,
    opportunity_id bigint REFERENCES grants.opportunities(opportunity_id) ON DELETE CASCADE,
    title text NOT NULL CHECK (length(trim(title)) > 0),
    due date NOT NULL,
    done boolean NOT NULL DEFAULT false,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS pipeline_tasks_due_idx ON grants.pipeline_tasks (done, due);

CREATE TABLE IF NOT EXISTS grants.stage_events (
    id bigserial PRIMARY KEY,
    opportunity_id bigint NOT NULL REFERENCES grants.opportunities(opportunity_id) ON DELETE CASCADE,
    actor_id uuid,
    actor_email text,
    from_stage smallint,
    to_stage smallint,
    outcome text,
    at timestamptz NOT NULL DEFAULT now()
);

-- Roles: viewer (read only; also the default for anyone without a row), contributor (add and
-- edit opportunities and tasks, routine stage moves), grant_writer (also confirm fit, qualify,
-- record award decisions), admin (also manage roles and import a backup).
-- Add people after they exist in Supabase Auth; create the first admin here, e.g.:
--   INSERT INTO grants.user_roles (user_id, role) VALUES ('<auth user uuid>', 'admin');
CREATE TABLE IF NOT EXISTS grants.user_roles (
    user_id uuid PRIMARY KEY,
    role text NOT NULL
);
ALTER TABLE grants.user_roles DROP CONSTRAINT IF EXISTS user_roles_role_check;
ALTER TABLE grants.user_roles ADD CONSTRAINT user_roles_role_check
    CHECK (role IN ('viewer', 'contributor', 'grant_writer', 'admin'));

GRANT SELECT, INSERT, UPDATE, DELETE ON grants.pipeline_tasks TO grants_app;
GRANT SELECT, INSERT ON grants.stage_events TO grants_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON grants.user_roles TO grants_app;
GRANT SELECT ON grants.user_roles TO grants_api;
GRANT SELECT ON grants.pipeline_tasks, grants.stage_events TO grants_api;
GRANT USAGE, SELECT, UPDATE ON SEQUENCE grants.pipeline_tasks_id_seq,
    grants.stage_events_id_seq TO grants_app;

ALTER TABLE grants.pipeline_tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.stage_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE grants.user_roles ENABLE ROW LEVEL SECURITY;
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['pipeline_tasks', 'stage_events', 'user_roles'] LOOP
    EXECUTE format('DROP POLICY IF EXISTS grants_app_backend_access ON grants.%I', t);
    EXECUTE format('CREATE POLICY grants_app_backend_access ON grants.%I FOR ALL TO grants_app USING (true) WITH CHECK (true)', t);
    EXECUTE format('DROP POLICY IF EXISTS grants_api_read_access ON grants.%I', t);
    EXECUTE format('CREATE POLICY grants_api_read_access ON grants.%I FOR SELECT TO grants_api USING (true)', t);
  END LOOP;
END
$$;

COMMIT;
