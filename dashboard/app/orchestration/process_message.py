"""Turns an ingested email into stored opportunities.

Flow: email + PDF text -> the LLM -> Pydantic + code checks -> save in one
transaction. The LLM call happens before the transaction opens so no database
connection is held while waiting on the LLM.
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session, sessionmaker

from app.extraction.llm_extractor import extract_opportunities
from app.extraction.text_extractor import extract_source_text
from app.extraction.validation import validate
from app.ingestion.attachment_handler import safe_filename
from app.opportunities.service import DocumentInput, save_opportunity
from app.orchestration.ingest_message import IngestedMessage

log = logging.getLogger(__name__)


def process_message(
    ingested: IngestedMessage,
    session_factory: sessionmaker[Session],
) -> int:
    """Returns the number of opportunities saved (created or merged)."""

    source = extract_source_text(ingested)
    result = extract_opportunities(source.combined, ingested.email["parsed_data"])
    opportunities = validate(result, source.combined)

    subject = ingested.email["subject"] or ingested.message_id
    documents = [DocumentInput(f"{safe_filename(subject)}.eml", ingested.eml_key, source.email_text)]
    documents += [
        DocumentInput(a.filename, a.storage_key, source.attachment_texts.get(a.filename))
        for a in ingested.attachments
    ]

    created = 0
    with session_factory.begin() as db:
        for opp in opportunities:
            _, is_new = save_opportunity(db, opp, documents)
            created += is_new

    log.info(
        "%s: %d opportunities (%d new, %d merged)",
        ingested.message_id,
        len(opportunities),
        created,
        len(opportunities) - created,
    )
    return len(opportunities)
