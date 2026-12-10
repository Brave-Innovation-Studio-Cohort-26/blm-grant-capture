"""Authenticated Vercel Cron endpoint for one-message ingestion."""

import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.core.config import get_settings
from app.orchestration.process_scheduled_message import run_batch

router = APIRouter(prefix="/cron", tags=["cron"])


def require_cron_secret(authorization: Annotated[str | None, Header()] = None) -> None:
    expected = get_settings().cron_secret
    if not expected or len(expected) < 32:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scheduled ingestion is not configured with a sufficiently long secret",
        )

    scheme, separator, supplied = (authorization or "").partition(" ")
    if (
        not separator
        or scheme.lower() != "bearer"
        or not secrets.compare_digest(supplied, expected)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid cron bearer secret is required",
            headers={"WWW-Authenticate": "Bearer"},
        )


@router.get("/ingest", dependencies=[Depends(require_cron_secret)])
def ingest_batch() -> dict[str, str | int]:
    return run_batch()


def _grant_finder_session_factory():
    from app.db.database import get_worker_session_factory

    try:
        return get_worker_session_factory()
    except (RuntimeError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Write access is not configured",
        ) from error


@router.get("/grant-finder/start", dependencies=[Depends(require_cron_secret)])
def grant_finder_start() -> dict:
    """Start the weekly Grant Finder agent session (skipped if one is still running)."""
    from app.grant_finder.agent_runs import GrantFinderNotConfigured, start_run

    try:
        return start_run(_grant_finder_session_factory())
    except GrantFinderNotConfigured as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error


@router.get("/grant-finder/collect", dependencies=[Depends(require_cron_secret)])
def grant_finder_collect() -> dict:
    """Save finished Grant Finder sessions as import previews awaiting review."""
    from app.grant_finder.agent_runs import collect_runs

    return collect_runs(_grant_finder_session_factory())
