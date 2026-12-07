"""SQLAlchemy model for opportunity documents."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.opportunity import Opportunity


class Document(Base):
    """A document stored in S3 and associated with an opportunity."""

    __tablename__ = "documents"
    __table_args__ = {"schema": "grants"}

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
    filename: Mapped[str] = mapped_column(Text, nullable=False)
    s3_object_key: Mapped[str] = mapped_column(Text, nullable=False)
    extracted_text: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    opportunity: Mapped[Opportunity] = relationship(back_populates="documents")
