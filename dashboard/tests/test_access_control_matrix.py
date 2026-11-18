"""Regression tests for API role boundaries across write surfaces."""

import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException

from app.api import applications, pipeline


class ApplicationRoleMatrixTests(unittest.TestCase):
    def test_application_write_requires_contributor(self):
        for role, allowed in (("viewer", False), ("contributor", True),
                              ("grant_writer", True), ("admin", True),
                              (None, False), ("unknown", False)):
            with self.subTest(role=role):
                db = Mock()
                db.scalar.return_value = role
                if allowed:
                    applications._need(db, {"id": "11111111-1111-4111-8111-111111111111"},
                                       "contributor", "update application")
                else:
                    with self.assertRaises(HTTPException) as raised:
                        applications._need(db, {"id": "11111111-1111-4111-8111-111111111111"},
                                           "contributor", "update application")
                    self.assertEqual(raised.exception.status_code, 403)

    def test_decision_and_receipt_require_grant_writer(self):
        for role, allowed in (("viewer", False), ("contributor", False),
                              ("grant_writer", True), ("admin", True),
                              (None, False), ("unknown", False)):
            with self.subTest(role=role):
                db = Mock()
                db.scalar.return_value = role
                if allowed:
                    applications._need(db, {"id": "11111111-1111-4111-8111-111111111111"},
                                       "grant_writer", "record an award decision")
                else:
                    with self.assertRaises(HTTPException) as raised:
                        applications._need(db, {"id": "11111111-1111-4111-8111-111111111111"},
                                           "grant_writer", "record an award decision")
                    self.assertEqual(raised.exception.status_code, 403)


class PipelineRoleMatrixTests(unittest.TestCase):
    def test_pipeline_minimum_roles_are_enforced(self):
        cases = (
            ("contributor", {"contributor", "grant_writer", "admin"}),
            ("grant_writer", {"grant_writer", "admin"}),
            ("admin", {"admin"}),
        )
        for minimum, allowed_roles in cases:
            for role in ("viewer", "contributor", "grant_writer", "admin", None, "unknown"):
                with self.subTest(minimum=minimum, role=role):
                    with patch.object(pipeline, "_role", return_value=role):
                        if role in allowed_roles:
                            self.assertEqual(
                                pipeline._need(Mock(), {"id": "11111111-1111-4111-8111-111111111111"},
                                               minimum, "protected operation"),
                                role,
                            )
                        else:
                            with self.assertRaises(HTTPException) as raised:
                                pipeline._need(Mock(), {"id": "11111111-1111-4111-8111-111111111111"},
                                               minimum, "protected operation")
                            self.assertEqual(raised.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
