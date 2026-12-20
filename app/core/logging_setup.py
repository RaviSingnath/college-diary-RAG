"""One place that sets up logging for the whole application.

Call configure_logging() once at startup. Elsewhere, get a logger with
get_logger(__name__). Logs go to standard output, which is where container
platforms collect them.

Development prints readable lines. Staging and production print one JSON object
per line, which log tools can search and filter.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone

from app.core.config import Settings

_HANDLER_NAME = "college-diary-assistant"
_TEXT_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"


class JsonFormatter(logging.Formatter):
    """Format each log record as one line of JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "time": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO", json_output: bool = False) -> None:
    """Set up the root logger. Safe to call more than once: it never adds a second handler."""
    root = logging.getLogger()
    root.setLevel(level)

    for handler in list(root.handlers):
        if handler.get_name() == _HANDLER_NAME:
            root.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    handler.set_name(_HANDLER_NAME)
    handler.setFormatter(JsonFormatter() if json_output else logging.Formatter(_TEXT_FORMAT))
    root.addHandler(handler)


def configure_from_settings(settings: Settings) -> None:
    """Use the level from settings, and JSON output everywhere except development."""
    configure_logging(settings.log_level, json_output=settings.app_env != "development")


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
