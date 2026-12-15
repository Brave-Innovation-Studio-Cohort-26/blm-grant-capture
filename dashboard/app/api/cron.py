"""Authenticated Vercel Cron endpoint for bounded-batch ingestion."""

import logging
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.core.config import get_settings
from app.orchestration.process_scheduled_message import run_batch

router = APIRouter(prefix="/cron", tags=["cron"])
logger = logging.getLogger(__name__)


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


@router.get("/application-links", dependencies=[Depends(require_cron_secret)])
def application_links() -> dict:
    """Find application pages for the next batch of grants that do not have one."""
    from app.opportunities.application_links import find_links

    return find_links(_grant_finder_session_factory())


# Seconds of the 300 s function limit that the weekly run may spend in total
# before ingestion stops picking up new emails (same 30 s margin as ingestion).
WEEKLY_TIME_BUDGET_SECONDS = 270


@router.get("/weekly", dependencies=[Depends(require_cron_secret)])
def weekly_run() -> dict:
    return run_weekly_jobs()


def run_weekly_jobs() -> dict:
    """Run every weekly job together: start the Grant Finder agent, collect any
    finished agent runs, then process the Gmail alert backlog.

    Shared by the Monday cron and the dashboard's admin-only Run now button.
    Each step is independent; one failing does not stop the others.
    """
    import time

    from app.grant_finder.agent_runs import GrantFinderNotConfigured, collect_runs, start_run

    started = time.monotonic()
    result: dict = {}

    try:
        result["grant_finder_start"] = start_run(_grant_finder_session_factory())
    except GrantFinderNotConfigured as error:
        result["grant_finder_start"] = {"status": "not_configured", "detail": str(error)}
    except Exception as error:  # keep going: email ingestion must still run
        logger.exception("weekly run: Grant Finder start failed")
        result["grant_finder_start"] = {"status": "error", "detail": type(error).__name__}

    try:
        result["grant_finder_collect"] = collect_runs(_grant_finder_session_factory())
    except Exception as error:
        logger.exception("weekly run: Grant Finder collect failed")
        result["grant_finder_collect"] = {"status": "error", "detail": type(error).__name__}

    remaining = WEEKLY_TIME_BUDGET_SECONDS - (time.monotonic() - started)
    try:
        result["gmail_ingestion"] = run_batch(time_budget_seconds=remaining)
    except Exception as error:
        logger.exception("weekly run: Gmail ingestion failed")
        result["gmail_ingestion"] = {"status": "error", "detail": type(error).__name__}
    return result
