"""Regression tests for the application workspace and truthful submission status."""
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from fastapi import HTTPException
from pydantic import ValidationError
from app.api import applications, application_workspace

USER={"id":"11111111-1111-4111-8111-111111111111","email":"writer@example.org"}

class WorkspaceContractTests(unittest.TestCase):
 def test_submission_requires_explicit_attestation(self):
  with self.assertRaises(ValidationError):
   application_workspace.SubmissionBody(channel="portal",destination="https://funder.example/apply",submitted_at="2026-12-11T10:00:00Z",confirmation_reference="ABC-123")
  body=application_workspace.SubmissionBody(channel="portal",destination="https://funder.example/apply",submitted_at="2026-12-11T10:00:00Z",confirmation_reference="ABC-123",attests_submitted=True)
  self.assertTrue(body.attests_submitted)
 def test_status_patch_cannot_mark_application_submitted(self):
  app=SimpleNamespace(id=5,outcome="pending",draft_status="ready_to_submit",requested_amount=Decimal("100"),submitted_at=None,updated_at=None)
  db=Mock();db.scalar.return_value="grant_writer";db.get.return_value=app
  @contextmanager
  def worker(): yield db
  with patch.object(applications,"_worker",worker):
   with self.assertRaises(HTTPException) as raised:
    applications.update_application(5,applications.ApplicationUpdate(draft_status="submitted"),USER)
  self.assertEqual(raised.exception.status_code,409)
  self.assertIsNone(app.submitted_at)
  db.commit.assert_not_called()
 def test_portal_url_rejects_non_https(self):
  with self.assertRaises(ValidationError):
   application_workspace.PortalBody(portal_url="javascript:alert(1)")
 def test_budget_body_rejects_extra_fields(self):
  with self.assertRaises(ValidationError):
   application_workspace.BudgetBody(line_items=[], currency="USD")
 def test_workspace_document_type_allowlist_is_bounded(self):
  self.assertIn(".pdf",application_workspace.ALLOWED)
  self.assertNotIn(".exe",application_workspace.ALLOWED)
  self.assertEqual(application_workspace.MAX_FILE,15*1024*1024)

if __name__=="__main__":unittest.main()
