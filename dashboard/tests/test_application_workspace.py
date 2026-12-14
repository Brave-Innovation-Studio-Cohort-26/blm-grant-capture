"""Regression tests for the application workspace and truthful submission status."""
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from fastapi import HTTPException
from pydantic import ValidationError
from app.api import applications, application_workspace, application_content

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


 def test_review_decision_is_limited_to_supported_values(self):
  body=application_content.ReviewBody(decision="approved",comments="Reviewed.")
  self.assertEqual(body.decision,"approved")
  with self.assertRaises(ValidationError):
   application_content.ReviewBody(decision="submitted")
 def test_organization_profile_requires_legal_name(self):
  with self.assertRaises(ValidationError):
   application_content.ProfileBody(legal_name="")
  body=application_content.ProfileBody(legal_name="Brave Like Me Foundation",mission="Joy for children.")
  self.assertEqual(body.programs,[])
 def test_narrative_requires_at_least_one_section(self):
  with self.assertRaises(ValidationError):
   application_content.NarrativeBody(sections={})
  body=application_content.NarrativeBody(sections={"need":"Test narrative"})
  self.assertIn("need",body.sections)



class ApplicationReadinessTests(unittest.TestCase):
 def test_readiness_lists_missing_sections_and_profile(self):
  app=SimpleNamespace(id=7,portal_url=None)
  result=application_content.evaluate_application_readiness(app,None,None,None,[],None)
  self.assertFalse(result["ready"])
  self.assertIn("organization_legal_name",{x["key"] for x in result["blockers"]})
  self.assertIn("narrative_statement_of_need",{x["key"] for x in result["blockers"]})
 def test_readiness_passes_when_all_requirements_are_present(self):
  app=SimpleNamespace(id=8,portal_url="https://funder.example/apply")
  profile=SimpleNamespace(legal_name="Brave Like Me",mission="Create joy")
  narrative=SimpleNamespace(version=2,sections={k:"Completed" for k in application_content.REQUIRED_NARRATIVE_SECTIONS})
  budget=SimpleNamespace(version=1,line_items=[{"amount":"100"}],requested_total=Decimal("100"))
  documents=[SimpleNamespace(category="supporting")]
  review=SimpleNamespace(decision="approved")
  result=application_content.evaluate_application_readiness(app,profile,narrative,budget,documents,review)
  self.assertTrue(result["ready"])
  self.assertEqual(result["blockers"],[])



class UploadContentValidationTests(unittest.TestCase):
 def test_pdf_requires_pdf_signature(self):
  with self.assertRaises(HTTPException) as raised:
   application_workspace.validate_upload("application.pdf",b"MZ fake executable")
  self.assertEqual(raised.exception.status_code,415)
 def test_pdf_returns_server_determined_content_type(self):
  self.assertEqual(application_workspace.validate_upload("application.pdf",b"%PDF-1.7\\n"),"application/pdf")
 def test_text_file_rejects_binary_payload(self):
  with self.assertRaises(HTTPException):
   application_workspace.validate_upload("notes.txt",b"hello\\x00world")
 def test_text_file_accepts_utf8(self):
  self.assertEqual(application_workspace.validate_upload("notes.txt","Grant narrative".encode()),"text/plain")
 def test_docx_requires_valid_office_archive(self):
  with self.assertRaises(HTTPException):
   application_workspace.validate_upload("fake.docx",b"PK\\x03\\x04not a real office file")

if __name__=="__main__":unittest.main()
