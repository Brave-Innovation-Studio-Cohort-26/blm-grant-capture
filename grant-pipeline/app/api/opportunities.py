"""Read endpoints for extracted grant opportunities."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.schemas import (
    OpportunityDetail,
    OpportunityListResponse,
    OpportunityStatus,
)
from app.api.auth import require_api_token
from app.db.database import get_db
from app.opportunities import repository

router = APIRouter(prefix="/opportunities", tags=["opportunities"])


@router.get("", response_model=OpportunityListResponse)
def list_opportunities(
    search: str | None = Query(default=None, max_length=200),
    status: OpportunityStatus | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _: None = Depends(require_api_token),
    db: Session = Depends(get_db),
) -> OpportunityListResponse:
    items, total = repository.list_opportunities(
        db,
        status=status.value if status else None,
        search=search.strip() if search else None,
        limit=limit,
        offset=offset,
    )
    return OpportunityListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{opportunity_id}", response_model=OpportunityDetail)
def get_opportunity(
    opportunity_id: int,
    _: None = Depends(require_api_token),
    db: Session = Depends(get_db),
) -> OpportunityDetail:
    opportunity = repository.get_opportunity(db, opportunity_id)
    if opportunity is None:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    return OpportunityDetail.model_validate(opportunity)