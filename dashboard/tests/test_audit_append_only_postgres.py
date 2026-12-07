"""PostgreSQL tests proving audit rows cannot be updated or deleted."""

import os
import unittest
import uuid

from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError


DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


@unittest.skipUnless(DATABASE_URL, "TEST_DATABASE_URL is not set")
class AuditAppendOnlyPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(DATABASE_URL)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()

    def test_database_trigger_rejects_update_and_delete(self):
        with self.engine.connect() as connection:
            transaction = connection.begin()
            event_id = connection.execute(
                text("""
                    INSERT INTO grants.audit_events
                        (entity_type, entity_id, action, actor_id, before_state, after_state)
                    VALUES ('application', :entity_id, 'update', :actor_id,
                            '{"requested_amount":"100.00"}'::jsonb,
                            '{"requested_amount":"125.00"}'::jsonb)
                    RETURNING id
                """),
                {"entity_id": f"audit-test-{uuid.uuid4()}",
                 "actor_id": str(uuid.uuid4())},
            ).scalar_one()

            for statement in (
                text("UPDATE grants.audit_events SET action = 'tampered' WHERE id = :id"),
                text("DELETE FROM grants.audit_events WHERE id = :id"),
            ):
                savepoint = connection.begin_nested()
                with self.assertRaises(DBAPIError):
                    connection.execute(statement, {"id": event_id})
                savepoint.rollback()

            transaction.rollback()


if __name__ == "__main__":
    unittest.main()
