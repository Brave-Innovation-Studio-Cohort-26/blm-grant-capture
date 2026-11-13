"""Database queries relating to opportunities.

Keeps SQL/database code separate from the LLM processing code.
"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Opportunity


def find_opportunity(db: Session, title: str, funder: str | None) -> Opportunity | None:
    """Same title (case and spacing ignored) and a compatible funder."""

    stmt = select(Opportunity).where(
        func.lower(func.trim(Opportunity.title)) == title.strip().lower()
    )
    if funder:
        stmt = stmt.where(
            or_(
                Opportunity.funder.is_(None),
                func.lower(func.trim(Opportunity.funder)) == funder.strip().lower(),
            )
        )
    return db.scalars(stmt.order_by(Opportunity.opportunity_id).limit(1)).first()


def add_opportunity(db: Session, opportunity: Opportunity) -> Opportunity:
    db.add(opportunity)
    db.flush()  # assigns opportunity_id
    return opportunity


def get_opportunity(db: Session, opportunity_id: int) -> Opportunity | None:
    stmt = (
        select(Opportunity)
        .options(
            selectinload(Opportunity.requirements),
            selectinload(Opportunity.documents),
        )
        .where(Opportunity.opportunity_id == opportunity_id)
    )
    return db.scalars(stmt).first()


def list_opportunities(
    db: Session,
    status: str | None = None,
    search: str | None = None,
    limit: int = 100,
    offset: int = 0,
    stage: int | None = None,
) -> tuple[list[Opportunity], int]:
    filters = []
    if status:
        filters.append(Opportunity.status == status)
    if stage is not None:
        filters.append(Opportunity.stage == stage)
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Opportunity.title.ilike(pattern),
                Opportunity.funder.ilike(pattern),
            )
        )

    count_stmt = select(func.count()).select_from(Opportunity).where(*filters)
    total = db.scalar(count_stmt) or 0
    stmt = (
        select(Opportunity)
        .where(*filters)
        .order_by(
            Opportunity.deadline.asc().nulls_last(),
            Opportunity.created_at.desc(),
            Opportunity.opportunity_id,
        )
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt)), total
