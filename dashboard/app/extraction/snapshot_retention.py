"""Purge expired private extraction snapshots while retaining audit metadata."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import ExtractionRun
from app.ingestion.storage import Storage

log = logging.getLogger(__name__)


def purge_expired_snapshots(
    session_factory: sessionmaker[Session],
    storage: Storage,
    *,
    limit: int = 100,
) -> int:
    """Delete expired objects and retain their hashes/provenance in Postgres."""
    if limit < 1:
        raise ValueError("limit must be positive")

    with session_factory() as db:
        rows = db.execute(
            select(ExtractionRun.id, ExtractionRun.input_storage_key)
            .where(
                ExtractionRun.expires_at <= datetime.now(timezone.utc),
                ExtractionRun.input_storage_key.is_not(None),
                ExtractionRun.snapshot_purged_at.is_(None),
            )
            .order_by(ExtractionRun.expires_at)
            .limit(limit)
        ).all()

    purged = 0
    for run_id, key in rows:
        try:
            storage.delete(key)
        except Exception as error:
            log.error("snapshot purge failed for run %s (%s)", run_id, type(error).__name__)
            continue

        with session_factory.begin() as db:
            db.execute(
                update(ExtractionRun)
                .where(
                    ExtractionRun.id == run_id,
                    ExtractionRun.input_storage_key == key,
                    ExtractionRun.snapshot_purged_at.is_(None),
                )
                .values(
                    input_storage_key=None,
                    snapshot_purged_at=datetime.now(timezone.utc),
                )
            )
        purged += 1

    return purged
