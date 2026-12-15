-- Let the append-only audit log accept the application workspace's record types.
-- 20261211_application_workspace.sql added the features but not these values, so
-- every workspace save was rejected. Additive: no existing rows change.
BEGIN;

ALTER TABLE grants.audit_events
    DROP CONSTRAINT IF EXISTS audit_events_entity_type_check,
    DROP CONSTRAINT IF EXISTS audit_events_action_check;
ALTER TABLE grants.audit_events
    ADD CONSTRAINT audit_events_entity_type_check
        CHECK (entity_type IN (
            'opportunity', 'application', 'receipt', 'grant_import_batch', 'user_role',
            'application_document', 'application_budget', 'application_package',
            'application_submission', 'application_correspondence', 'grant_obligation',
            'organization_profile', 'application_narrative', 'application_review'
        )),
    ADD CONSTRAINT audit_events_action_check
        CHECK (action IN (
            'create', 'update', 'decision', 'receipt_recorded',
            'bulk_import_create', 'bulk_import_commit',
            'role_created', 'role_updated', 'role_removed',
            'created', 'updated', 'upload', 'delete', 'version_created', 'generated',
            'submission_recorded', 'submitted', 'portal_url_updated',
            'changes_requested', 'approved'
        ));

COMMIT;
