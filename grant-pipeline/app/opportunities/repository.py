"""Database queries relating to opportunities.

Keeps SQL/database code separate from the LLM processing code.
"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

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
    return db.get(Opportunity, opportunity_id)


def list_opportunities(db: Session, status: str | None = None, limit: int = 100) -> list[Opportunity]:
    stmt = select(Opportunity).order_by(Opportunity.deadline.asc().nulls_last()).limit(limit)
    if status:
        stmt = stmt.where(Opportunity.status == status)
    return list(db.scalars(stmt))
