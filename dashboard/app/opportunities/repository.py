"""Database queries relating to opportunities.

Keeps SQL/database code separate from the LLM processing code.
"""

from __future__ import annotations

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Opportunity
from app.opportunities.normalization import normalize_identity


def _normalized_sql(column):
    """Match normalize_identity's case/whitespace behavior in PostgreSQL."""
    return func.lower(func.regexp_replace(func.trim(column), r"\\s+", " ", "g"))


def find_opportunity(db: Session, title: str, funder: str | None) -> Opportunity | None:
    """Find a conservative identity match; ambiguous unknown funders do not merge.

    Punctuation is deliberately preserved. Fuzzy title matching and URL-based
    linking remain separate reviewable work rather than an automatic merge rule.
    """
    normalized_title = normalize_identity(title)
    if not normalized_title:
        return None

    stmt = select(Opportunity).where(
        _normalized_sql(Opportunity.title) == normalized_title
    )
    if funder:
        normalized_funder = normalize_identity(funder)
        stmt = stmt.where(
            or_(
                Opportunity.funder.is_(None),
                _normalized_sql(Opportunity.funder) == normalized_funder,
            )
        ).order_by(
            case(
                (_normalized_sql(Opportunity.funder) == normalized_funder, 0),
                else_=1,
            ),
            Opportunity.opportunity_id,
        )
    else:
        # Do not attach a grant with an unknown funder to a known funder record.
        stmt = stmt.where(Opportunity.funder.is_(None)).order_by(
            Opportunity.opportunity_id
        )

    return db.scalars(stmt.limit(1)).first()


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
