-- ============================================================
-- Application role for the grant-capture service.
--
-- The password is intentionally not stored in this migration. Set it through
-- the deployment secret manager or with ALTER ROLE outside source control.
--
-- This role can use the grants schema and read/write table rows. It cannot
-- create databases, create roles, create objects, bypass row-level security,
-- or replicate. Sequence privileges are required by the identity columns when
-- inserting rows.
-- ============================================================

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_roles
        WHERE rolname = 'grants_app'
    ) THEN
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

-- Keep the role's access limited to this application schema.
REVOKE ALL ON SCHEMA grants FROM grants_app;
GRANT USAGE ON SCHEMA grants TO grants_app;

-- CRUD access to current tables. No TRUNCATE, REFERENCES, or TRIGGER access
-- is granted.
REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA grants FROM grants_app;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON ALL TABLES IN SCHEMA grants
    TO grants_app;

-- Identity-backed inserts need sequence access. These privileges do not grant
-- access to table definitions or permit creation of new sequences.
REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA grants FROM grants_app;
GRANT USAGE, SELECT, UPDATE
    ON ALL SEQUENCES IN SCHEMA grants
    TO grants_app;

-- Preserve the same policy for objects created by the migration owner later.
ALTER DEFAULT PRIVILEGES IN SCHEMA grants
    REVOKE ALL ON TABLES FROM grants_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA grants
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO grants_app;

ALTER DEFAULT PRIVILEGES IN SCHEMA grants
    REVOKE ALL ON SEQUENCES FROM grants_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA grants
    GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO grants_app;
