"""Gets one email into the system.

Flow: store the .eml unchanged -> store attachments -> parse the email.
The "already processed" marker is written later by run_pipeline, only after
the extracted opportunities are committed to the database.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.ingestion.attachment_handler import Attachment, extract_attachments
from app.ingestion.email_parser import process_email
from app.ingestion.gmail_client import GmailMessage
from app.ingestion.storage import Storage, attachment_key, eml_key

log = logging.getLogger(__name__)


@dataclass
class IngestedMessage:
    message_id: str
    eml_key: str
    email: dict   # output of email_parser.process_email
    attachments: list[Attachment]


def ingest_message(message: GmailMessage, storage: Storage) -> IngestedMessage:
    key = eml_key(message.id)
    storage.put(key, message.raw, "message/rfc822")

    attachments = extract_attachments(message.raw)
    for attachment in attachments:
        attachment.storage_key = attachment_key(message.id, attachment.filename)
        storage.put(attachment.storage_key, attachment.data, attachment.content_type)

    parsed = process_email({"payload": message.payload})
    log.info(
        "ingested %s %r: parser=%s, %d attachments",
        message.id,
        parsed["subject"],
        parsed["parser_used"],
        len(attachments),
    )
    return IngestedMessage(message.id, key, parsed, attachments)
