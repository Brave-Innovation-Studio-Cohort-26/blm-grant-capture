"""Command-line entry point for one pipeline run (Railway cron runs this).

For each labelled email without a processed/ marker: download it, store it,
extract opportunities, save them, then write the marker. An email that fails
is logged and retried on the next run; the run exits 1 so Railway shows it.
"""

import json
import logging
import sys
from datetime import datetime, timezone

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.ingestion import gmail_client
from app.ingestion.storage import get_storage, processed_key
from app.orchestration.ingest_message import ingest_message
from app.orchestration.process_message import process_message

log = logging.getLogger("pipeline")


def run() -> int:
    """Process new emails; returns the number that failed."""

    settings = get_settings()
    storage = get_storage()
    service = gmail_client.get_service()

    ids = gmail_client.list_message_ids(service, settings.gmail_label, settings.gmail_max_messages)
    new_ids = [i for i in ids if not storage.exists(processed_key(i))]
    log.info("%d labelled emails, %d new", len(ids), len(new_ids))

    failures = 0
    for message_id in new_ids:
        try:
            message = gmail_client.fetch_message(service, message_id)
            ingested = ingest_message(message, storage)
            count = process_message(ingested)
            marker = {"processed_at": datetime.now(timezone.utc).isoformat(), "opportunities": count}
            storage.put(processed_key(message_id), json.dumps(marker).encode(), "application/json")
        except Exception:
            log.exception("failed on %s; it will be retried next run", message_id)
            failures += 1

    log.info("run complete: %d processed, %d failed", len(new_ids) - failures, failures)
    return failures


def main() -> None:
    setup_logging()
    sys.exit(1 if run() else 0)


if __name__ == "__main__":
    main()
