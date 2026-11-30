-- Pin search_path on grants trigger functions (Supabase linter 0011,
-- function_search_path_mutable). The functions already schema-qualify every
-- table, so an empty search_path changes nothing except closing the hole.
-- Apply once as the database owner after 20261118_application_integrity.sql.
BEGIN;

ALTER FUNCTION grants.reject_audit_event_mutation() SET search_path = '';
ALTER FUNCTION grants.enforce_application_award_integrity() SET search_path = '';
ALTER FUNCTION grants.enforce_receipt_integrity() SET search_path = '';

COMMIT;
