"""SQLAlchemy model for canonical grant opportunities."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Integer,
    Numeric,
    SmallInteger,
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
        CheckConstraint(
            "support_type IN ('cash_grant', 'in_kind_donation', 'sponsorship', 'other')",
            name="opportunities_support_type_check",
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
    support_type: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'cash_grant'")
    )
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

    stage: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("0"))
    outcome: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'pending'"))
    reviewed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    qualified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    program: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'General/Other'")
    )
    cycle: Mapped[str | None] = mapped_column(Text)
    timeline: Mapped[str | None] = mapped_column(Text)
    decision_process: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'Email ingestion'")
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    # Where to apply; filled by app/opportunities/application_links.py.
    application_url: Mapped[str | None] = mapped_column(Text)
    application_url_kind: Mapped[str | None] = mapped_column(Text)
    application_url_source: Mapped[str | None] = mapped_column(Text)
    application_url_status: Mapped[str | None] = mapped_column(Text)
    application_url_note: Mapped[str | None] = mapped_column(Text)
    application_url_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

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
