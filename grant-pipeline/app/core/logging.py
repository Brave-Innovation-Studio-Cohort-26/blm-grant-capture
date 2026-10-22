"""Plain timestamped logs to stdout, which Docker and Railway both collect."""

import logging
import sys

from app.core.config import get_settings


def setup_logging() -> None:
    logging.basicConfig(
        level=get_settings().log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stdout,
    )
    # The Google client logs every HTTP call at INFO; keep it quiet.
    logging.getLogger("googleapiclient").setLevel(logging.WARNING)
