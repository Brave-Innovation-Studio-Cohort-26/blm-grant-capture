"""SQLAlchemy model for opportunity requirements."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    SmallInteger,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.opportunity import Opportunity


class Requirement(Base):
    """An application requirement extracted from grant source material."""

    __tablename__ = "requirements"
    __table_args__ = (
        CheckConstraint(
            "application_type IN ('email_letter', 'web_form', 'application')",
            name="requirements_application_type_check",
        ),
        CheckConstraint(
            "ai_rating BETWEEN 0 AND 10",
            name="requirements_ai_rating_check",
        ),
        {"schema": "grants"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    opportunity_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "grants.opportunities.opportunity_id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    application_type: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_text: Mapped[str | None] = mapped_column(Text)
    ai_rating: Mapped[int | None] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    opportunity: Mapped[Opportunity] = relationship(back_populates="requirements")
