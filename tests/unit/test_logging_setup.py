import json
import logging
import sys

import pytest

from app.core.config import load_settings
from app.core.logging_setup import (
    _HANDLER_NAME,
    JsonFormatter,
    configure_from_settings,
    configure_logging,
    get_logger,
)


@pytest.fixture(autouse=True)
def restore_root_logger():
    """Put the root logger back as it was, so these tests do not affect others."""
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


def our_handlers():
    return [h for h in logging.getLogger().handlers if h.get_name() == _HANDLER_NAME]


def test_calling_configure_twice_keeps_one_handler():
    configure_logging("INFO")
    configure_logging("DEBUG")
    assert len(our_handlers()) == 1
    assert logging.getLogger().level == logging.DEBUG


def test_text_output_is_readable(capsys):
    configure_logging("INFO")
    get_logger("app.test").info("index built")
    line = capsys.readouterr().out
    assert "INFO" in line
    assert "app.test: index built" in line


def test_json_output_is_one_valid_object_per_line(capsys):
    configure_logging("INFO", json_output=True)
    get_logger("app.test").warning("slow query: %s ms", 840)
    record = json.loads(capsys.readouterr().out.strip())
    assert record["level"] == "WARNING"
    assert record["logger"] == "app.test"
    assert record["message"] == "slow query: 840 ms"
    assert record["time"].endswith("+00:00")


def test_json_output_includes_exceptions():
    try:
        raise ValueError("boom")
    except ValueError:
        record = logging.LogRecord(
            "app.test", logging.ERROR, __file__, 1, "failed", None, exc_info=sys.exc_info()
        )
    payload = json.loads(JsonFormatter().format(record))
    assert "ValueError: boom" in payload["exception"]


def test_messages_below_the_level_are_dropped(capsys):
    configure_logging("WARNING")
    get_logger("app.test").info("hidden")
    assert capsys.readouterr().out == ""


def test_development_uses_text_and_other_environments_use_json(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@h:5432/postgres")
    monkeypatch.setenv("GEMINI_API_KEY", "key")

    configure_from_settings(load_settings(env_file=None))
    assert not isinstance(our_handlers()[0].formatter, JsonFormatter)

    monkeypatch.setenv("APP_ENV", "staging")
    configure_from_settings(load_settings(env_file=None))
    assert isinstance(our_handlers()[0].formatter, JsonFormatter)
