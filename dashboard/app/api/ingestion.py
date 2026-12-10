"""Operational views of ingestion runs, plus admin-only retry and manual run actions."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.auth import AuthenticatedUser
from app.api.schemas import IngestionRunListResponse
from app.db.database import get_db, get_worker_session_factory
from app.db.models import IngestionRun, UserRole
from app.orchestration.process_scheduled_message import run_batch

router = APIRouter(prefix="/ingestion-runs", tags=["ingestion"])


def _worker() -> Session:
    try:
        return get_worker_session_factory()()
    except (RuntimeError, ValueError) as error:
        raise HTTPException(503, "Write access is not configured.") from error


@router.get("")
def list_ingestion_runs(
    _: AuthenticatedUser,
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> IngestionRunListResponse:
    runs = db.scalars(
        select(IngestionRun)
        .order_by(IngestionRun.started_at.desc().nulls_last())
        .limit(limit)
    )
    return IngestionRunListResponse(items=list(runs))


@router.get("/summary")
def ingestion_summary(
    _: AuthenticatedUser,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Return aggregate operational counts without exposing message identifiers."""
    rows = db.execute(
        select(IngestionRun.status, func.count())
        .group_by(IngestionRun.status)
    ).all()
    counts = {status: int(count) for status, count in rows}
    latest_success = db.scalar(
        select(func.max(IngestionRun.processed_at)).where(IngestionRun.status == "processed")
    )
    return {
        "counts": {
            status: counts.get(status, 0)
            for status in ("pending", "processing", "failed", "dead_letter", "processed")
        },
        "total": sum(counts.values()),
        "last_success_at": latest_success,
    }


def _require_admin(db: Session, user: dict, action: str) -> None:
    try:
        user_id = uuid.UUID(user["id"])
    except (ValueError, KeyError) as error:
        raise HTTPException(401, "A valid user session is required.") from error
    role = db.scalar(select(UserRole.role).where(UserRole.user_id == user_id))
    if role != "admin":
        raise HTTPException(403, f"Only an admin can {action}.")


@router.post("/run")
def run_ingestion_now(user: AuthenticatedUser) -> dict[str, str | int]:
    """Run one bounded ingestion batch now, the same batch the weekly cron runs.

    Messages are claimed row by row, so a manual run that overlaps the cron
    cannot process the same email twice.
    """
    with _worker() as db:
        _require_admin(db, user, "run ingestion")
    return run_batch()


@router.post("/{message_id}/retry")
def retry_ingestion_run(message_id: str, user: AuthenticatedUser) -> dict:
    with _worker() as db:
        _require_admin(db, user, "retry ingestion runs")

        run = db.get(IngestionRun, message_id)
        if run is None:
            raise HTTPException(404, "Ingestion run not found.")
        if run.status not in {"failed", "dead_letter"}:
            raise HTTPException(409, "Only failed or dead-letter runs can be retried.")

        run.status = "pending"
        run.attempts = 0
        run.started_at = None
        run.next_retry_at = None
        run.processed_at = None
        run.opportunity_count = None
        run.last_error = None
        db.commit()
        return {"message_id": message_id, "status": run.status}