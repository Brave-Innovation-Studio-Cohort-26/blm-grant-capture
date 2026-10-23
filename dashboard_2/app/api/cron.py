"""Authenticated Vercel Cron endpoint for one-message ingestion."""

import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.core.config import get_settings
from app.orchestration.process_scheduled_message import run_one_message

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
def ingest_one_message() -> dict[str, str | int]:
    return run_one_message()
