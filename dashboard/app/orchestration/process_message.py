"""Turns an ingested email into stored opportunities with auditable LLM input."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.models import ExtractionRun
from app.extraction.llm_extractor import extract_opportunities
from app.extraction.run_audit import PROMPT_VERSION, build_extraction_snapshot
from app.extraction.text_extractor import extract_source_text
from app.extraction.validation import validate
from app.ingestion.attachment_handler import safe_filename
from app.ingestion.storage import get_storage
from app.opportunities.service import DocumentInput, save_opportunity
from app.orchestration.ingest_message import IngestedMessage

log = logging.getLogger(__name__)


def _provider_model() -> tuple[str, str]:
    settings = get_settings()
    provider = settings.llm_provider
    model = {
        "claude": settings.anthropic_model,
        "gemini": settings.gemini_model,
        "ollama": settings.ollama_model,
    }[provider]
    return provider, model


def _finish_run(
    session_factory: sessionmaker[Session],
    run_id: uuid.UUID,
    *,
    status: str,
    opportunity_count: int | None = None,
    error_type: str | None = None,
) -> None:
    with session_factory.begin() as db:
        db.execute(
            update(ExtractionRun)
            .where(ExtractionRun.id == run_id)
            .values(
                status=status,
                finished_at=datetime.now(timezone.utc),
                opportunity_count=opportunity_count,
                error_type=error_type,
            )
        )


def process_message(
    ingested: IngestedMessage,
    session_factory: sessionmaker[Session],
) -> int:
    """Returns the number of opportunities saved (created or merged).

    Full request snapshots contain source email/attachment text. They are stored
    only in the configured private Supabase Storage bucket; Postgres and logs
    contain hashes, metadata, and exception class names, never source content.
    """
    source = extract_source_text(ingested)
    parser_hints = ingested.email["parsed_data"]
    snapshot = build_extraction_snapshot(source.combined, parser_hints)
    run_id = uuid.uuid4()
    storage_key = f"extraction-runs/{ingested.message_id}/{run_id}.json"
    provider, model = _provider_model()
    storage = get_storage()

    # Persist metadata first so failed object uploads/model calls remain visible.
    with session_factory.begin() as db:
        db.add(
            ExtractionRun(
                id=run_id,
                gmail_message_id=ingested.message_id,
                status="started",
                input_sha256=snapshot.input_sha256,
                input_storage_key=storage_key,
                expires_at=datetime.now(timezone.utc) + timedelta(days=get_settings().extraction_snapshot_retention_days),
                system_prompt_sha256=snapshot.system_prompt_sha256,
                parser_hints_sha256=snapshot.parser_hints_sha256,
                prompt_version=PROMPT_VERSION,
                provider=provider,
                model=model,
            )
        )

    try:
        storage.put(storage_key, snapshot.payload, "application/json")
        result = extract_opportunities(source.combined, parser_hints)
        opportunities = validate(result, source.combined)

        subject = ingested.email["subject"] or ingested.message_id
        documents = [
            DocumentInput(
                f"{safe_filename(subject)}.eml",
                ingested.eml_key,
                source.email_text,
            )
        ]
        documents += [
            DocumentInput(
                attachment.filename,
                attachment.storage_key,
                source.attachment_texts.get(attachment.filename),
            )
            for attachment in ingested.attachments
        ]

        created = 0
        with session_factory.begin() as db:
            for opportunity in opportunities:
                _, is_new = save_opportunity(db, opportunity, documents)
                created += is_new
            db.execute(
                update(ExtractionRun)
                .where(ExtractionRun.id == run_id)
                .values(
                    status="succeeded",
                    finished_at=datetime.now(timezone.utc),
                    opportunity_count=len(opportunities),
                    error_type=None,
                )
            )

        log.info(
            "extraction run %s completed: status=succeeded opportunities=%d new=%d merged=%d",
            run_id,
            len(opportunities),
            created,
            len(opportunities) - created,
        )
        return len(opportunities)
    except Exception as error:
        try:
            _finish_run(
                session_factory,
                run_id,
                status="failed",
                error_type=type(error).__name__,
            )
        except Exception:
            log.exception("could not persist extraction failure for run %s", run_id)
        # Never log exception messages: provider/storage exceptions can echo
        # prompts, response bodies, URLs, or credentials.
        log.error("extraction run %s failed (%s)", run_id, type(error).__name__)
        raise
