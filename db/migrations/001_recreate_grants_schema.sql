-- ============================================================
-- Rebuild an empty grants schema after 001_grants_capture.sql.
--
-- This is intentionally destructive and only for initializing a disposable
-- local database. NEVER run this file against Railway, Supabase, staging, or
-- production: it clears all data and objects in the grants schema. For a new
-- Supabase MVP project use db/supabase_mvp_bootstrap.sql instead.
--
-- ============================================================

DROP SCHEMA IF EXISTS grants CASCADE;
CREATE SCHEMA grants;
