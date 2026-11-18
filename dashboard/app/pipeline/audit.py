"""Append-only audit event recording for material grant workflow changes."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.db.models import AuditEvent


def _json_value(value):
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    return value


def _safe_snapshot(values: dict | None) -> dict | None:
    if values is None:
        return None
    # Free-text notes can contain personal or sensitive information. Record the
    # fact that the field changed without copying its contents into audit history.
    safe = dict(values)
    for field in ("notes", "note"):
        if field in safe:
            safe[field] = "[redacted]"
    return _json_value(safe)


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
