-- Harden backend-only role management and preserve at least one administrator.
BEGIN;

ALTER TABLE grants.user_roles
    ALTER COLUMN role SET NOT NULL,
    DROP CONSTRAINT IF EXISTS user_roles_role_check;
ALTER TABLE grants.user_roles
    ADD CONSTRAINT user_roles_role_check
        CHECK (role IN ('viewer', 'contributor', 'grant_writer', 'admin'));

REVOKE ALL PRIVILEGES ON grants.user_roles FROM PUBLIC, grants_app, grants_api;
GRANT SELECT, INSERT, UPDATE, DELETE ON grants.user_roles TO grants_app;
GRANT SELECT ON grants.user_roles TO grants_api;

ALTER TABLE grants.user_roles ENABLE ROW LEVEL SECURITY;
DO $policies$
DECLARE
    existing_policy record;
BEGIN
    FOR existing_policy IN
        SELECT policyname
        FROM pg_policies
        WHERE schemaname = 'grants' AND tablename = 'user_roles'
    LOOP
        EXECUTE format('DROP POLICY %I ON grants.user_roles', existing_policy.policyname);
    END LOOP;

    CREATE POLICY grants_app_backend_access ON grants.user_roles
        FOR ALL TO grants_app USING (true) WITH CHECK (true);
    CREATE POLICY grants_api_read_access ON grants.user_roles
        FOR SELECT TO grants_api USING (true);
END
$policies$;

CREATE OR REPLACE FUNCTION grants.prevent_last_admin_removal()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, grants
AS $function$
DECLARE
    remaining_admins bigint;
BEGIN
    IF OLD.role = 'admin'
       AND (TG_OP = 'DELETE' OR NEW.role <> 'admin') THEN
        PERFORM pg_advisory_xact_lock(68219371, 1);
        SELECT count(*) INTO remaining_admins
        FROM grants.user_roles
        WHERE role = 'admin' AND user_id <> OLD.user_id;
        IF remaining_admins = 0 THEN
            RAISE EXCEPTION 'cannot remove or demote the last administrator'
                USING ERRCODE = '23514',
                      CONSTRAINT = 'user_roles_last_admin_guard';
        END IF;
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END
$function$;
REVOKE ALL ON FUNCTION grants.prevent_last_admin_removal() FROM PUBLIC;
DROP TRIGGER IF EXISTS user_roles_last_admin_guard ON grants.user_roles;
CREATE TRIGGER user_roles_last_admin_guard
    BEFORE UPDATE OR DELETE ON grants.user_roles
    FOR EACH ROW EXECUTE FUNCTION grants.prevent_last_admin_removal();

ALTER TABLE grants.audit_events
    DROP CONSTRAINT IF EXISTS audit_events_entity_type_check,
    DROP CONSTRAINT IF EXISTS audit_events_action_check;
ALTER TABLE grants.audit_events
    ADD CONSTRAINT audit_events_entity_type_check
        CHECK (entity_type IN (
            'opportunity', 'application', 'receipt', 'grant_import_batch', 'user_role'
        )),
    ADD CONSTRAINT audit_events_action_check
        CHECK (action IN (
            'create', 'update', 'decision', 'receipt_recorded',
            'bulk_import_create', 'bulk_import_commit',
            'role_created', 'role_updated', 'role_removed'
        ));

COMMIT;
