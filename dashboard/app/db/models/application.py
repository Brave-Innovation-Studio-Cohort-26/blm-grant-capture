"""Cycle-specific grant applications, status history, and award receipts."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Numeric, SmallInteger, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class GrantApplication(Base):
    __tablename__ = "grant_applications"
    __table_args__ = {"schema": "grants"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    opportunity_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("grants.opportunities.opportunity_id", ondelete="CASCADE"),
        nullable=False,
    )
    application_cycle: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    draft_status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'not_started'")
    )
    outcome: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'pending'"))
    requested_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    portal_url: Mapped[str | None] = mapped_column(Text)
    portal_url_source: Mapped[str | None] = mapped_column(Text)
    awarded_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    submitted_at: Mapped[date | None] = mapped_column(Date)
    decision_at: Mapped[date | None] = mapped_column(Date)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class ApplicationStatusEvent(Base):
    __tablename__ = "application_status_events"
    __table_args__ = {"schema": "grants"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("grants.grant_applications.id", ondelete="CASCADE"),
        nullable=False,
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    actor_email: Mapped[str | None] = mapped_column(Text)
    field: Mapped[str] = mapped_column(Text, nullable=False)
    from_value: Mapped[str | None] = mapped_column(Text)
    to_value: Mapped[str] = mapped_column(Text, nullable=False)
    at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class GrantReceipt(Base):
    __tablename__ = "grant_receipts"
    __table_args__ = {"schema": "grants"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("grants.grant_applications.id", ondelete="CASCADE"),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    received_on: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
