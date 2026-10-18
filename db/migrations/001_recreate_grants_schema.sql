-- ============================================================
-- Rebuild an empty grants schema after 001_grants_capture.sql.
--
-- This is intentionally destructive. It clears all data and objects in the
-- grants schema, then creates an empty schema before 002_application_user.sql
-- and 003_requirements_documents_source_emails.sql are applied. None of the
-- tables from 001_grants_capture.sql are recreated.
--
-- ============================================================

DROP SCHEMA IF EXISTS grants CASCADE;
CREATE SCHEMA grants;

