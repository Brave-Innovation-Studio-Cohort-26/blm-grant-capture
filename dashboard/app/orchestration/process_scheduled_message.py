"""Claim and process at most one Gmail message per scheduled invocation."""

from __future__ import annotations

import logging

from sqlalchemy import and_, func, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert

from app.core.config import get_settings
from app.db.database import get_worker_session_factory
from app.db.models import IngestionRun
from app.ingestion import gmail_client
from app.ingestion.storage import get_storage
from app.orchestration.ingest_message import ingest_message
from app.orchestration.process_message import process_message

log = logging.getLogger(__name__)


def _claim(session_factory, message_id: str) -> bool:
    with session_factory.begin() as db:
        db.execute(
            insert(IngestionRun)
            .values(gmail_message_id=message_id, status="pending", attempts=0)
            .on_conflict_do_nothing(index_elements=[IngestionRun.gmail_message_id])
        )
        claimable = or_(
            IngestionRun.status.in_(("pending", "failed")),
            and_(
                IngestionRun.status == "processing",
                IngestionRun.started_at < func.now() - text("interval '15 minutes'"),
            ),
        )
        claimed_id = db.scalar(
            update(IngestionRun)
            .where(IngestionRun.gmail_message_id == message_id, claimable)
            .values(
                status="processing",
                attempts=IngestionRun.attempts + 1,
                started_at=func.now(),
                last_error=None,
            )
            .returning(IngestionRun.gmail_message_id)
        )
        return claimed_id is not None


def _finish(
    session_factory,
    message_id: str,
    status: str,
    *,
    count: int | None = None,
    error: str | None = None,
) -> None:
    with session_factory.begin() as db:
        db.execute(
            update(IngestionRun)
            .where(IngestionRun.gmail_message_id == message_id)
            .values(
                status=status,
                processed_at=func.now() if status == "processed" else None,
                opportunity_count=count,
                last_error=error,
            )
        )


def _completed_ids(session_factory, message_ids: list[str]) -> set[str]:
    with session_factory() as db:
        return set(
            db.scalars(
                select(IngestionRun.gmail_message_id).where(
                    IngestionRun.gmail_message_id.in_(message_ids),
                    IngestionRun.status == "processed",
                )
            )
        )


def _process_claimed_message(
    service, session_factory, message_id: str
) -> dict[str, str | int]:
    try:
        message = gmail_client.fetch_message(service, message_id)
        ingested = ingest_message(message, get_storage())
        count = process_message(ingested, session_factory)
        _finish(session_factory, message_id, "processed", count=count)
        log.info("processed Gmail message %s with %d opportunities", message_id, count)
        return {"status": "processed", "message_id": message_id, "opportunities": count}
    except Exception as error:
        try:
            _finish(
                session_factory,
                message_id,
                "failed",
                error=type(error).__name__,
            )
        except Exception:
            log.exception("could not persist failure state for Gmail message %s", message_id)
        log.exception("failed processing Gmail message %s", message_id)
        raise


def _process_page(
    service,
    messages_api,
    session_factory,
    page_token: str | None,
    label: str,
) -> tuple[dict[str, str | int] | None, str | None]:
    response = (
        messages_api.list(
            userId="me",
            q=f"label:{label}",
            maxResults=100,
            pageToken=page_token,
        )
        .execute(num_retries=3)
    )
    message_ids = [item["id"] for item in response.get("messages", [])]
    completed = _completed_ids(session_factory, message_ids) if message_ids else set()

    for message_id in message_ids:
        if message_id in completed or not _claim(session_factory, message_id):
            continue
        return (
            _process_claimed_message(service, session_factory, message_id),
            response.get("nextPageToken"),
        )

    return None, response.get("nextPageToken")


def run_one_message() -> dict[str, str | int]:
    """Find a labelled unprocessed message and process no more than one."""

    settings = get_settings()
    session_factory = get_worker_session_factory()
    service = gmail_client.get_service()
    messages_api = service.users().messages()
    page_token = None

    for _ in range(settings.gmail_scan_max_pages):
        result, page_token = _process_page(
            service,
            messages_api,
            session_factory,
            page_token,
            settings.gmail_label,
        )
        if result is not None:
            return result
        if not page_token:
            break

    return {"status": "idle", "message": "No unprocessed labelled messages found in the scan window."}
