"""Apply the supported SQL setup sequence and verify the retry upgrade path."""

from pathlib import Path
import os
import uuid

import psycopg


ROOT = Path(__file__).resolve().parents[1]
DATABASE_URL = os.environ["TEST_DATABASE_URL"]


def apply_sql(connection: psycopg.Connection, relative_path: str) -> None:
    sql = (ROOT / relative_path).read_text(encoding="utf-8")
    connection.execute(sql, prepare=False)


def main() -> None:
    legacy_message_id = f"migration-test-{uuid.uuid4()}"
    retry_message_id = f"migration-test-{uuid.uuid4()}"
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        apply_sql(connection, "supabase/schema.sql")
        apply_sql(connection, "supabase/migrations/20261110_pipeline.sql")
        apply_sql(connection, "supabase/migrations/20261111_grant_lifecycle_reporting.sql")
        connection.execute(
            """
            INSERT INTO grants.ingestion_runs
                (gmail_message_id, status, attempts)
            VALUES (%s, 'failed', 1), (%s, 'failed', 5)
            """,
            (legacy_message_id, retry_message_id),
        )
        apply_sql(connection, "supabase/migrations/20261113_ingestion_retry_policy.sql")
        apply_sql(connection, "supabase/migrations/20261117_audit_history.sql")
        apply_sql(connection, "supabase/migrations/20261118_application_integrity.sql")
        apply_sql(connection, "supabase/migrations/20261125_function_search_path.sql")
        apply_sql(connection, "supabase/migrations/20261125_grant_finder_imports.sql")
        apply_sql(connection, "supabase/migrations/20261130_auth_role_hardening.sql")
        apply_sql(connection, "supabase/migrations/20261210_grant_finder_agent_runs.sql")
        apply_sql(connection, "supabase/migrations/20261211_application_workspace.sql")
        apply_sql(connection, "supabase/migrations/20261215_workspace_audit_types.sql")
        apply_sql(connection, "supabase/migrations/20261216_application_links.sql")
        rows = connection.execute(
            """
            SELECT gmail_message_id, status, next_retry_at
            FROM grants.ingestion_runs
            WHERE gmail_message_id IN (%s, %s)
            """,
            (legacy_message_id, retry_message_id),
        ).fetchall()
        by_id = {row[0]: row for row in rows}

        if (
            legacy_message_id not in by_id
            or retry_message_id not in by_id
            or by_id[legacy_message_id][1] != "failed"
            or by_id[legacy_message_id][2] is None
            or by_id[retry_message_id][1] != "dead_letter"
            or by_id[retry_message_id][2] is not None
        ):
            raise RuntimeError("The retry migration did not upgrade legacy states correctly.")

        privileges = connection.execute(
            """
            SELECT
                has_table_privilege('grants_app', 'grants.user_roles', 'SELECT'),
                has_table_privilege('grants_app', 'grants.user_roles', 'INSERT'),
                has_table_privilege('grants_app', 'grants.user_roles', 'UPDATE'),
                has_table_privilege('grants_app', 'grants.user_roles', 'DELETE'),
                has_table_privilege('grants_api', 'grants.user_roles', 'SELECT'),
                has_table_privilege('grants_api', 'grants.user_roles', 'INSERT')
            """
        ).fetchone()
        if privileges != (True, True, True, True, True, False):
            raise RuntimeError(f"Unexpected user_roles database grants: {privileges!r}")
        policy_count = connection.execute(
            """
            SELECT count(*)
            FROM pg_policies
            WHERE schemaname = 'grants'
              AND tablename = 'user_roles'
              AND policyname = 'grants_app_backend_access'
              AND roles @> ARRAY['grants_app']::name[]
            """
        ).fetchone()[0]
        if policy_count != 1:
            raise RuntimeError("The grants_app RLS policy is missing from grants.user_roles.")
        rls_enabled = connection.execute(
            "SELECT relrowsecurity FROM pg_class WHERE oid = 'grants.user_roles'::regclass"
        ).fetchone()[0]
        role_policy_count = connection.execute(
            "SELECT count(*) FROM pg_policies "
            "WHERE schemaname = 'grants' AND tablename = 'user_roles'"
        ).fetchone()[0]
        if not rls_enabled or role_policy_count != 2:
            raise RuntimeError("The hardened grants.user_roles RLS policies are missing.")
        last_admin_trigger = connection.execute(
            "SELECT count(*) FROM pg_trigger "
            "WHERE tgrelid = 'grants.user_roles'::regclass "
            "AND tgname = 'user_roles_last_admin_guard' AND NOT tgisinternal"
        ).fetchone()[0]
        guard_definition = connection.execute(
            "SELECT pg_get_functiondef('grants.prevent_last_admin_removal()'::regprocedure)"
        ).fetchone()[0]
        if last_admin_trigger != 1 or "pg_advisory_xact_lock" not in guard_definition:
            raise RuntimeError("The serialized last-administrator guard is missing.")
        admin_count = connection.execute(
            "SELECT count(*) FROM grants.user_roles WHERE role = 'admin'"
        ).fetchone()[0]
        if admin_count == 0:
            class _RollbackRoleProbe(Exception):
                pass

            probe_id = uuid.uuid4()
            try:
                with connection.transaction():
                    connection.execute(
                        "INSERT INTO grants.user_roles (user_id, role) VALUES (%s, 'admin')",
                        (probe_id,),
                    )
                    for statement in (
                        "DELETE FROM grants.user_roles WHERE user_id = %s",
                        "UPDATE grants.user_roles SET role = 'viewer' WHERE user_id = %s",
                    ):
                        try:
                            with connection.transaction():
                                connection.execute(statement, (probe_id,))
                        except psycopg.errors.CheckViolation as error:
                            if error.diag.constraint_name != "user_roles_last_admin_guard":
                                raise
                        else:
                            raise RuntimeError("The database allowed removal of the final Admin.")
                    raise _RollbackRoleProbe
            except _RollbackRoleProbe:
                pass

        audit_privileges = connection.execute(
            "SELECT has_table_privilege('grants_app', 'grants.audit_events', 'SELECT'), "
            "has_table_privilege('grants_app', 'grants.audit_events', 'INSERT'), "
            "has_table_privilege('grants_app', 'grants.audit_events', 'UPDATE'), "
            "has_table_privilege('grants_app', 'grants.audit_events', 'DELETE'), "
            "has_table_privilege('grants_api', 'grants.audit_events', 'SELECT'), "
            "has_table_privilege('grants_api', 'grants.audit_events', 'INSERT')"
        ).fetchone()
        if audit_privileges != (True, True, False, False, True, False):
            raise RuntimeError(f"Unexpected audit_events database grants: {audit_privileges!r}")
        trigger_count = connection.execute(
            "SELECT count(*) FROM pg_trigger "
            "WHERE tgrelid = 'grants.audit_events'::regclass "
            "AND tgname = 'audit_events_no_update' AND NOT tgisinternal"
        ).fetchone()[0]
        if trigger_count != 1:
            raise RuntimeError("The append-only audit trigger is missing.")


        import_privileges = connection.execute(
            "SELECT has_table_privilege('grants_app', 'grants.grant_import_batches', 'SELECT'), "
            "has_table_privilege('grants_app', 'grants.grant_import_batches', 'INSERT'), "
            "has_table_privilege('grants_app', 'grants.grant_finder_records', 'UPDATE'), "
            "has_column_privilege('grants_api', 'grants.grant_import_batches', 'filename', 'SELECT'), "
            "has_column_privilege('grants_api', 'grants.grant_import_batches', 'source_file', 'SELECT'), "
            "has_table_privilege('grants_api', 'grants.grant_finder_records', 'SELECT')"
        ).fetchone()
        if import_privileges != (True, True, True, True, False, True):
            raise RuntimeError(f"Unexpected Grant Finder import table privileges: {import_privileges!r}")
        audit_import_checks = connection.execute(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid = 'grants.audit_events'::regclass "
            "AND conname IN ('audit_events_entity_type_check', 'audit_events_action_check')"
        ).fetchall()
        audit_definitions = " ".join(row[0] for row in audit_import_checks)
        if "grant_import_batch" not in audit_definitions or "bulk_import_commit" not in audit_definitions:
            raise RuntimeError("The audit schema does not permit Grant Finder import events.")

        support_type = connection.execute(
            "SELECT column_default FROM information_schema.columns "
            "WHERE table_schema = 'grants' AND table_name = 'opportunities' "
            "AND column_name = 'support_type'"
        ).fetchone()
        if support_type is None or "cash_grant" not in support_type[0]:
            raise RuntimeError("The opportunity support_type migration is missing or has no safe default.")

        trigger_names = connection.execute(
            "SELECT tgname FROM pg_trigger "
            "WHERE tgrelid IN ('grants.grant_applications'::regclass, 'grants.grant_receipts'::regclass) "
            "AND NOT tgisinternal"
        ).fetchall()
        if {row[0] for row in trigger_names} < {"grant_applications_integrity", "grant_receipts_integrity"}:
            raise RuntimeError("Application/receipt integrity triggers are missing.")

        opportunity_id = connection.execute(
            "INSERT INTO grants.opportunities (title, support_type) VALUES (%s, %s) RETURNING opportunity_id",
            (f"integrity-test-{uuid.uuid4()}", "in_kind_donation"),
        ).fetchone()[0]
        source_bytes = b"title,funder\\nCommunity Book Donation,Example Foundation\\n"
        import_hash = str(uuid.uuid4())
        batch_id = connection.execute(
            """
            INSERT INTO grants.grant_import_batches
                (filename, content_type, file_sha256, source_file, preview_records, warnings, created_by)
            VALUES (%s, %s, %s, %s, %s::jsonb, %s::jsonb, %s)
            RETURNING id
            """,
            (
                "test-grants.csv", "text/csv", import_hash, source_bytes,
                '[{"title":"Community Book Donation"}]', "[]", str(uuid.uuid4()),
            ),
        ).fetchone()[0]
        connection.execute(
            """
            INSERT INTO grants.grant_finder_records
                (import_batch_id, opportunity_id, identity_key, payload)
            VALUES (%s, %s, %s, %s::jsonb)
            """,
            (
                batch_id, opportunity_id, f"migration-test-{uuid.uuid4()}",
                '{"title":"Community Book Donation","support_type":"in_kind_donation"}',
            ),
        )
        persisted_import = connection.execute(
            """
            SELECT octet_length(batch.source_file), batch.preview_records -> 0 ->> 'title',
                   record.payload ->> 'support_type', opportunity.support_type
            FROM grants.grant_import_batches AS batch
            JOIN grants.grant_finder_records AS record ON record.import_batch_id = batch.id
            JOIN grants.opportunities AS opportunity ON opportunity.opportunity_id = record.opportunity_id
            WHERE batch.id = %s
            """,
            (batch_id,),
        ).fetchone()
        if persisted_import != (
            len(source_bytes), "Community Book Donation", "in_kind_donation", "in_kind_donation"
        ):
            raise RuntimeError(f"Grant Finder import did not persist correctly: {persisted_import!r}")

        def must_reject(statement: str, params: tuple, description: str) -> None:
            try:
                connection.execute(statement, params)
            except psycopg.Error:
                return
            raise RuntimeError(f"Database accepted invalid integrity case: {description}")

        must_reject(
            "INSERT INTO grants.grant_applications (opportunity_id, application_cycle, outcome, awarded_amount) VALUES (%s, 2026, 'approved', NULL)",
            (opportunity_id,), "approved application without award amount",
        )
        application_id = connection.execute(
            "INSERT INTO grants.grant_applications (opportunity_id, application_cycle, draft_status, outcome, awarded_amount, submitted_at) VALUES (%s, 2026, 'submitted', 'approved', 100.00, CURRENT_DATE) RETURNING id",
            (opportunity_id,),
        ).fetchone()[0]
        connection.execute(
            "INSERT INTO grants.grant_receipts (application_id, amount, received_on) VALUES (%s, 60.00, CURRENT_DATE)",
            (application_id,),
        )
        must_reject(
            "INSERT INTO grants.grant_receipts (application_id, amount, received_on) VALUES (%s, 50.00, CURRENT_DATE)",
            (application_id,), "receipts exceeding award total",
        )
        must_reject(
            "UPDATE grants.grant_applications SET awarded_amount = 50.00 WHERE id = %s",
            (application_id,), "award reduction below receipts already received",
        )
        must_reject(
            "UPDATE grants.grant_applications SET outcome = 'denied', awarded_amount = NULL WHERE id = %s",
            (application_id,), "denying an application with recorded receipts",
        )
        must_reject(
            "INSERT INTO grants.grant_receipts (application_id, amount, received_on) VALUES (%s, 1.00, CURRENT_DATE + 1)",
            (application_id,), "future-dated receipt",
        )
        connection.execute("DELETE FROM grants.grant_applications WHERE id = %s", (application_id,))
        connection.execute("DELETE FROM grants.grant_finder_records WHERE import_batch_id = %s", (batch_id,))
        connection.execute("DELETE FROM grants.grant_import_batches WHERE id = %s", (batch_id,))
        connection.execute("DELETE FROM grants.opportunities WHERE opportunity_id = %s", (opportunity_id,))

        connection.execute(
            "DELETE FROM grants.ingestion_runs WHERE gmail_message_id IN (%s, %s)",
            (legacy_message_id, retry_message_id),
        )

    print("PostgreSQL schema and migrations applied; legacy retry states upgraded correctly.")


if __name__ == "__main__":
    main()
