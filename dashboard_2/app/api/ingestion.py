"""Read-only operational views of scheduled ingestion runs."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import AuthenticatedUser
from app.api.schemas import IngestionRunListResponse
from app.db.database import get_db
from app.db.models import IngestionRun

router = APIRouter(prefix="/ingestion-runs", tags=["ingestion"])


@router.get("")
def list_ingestion_runs(
    _: AuthenticatedUser,
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(default=20, ge=1, le=100)],
) -> IngestionRunListResponse:
    runs = db.scalars(
        select(IngestionRun)
        .order_by(IngestionRun.started_at.desc().nulls_last())
        .limit(limit)
    )
    return IngestionRunListResponse(items=list(runs))