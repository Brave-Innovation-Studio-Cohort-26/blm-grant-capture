"""SQLAlchemy model for canonical grant opportunities."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Integer,
    Numeric,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.document import Document
    from app.db.models.requirement import Requirement


class Opportunity(Base):
    """A grant opportunity tracked through the capture workflow."""

    __tablename__ = "opportunities"
    __table_args__ = (
        CheckConstraint(
            "number_previous_applications >= 0",
            name="opportunities_number_previous_applications_check",
        ),
        CheckConstraint(
            "status IN ('needs_review', 'pending', 'approved', 'rejected', "
            "'in_progress', 'completed', 'expired')",
            name="opportunities_status_check",
        ),
        {"schema": "grants"},
    )

    opportunity_id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    funder: Mapped[str | None] = mapped_column(Text)
    number_previous_applications: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )
    deadline: Mapped[date | None] = mapped_column(Date)
    award_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default=text("'needs_review'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    requirements: Mapped[list[Requirement]] = relationship(
        back_populates="opportunity",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    documents: Mapped[list[Document]] = relationship(
        back_populates="opportunity",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
