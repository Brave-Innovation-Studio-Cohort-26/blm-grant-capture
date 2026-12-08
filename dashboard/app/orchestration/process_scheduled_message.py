"""Claim and process at most one Gmail message per scheduled invocation."""

from __future__ import annotations

import logging
import time

from sqlalchemy import and_, func, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert

from app.core.config import get_settings
from app.db.database import get_worker_session_factory
from app.db.models import IngestionRun
from app.ingestion import gmail_client
from app.ingestion.storage import get_storage
from app.orchestration.ingest_message import ingest_message
from app.orchestration.process_message import process_message
from app.extraction.snapshot_retention import purge_expired_snapshots
from app.orchestration.retry_policy import MAX_ATTEMPTS, failure_schedule

log = logging.getLogger(__name__)


def _claim(session_factory, message_id: str) -> bool:
    with session_factory.begin() as db:
        db.execute(
            insert(IngestionRun)
            .values(gmail_message_id=message_id, status="pending", attempts=0)
            .on_conflict_do_nothing(index_elements=[IngestionRun.gmail_message_id])
        )
        db.execute(
            update(IngestionRun)
            .where(
                IngestionRun.gmail_message_id == message_id,
                IngestionRun.status == "processing",
                IngestionRun.attempts >= MAX_ATTEMPTS,
                IngestionRun.started_at < func.now() - text("interval '15 minutes'"),
            )
            .values(
                status="dead_letter",
                next_retry_at=None,
                last_error="Maximum retry attempts reached after worker timeout.",
            )
        )
        claimable = or_(
            IngestionRun.status == "pending",
            and_(
                IngestionRun.status == "failed",
                IngestionRun.attempts < MAX_ATTEMPTS,
                or_(IngestionRun.next_retry_at.is_(None), IngestionRun.next_retry_at <= func.now()),
            ),
            and_(
                IngestionRun.status == "processing",
                IngestionRun.attempts < MAX_ATTEMPTS,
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
                next_retry_at=None,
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
        next_retry_at = None
        if status == "failed":
            attempts = db.scalar(
                select(IngestionRun.attempts)
                .where(IngestionRun.gmail_message_id == message_id)
                .with_for_update()
            )
            if attempts is not None:
                status, next_retry_at = failure_schedule(attempts)
        db.execute(
            update(IngestionRun)
            .where(IngestionRun.gmail_message_id == message_id)
            .values(
                status=status,
                processed_at=func.now() if status == "processed" else None,
                next_retry_at=next_retry_at,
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
        except Exception as persistence_error:
            log.error(
                "could not persist failure state for Gmail message %s (%s)",
                message_id,
                type(persistence_error).__name__,
            )
        log.error("failed processing Gmail message %s (%s)", message_id, type(error).__name__)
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



def _process_batch_page(
    service,
    messages_api,
    session_factory,
    page_token: str | None,
    label: str,
    limit: int,
    deadline: float,
) -> tuple[list[dict[str, str | int]], str | None]:
    """Process a bounded number of candidates from one Gmail page."""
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
    results: list[dict[str, str | int]] = []

    stopped_early = False
    for message_id in message_ids:
        if len(results) >= limit or time.monotonic() >= deadline:
            stopped_early = True
            break
        if message_id in completed or not _claim(session_factory, message_id):
            continue
        try:
            results.append(_process_claimed_message(service, session_factory, message_id))
        except Exception as error:
            # A failed message is persisted as retryable/dead-letter by the
            # per-message handler. Continue so one bad email cannot starve peers.
            results.append({"status": "failed", "message_id": message_id,
                            "error": type(error).__name__})
    # Gmail pages can contain more candidates than this invocation's batch
    # budget. Keep the current page token when stopping mid-page so remaining
    # messages are revisited on the next run; already processed IDs are skipped
    # by the persisted IngestionRun state.
    next_page_token = page_token if stopped_early else response.get("nextPageToken")
    return results, next_page_token


def run_batch() -> dict[str, str | int]:
    """Process a bounded Gmail batch, respecting both count and time budgets."""
    settings = get_settings()
    session_factory = get_worker_session_factory()
    service = gmail_client.get_service()
    messages_api = service.users().messages()
    deadline = time.monotonic() + settings.gmail_batch_time_budget_seconds
    results: list[dict[str, str | int]] = []
    page_token = None

    for _ in range(settings.gmail_scan_max_pages):
        if len(results) >= settings.gmail_batch_size or time.monotonic() >= deadline:
            break
        page_results, page_token = _process_batch_page(
            service, messages_api, session_factory, page_token,
            settings.gmail_label, settings.gmail_batch_size - len(results), deadline,
        )
        results.extend(page_results)
        if not page_token:
            break

    try:
        purged = purge_expired_snapshots(session_factory, get_storage(), limit=100)
        if purged:
            log.info("purged %d expired extraction snapshots", purged)
    except Exception as error:
        # Retention cleanup must not fail or delay the ingestion batch.
        log.error("extraction snapshot cleanup failed (%s)", type(error).__name__)

    processed = sum(result.get("status") == "processed" for result in results)
    failed = sum(result.get("status") == "failed" for result in results)
    status = "processed" if processed else ("failed" if failed else "idle")
    log.info("scheduled ingestion batch finished: processed=%d failed=%d attempted=%d",
             processed, failed, len(results))
    return {"status": status, "processed": processed, "failed": failed,
            "attempted": len(results), "message": "Batch limit or time budget reached." if results else
            "No unprocessed labelled messages found in the scan window."}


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
