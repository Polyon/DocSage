"""Structured (JSON) logging for rag_core (FR-015, constitution Principle VI).

As a library, rag_core only attaches a NullHandler to its logger. The host opts
in to JSON output with configure_logging(), or routes the "rag_core" logger
through its own logging setup.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any, TextIO

LOGGER_NAME = "rag_core"

_RESERVED = frozenset(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {
    "message",
    "asctime",
    "fields",
}


class JsonFormatter(logging.Formatter):
    """One JSON object per line: timestamp, level, logger, event, plus structured fields."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        payload.update(getattr(record, "fields", {}))
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def get_logger(name: str | None = None) -> logging.Logger:
    """Return the rag_core logger, or a child such as rag_core.ingestion."""
    return logging.getLogger(f"{LOGGER_NAME}.{name}" if name else LOGGER_NAME)


def log_event(
    logger: logging.Logger,
    event: str,
    *,
    level: int = logging.INFO,
    exc_info: bool = False,
    **fields: Any,
) -> None:
    """Emit a named event with structured key/value fields."""
    clashes = _RESERVED.intersection(fields)
    if clashes:
        raise ValueError(f"Reserved log field name(s): {', '.join(sorted(clashes))}")
    logger.log(level, event, exc_info=exc_info, extra={"fields": fields})


def configure_logging(level: int = logging.INFO, stream: TextIO | None = None) -> logging.Logger:
    """Send rag_core logs to `stream` (default stderr) as JSON. Safe to call repeatedly."""
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        if getattr(handler, "_rag_core_json", False):
            logger.removeHandler(handler)
    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setFormatter(JsonFormatter())
    handler._rag_core_json = True  # type: ignore[attr-defined]
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger
