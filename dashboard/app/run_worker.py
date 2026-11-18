"""Local entry point for one bounded scheduled-ingestion run."""

import logging

from app.core.logging import setup_logging
from app.orchestration.process_scheduled_message import run_batch

log = logging.getLogger(__name__)


def main() -> None:
    setup_logging()
    result = run_batch()
    status = result.get("status")
    log.info("scheduled ingestion finished: %s", result)
    if status not in {"processed", "idle"}:
        raise RuntimeError(f"Worker returned unexpected status: {status!r}")


if __name__ == "__main__":
    main()
