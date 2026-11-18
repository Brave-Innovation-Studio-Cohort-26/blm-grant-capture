"""Append-only audit event recording for material grant workflow changes."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.db.models import AuditEvent


def _safe_snapshot(values: dict | None) -> dict | None:
    if values is None:
        return None
    # Free-text notes may contain personal or otherwise sensitive information.
    # Record that the field changed without copying its contents into the audit log.
    safe = {key: value for key, value in values.items()}
    if "notes" in safe:
        safe["notes"] = "[redacted]"
    if "note" in safe:
        safe["note"] = "[redacted]"
    return jsonable_encoder(safe)


def record_audit(
    db: Session,
    *,
    entity_type: str,
    entity_id: str | int,
    action: str,
    actor: dict,
    before: dict | None,
    after: dict | None,
) -> None:
    """Add an audit row to the caller's transaction; never commit independently."""
    db.add(AuditEvent(
        entity_type=entity_type,
        entity_id=str(entity_id),
        action=action,
        actor_id=uuid.UUID(actor["id"]),
        actor_email=actor.get("email"),
        before_state=_safe_snapshot(before),
        after_state=_safe_snapshot(after),
    ))
