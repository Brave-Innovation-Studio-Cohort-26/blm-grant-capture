"""Staged Grant Finder imports and source-linked structured records."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, LargeBinary, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class GrantImportBatch(Base):
    __tablename__ = "grant_import_batches"
    __table_args__ = {"schema": "grants"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(Text, nullable=False)
    content_type: Mapped[str] = mapped_column(Text, nullable=False)
    file_sha256: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    source_file: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'preview'"))
    preview_records: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    warnings: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    created_by: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class GrantFinderRecord(Base):
    __tablename__ = "grant_finder_records"
    __table_args__ = {"schema": "grants"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    import_batch_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("grants.grant_import_batches.id", ondelete="RESTRICT"), nullable=False
    )
    opportunity_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("grants.opportunities.opportunity_id", ondelete="RESTRICT"), nullable=False
    )
    identity_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
