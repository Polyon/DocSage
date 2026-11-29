import io
import json
import logging

import pytest

from rag_core.logging_config import JsonFormatter, configure_logging, get_logger, log_event


@pytest.fixture
def captured():
    stream = io.StringIO()
    logger = configure_logging(logging.INFO, stream)
    yield stream
    for handler in list(logger.handlers):
        if getattr(handler, "_rag_core_json", False):
            logger.removeHandler(handler)
    logger.propagate = True


def test_events_are_one_json_object_per_line_with_structured_fields(captured):
    log_event(get_logger("ingestion"), "file_indexed", file_name="a.pdf", chunks=3)

    record = json.loads(captured.getvalue())
    assert record["event"] == "file_indexed"
    assert record["logger"] == "rag_core.ingestion"
    assert record["level"] == "INFO"
    assert record["file_name"] == "a.pdf"
    assert record["chunks"] == 3
    assert "ts" in record


def test_failures_include_the_exception(captured):
    try:
        raise ValueError("corrupt file")
    except ValueError:
        log_event(get_logger(), "file_failed", level=logging.ERROR, exc_info=True)

    assert "corrupt file" in json.loads(captured.getvalue())["exception"]


def test_reconfiguring_does_not_duplicate_output(captured):
    stream = io.StringIO()
    configure_logging(logging.INFO, stream)
    configure_logging(logging.INFO, stream)

    log_event(get_logger(), "once")

    assert len(stream.getvalue().splitlines()) == 1


def test_reserved_field_names_are_rejected():
    with pytest.raises(ValueError, match="Reserved"):
        log_event(get_logger(), "x", name="clash")


def test_unserializable_values_do_not_break_logging():
    record = logging.LogRecord("rag_core", logging.INFO, "", 0, "e", (), None)
    record.fields = {"obj": object()}

    assert "obj" in json.loads(JsonFormatter().format(record))
