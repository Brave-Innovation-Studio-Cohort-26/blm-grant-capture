"""Regression tests for S1-T6 role administration safeguards."""

import unittest
from contextlib import nullcontext
from unittest.mock import Mock, patch
from uuid import UUID

from fastapi import HTTPException

from app.api import pipeline


ADMIN = {"id": "11111111-1111-4111-8111-111111111111", "email": "admin@example.org", "aal": "aal2"}
TARGET = UUID("22222222-2222-4222-8222-222222222222")


class RoleAdministrationHardeningTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.db.scalar.return_value = 1
        self.db.get.return_value = Mock(user_id=TARGET, role="admin")
        self.db.scalars.return_value.all.return_value = [Mock(user_id=TARGET, role="admin")]

    def call(self, role):
        with (
            patch.object(pipeline, "_worker", return_value=nullcontext(self.db)),
            patch.object(pipeline, "_role", return_value="admin"),
        ):
            return pipeline.set_role(pipeline.RoleRequest(user_id=TARGET, role=role), ADMIN)

    def test_cannot_remove_or_demote_last_admin(self):
        for role in ("viewer", None):
            with self.subTest(role=role), self.assertRaises(HTTPException) as raised:
                self.call(role)
            self.assertEqual(raised.exception.status_code, 409)
            self.assertEqual(raised.exception.detail["code"], "last_admin")
        self.db.commit.assert_not_called()

    def test_role_change_is_audited_and_committed(self):
        self.db.scalars.return_value.all.return_value = [
            Mock(user_id=TARGET, role="admin"),
            Mock(user_id=UUID("33333333-3333-4333-8333-333333333333"), role="admin"),
        ]
        self.db.scalar.return_value = 2
        with patch.object(pipeline, "record_audit") as audit:
            result = self.call("grant_writer")
        self.assertEqual(result, {"user_id": str(TARGET), "role": "grant_writer", "changed": True})
        audit.assert_called_once()
        self.assertEqual(audit.call_args.kwargs["entity_type"], "user_role")
        self.assertEqual(audit.call_args.kwargs["before"]["role"], "admin")
        self.assertEqual(audit.call_args.kwargs["after"]["role"], "grant_writer")
        self.db.commit.assert_called_once()

    def test_noop_role_assignment_does_not_create_audit_event(self):
        self.db.get.return_value.role = "admin"
        with patch.object(pipeline, "record_audit") as audit:
            result = self.call("admin")
        self.assertFalse(result["changed"])
        audit.assert_not_called()
        self.db.commit.assert_not_called()

    def test_admin_cannot_demote_self(self):
        body = pipeline.RoleRequest(user_id=UUID(ADMIN["id"]), role="viewer")
        with (
            patch.object(pipeline, "_worker", return_value=nullcontext(self.db)),
            patch.object(pipeline, "_role", return_value="admin"),
        ):
            with self.assertRaises(HTTPException) as raised:
                pipeline.set_role(body, ADMIN)
        self.assertEqual(raised.exception.status_code, 422)
        self.db.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
