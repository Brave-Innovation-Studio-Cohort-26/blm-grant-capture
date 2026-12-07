"""Endpoint-level regressions: a signed-in Viewer cannot use write routes."""

import unittest
from contextlib import nullcontext
from datetime import date
from unittest.mock import Mock, patch

from fastapi import HTTPException

from app.api import applications, pipeline


USER = {"id": "11111111-1111-4111-8111-111111111111", "email": "viewer@example.org"}


class ViewerWriteEndpointTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.db.scalar.return_value = "viewer"

    def assert_forbidden(self, call):
        with self.assertRaises(HTTPException) as raised:
            call()
        self.assertEqual(raised.exception.status_code, 403)

    def test_viewer_cannot_create_or_delete_pipeline_tasks(self):
        with patch.object(pipeline, "_worker", return_value=nullcontext(self.db)):
            self.assert_forbidden(
                lambda: pipeline.create_task(
                    pipeline.TaskRequest(title="Restricted task", due=date(2026, 12, 1)),
                    USER,
                )
            )
            self.assert_forbidden(lambda: pipeline.delete_task(10, USER))
        self.db.get.assert_not_called()

    def test_viewer_cannot_create_or_update_grant_applications(self):
        with patch.object(applications, "_worker", return_value=nullcontext(self.db)):
            self.assert_forbidden(
                lambda: applications.create_application(
                    10, applications.ApplicationCreate(application_cycle=2027), USER
                )
            )
            self.assert_forbidden(
                lambda: applications.update_application(
                    10, applications.ApplicationUpdate(draft_status="drafting"), USER
                )
            )
        self.db.get.assert_not_called()

    def test_viewer_cannot_record_decisions_or_receipts(self):
        with patch.object(applications, "_worker", return_value=nullcontext(self.db)):
            self.assert_forbidden(
                lambda: applications.record_decision(
                    10, applications.DecisionUpdate(outcome="approved", awarded_amount=100), USER
                )
            )
            self.assert_forbidden(
                lambda: applications.record_receipt(
                    10, applications.ReceiptCreate(amount=10, received_on=date(2026, 11, 25)), USER
                )
            )
        self.db.get.assert_not_called()

    def test_viewer_cannot_edit_pipeline_details_or_manage_roles(self):
        with patch.object(pipeline, "_worker", return_value=nullcontext(self.db)):
            self.assert_forbidden(
                lambda: pipeline.edit_details(
                    10, pipeline.DetailsRequest(version=1, notes="unauthorized"), USER
                )
            )
            self.assert_forbidden(
                lambda: pipeline.set_role(
                    pipeline.RoleRequest(
                        user_id="22222222-2222-4222-8222-222222222222",
                        role="admin",
                    ),
                    USER,
                )
            )
        self.db.get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
