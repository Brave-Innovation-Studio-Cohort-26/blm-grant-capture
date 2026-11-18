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

        connection.execute(
            "DELETE FROM grants.ingestion_runs WHERE gmail_message_id IN (%s, %s)",
            (legacy_message_id, retry_message_id),
        )

    print("PostgreSQL schema and migrations applied; legacy retry states upgraded correctly.")


if __name__ == "__main__":
    main()
