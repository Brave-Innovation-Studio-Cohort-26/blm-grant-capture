-- Unified material-change audit log. Apply once as the database owner.
BEGIN;

CREATE TABLE IF NOT EXISTS grants.audit_events (
    id bigserial PRIMARY KEY,
    entity_type text NOT NULL CHECK (entity_type IN ('opportunity', 'application', 'receipt')),
    entity_id text NOT NULL,
    action text NOT NULL CHECK (action IN ('create', 'update', 'decision', 'receipt_recorded')),
    actor_id uuid NOT NULL,
    actor_email text,
    before_state jsonb,
    after_state jsonb,
    at timestamptz NOT NULL DEFAULT now(),
    CHECK (before_state IS NOT NULL OR after_state IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS audit_events_entity_idx
    ON grants.audit_events (entity_type, entity_id, id DESC);
CREATE INDEX IF NOT EXISTS audit_events_actor_idx
    ON grants.audit_events (actor_id, id DESC);

ALTER TABLE grants.audit_events ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS grants_app_audit_insert ON grants.audit_events;
CREATE POLICY grants_app_audit_insert ON grants.audit_events
    FOR INSERT TO grants_app WITH CHECK (true);
DROP POLICY IF EXISTS grants_app_audit_read ON grants.audit_events;
CREATE POLICY grants_app_audit_read ON grants.audit_events
    FOR SELECT TO grants_app USING (true);
DROP POLICY IF EXISTS grants_api_audit_read ON grants.audit_events;
CREATE POLICY grants_api_audit_read ON grants.audit_events
    FOR SELECT TO grants_api USING (true);

REVOKE ALL PRIVILEGES ON grants.audit_events FROM PUBLIC, grants_app, grants_api;
GRANT SELECT, INSERT ON grants.audit_events TO grants_app;
GRANT SELECT ON grants.audit_events TO grants_api;
GRANT USAGE, SELECT ON SEQUENCE grants.audit_events_id_seq TO grants_app;

CREATE OR REPLACE FUNCTION grants.reject_audit_event_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit_events are append-only' USING ERRCODE = '55000';
END;
$$;
DROP TRIGGER IF EXISTS audit_events_no_update ON grants.audit_events;
CREATE TRIGGER audit_events_no_update
    BEFORE UPDATE OR DELETE ON grants.audit_events
    FOR EACH ROW EXECUTE FUNCTION grants.reject_audit_event_mutation();

COMMIT;
