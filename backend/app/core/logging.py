"""Structured logs, one JSON object per line."""

import json
import logging
import sys
from typing import Any

logger = logging.getLogger("sar")


def configure_logging() -> None:
    if logger.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def log_event(event: str, **fields: Any) -> None:
    """Log names, counts and timings only. Never pass cell values, names or credentials."""
    logger.info(json.dumps({"event": event, **fields}, default=str))
