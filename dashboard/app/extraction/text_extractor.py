"""Builds the text the LLM reads from an ingested email and its attachments."""

from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass, field

from app.extraction.pdf_extractor import extract_pdf_text
from app.ingestion.attachment_handler import is_pdf
from app.orchestration.ingest_message import IngestedMessage

log = logging.getLogger(__name__)

# Generous for one alert email; keeps a runaway attachment from blowing the budget.
MAX_SOURCE_CHARS = 150_000


@dataclass
class SourceText:
    combined: str                 # everything, sent to the LLM
    email_text: str               # headers + body, stored on the email's document row
    attachment_texts: dict[str, str] = field(default_factory=dict)


def html_to_text(markup: str) -> str:
    markup = re.sub(r"(?is)<(script|style).*?</\1>", "", markup)
    markup = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</tr>", "\n", markup)
    text = html.unescape(re.sub(r"<[^>]+>", " ", markup))
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def extract_source_text(ingested: IngestedMessage) -> SourceText:
    email = ingested.email
    body = email["text_body"].strip() or html_to_text(email["html_body"])
    email_text = f"Subject: {email['subject']}\nFrom: {email['sender']}\nDate: {email['date']}\n\n{body}"

    attachment_texts: dict[str, str] = {}
    for attachment in ingested.attachments:
        if not is_pdf(attachment):
            continue
        try:
            text = extract_pdf_text(attachment.data)
        except Exception:
            log.exception("could not read PDF %s", attachment.filename)
            text = ""
        if not text:
            log.warning("no selectable text in %s (scanned PDF?)", attachment.filename)
        attachment_texts[attachment.filename] = text

    combined = email_text + "".join(
        f"\n\n=== Attachment: {name} ===\n{text}" for name, text in attachment_texts.items() if text
    )
    if len(combined) > MAX_SOURCE_CHARS:
        log.warning("source for %s truncated from %d chars", ingested.message_id, len(combined))
        combined = combined[:MAX_SOURCE_CHARS]
    return SourceText(combined, email_text, attachment_texts)
