"""Retry limits and scheduling for failed Gmail ingestion runs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

MAX_ATTEMPTS = 5
BASE_DELAY_SECONDS = 60
MAX_DELAY_SECONDS = 60 * 60


def retry_delay_seconds(attempts: int) -> int:
    """Return a capped exponential delay after the given failed attempt."""
    if attempts < 1:
        raise ValueError("attempts must be at least one")
    return min(BASE_DELAY_SECONDS * (2 ** (attempts - 1)), MAX_DELAY_SECONDS)


def failure_schedule(
    attempts: int, *, now: datetime | None = None
) -> tuple[str, datetime | None]:
    """Select the retry state and due time after a failed processing attempt."""
    if attempts >= MAX_ATTEMPTS:
        return "dead_letter", None
    failed_at = now or datetime.now(timezone.utc)
    return "failed", failed_at + timedelta(seconds=retry_delay_seconds(attempts))
