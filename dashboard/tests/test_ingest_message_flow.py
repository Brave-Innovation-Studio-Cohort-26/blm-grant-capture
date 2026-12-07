"""Deterministic Gmail message-to-storage-and-parser integration coverage."""

from email.message import EmailMessage
from unittest import TestCase
from unittest.mock import Mock

from app.ingestion.gmail_client import GmailMessage
from app.orchestration.ingest_message import ingest_message


class IngestMessageFlowTests(TestCase):
    def test_raw_email_attachment_and_parsed_content_flow_together(self):
        message = EmailMessage()
        message["From"] = "grants@example.org"
        message["To"] = "intake@example.org"
        message["Subject"] = "Pediatric family support grant"
        message.set_content("Applications are due December 15, 2027.")
        message.add_attachment(
            b"Official grant terms",
            maintype="application",
            subtype="pdf",
            filename="../../eligibility.pdf",
        )
        raw = message.as_bytes()
        payload = {
            "headers": [
                {"name": "From", "value": "grants@example.org"},
                {"name": "Subject", "value": "Pediatric family support grant"},
            ],
            "mimeType": "text/plain",
            "body": {"data": "QXBwbGljYXRpb25zIGFyZSBkdWUgRGVjZW1iZXIgMTUsIDIwMjcu"},
        }
        gmail_message = GmailMessage(
            id="fixture-message-1",
            thread_id="fixture-thread-1",
            raw=raw,
            payload=payload,
        )
        storage = Mock()

        result = ingest_message(gmail_message, storage)

        self.assertEqual(result.message_id, "fixture-message-1")
        self.assertEqual(result.eml_key, "emails/fixture-message-1/message.eml")
        self.assertEqual(result.email["subject"], "Pediatric family support grant")
        self.assertEqual(len(result.attachments), 1)
        attachment = result.attachments[0]
        self.assertEqual(attachment.filename, "eligibility.pdf")
        self.assertEqual(
            attachment.storage_key,
            "emails/fixture-message-1/attachments/eligibility.pdf",
        )
        storage.put.assert_any_call(result.eml_key, raw, "message/rfc822")
        storage.put.assert_any_call(
            attachment.storage_key, b"Official grant terms", "application/pdf"
        )

    def test_message_without_attachments_still_stores_original_and_parses(self):
        message = EmailMessage()
        message["From"] = "alerts@example.org"
        message["Subject"] = "New funding opportunity"
        message.set_content("A new grant is available.")
        raw = message.as_bytes()
        payload = {
            "headers": [
                {"name": "From", "value": "alerts@example.org"},
                {"name": "Subject", "value": "New funding opportunity"},
            ],
            "mimeType": "text/plain",
            "body": {"data": "QSBuZXcgZ3JhbnQgaXMgYXZhaWxhYmxlLg=="},
        }
        storage = Mock()

        result = ingest_message(
            GmailMessage("fixture-message-2", "fixture-thread-2", raw, payload),
            storage,
        )

        self.assertEqual(result.attachments, [])
        self.assertEqual(result.email["subject"], "New funding opportunity")
        storage.put.assert_called_once_with(
            "emails/fixture-message-2/message.eml", raw, "message/rfc822"
        )
