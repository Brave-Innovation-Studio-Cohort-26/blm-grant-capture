"""Read endpoints for extracted grant opportunities."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.schemas import (
    OpportunityDetail,
    OpportunityListResponse,
    OpportunityStatus,
)
from app.api.auth import AuthenticatedUser
from app.db.database import get_db
from app.opportunities import repository

router = APIRouter(prefix="/opportunities", tags=["opportunities"])


@router.get("")
def list_opportunities(
    _: AuthenticatedUser,
    search: str | None = Query(default=None, max_length=200),
    status: OpportunityStatus | None = None,
    stage: int | None = Query(default=None, ge=0, le=8),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> OpportunityListResponse:
    items, total = repository.list_opportunities(
        db,
        status=status.value if status else None,
        search=search.strip() if search else None,
        limit=limit,
        offset=offset,
        stage=stage,
    )
    return OpportunityListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{opportunity_id}",
    responses={404: {"description": "Opportunity not found"}},
)
def get_opportunity(
    opportunity_id: int,
    _: AuthenticatedUser,
    db: Session = Depends(get_db),
) -> OpportunityDetail:
    opportunity = repository.get_opportunity(db, opportunity_id)
    if opportunity is None:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    return OpportunityDetail.model_validate(opportunity)