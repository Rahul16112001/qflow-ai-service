"""
Phase 16B — Structured Logging Tests.
Invariant: Every log line is valid JSON with required fields.
"""

import json
import logging
import pytest
from fastapi.testclient import TestClient
from app.api.main import app
from app.logging_config import StructuredFormatter


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_16b_1_formatter_produces_valid_json():
    """StructuredFormatter must produce parseable JSON."""
    formatter = StructuredFormatter()
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg="hello world",
        args=(),
        exc_info=None,
    )
    output = formatter.format(record)
    parsed = json.loads(output)
    assert parsed["message"] == "hello world"
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "test"
    assert "timestamp" in parsed


def test_16b_2_formatter_includes_correlation_id():
    """StructuredFormatter must include correlation_id if present."""
    formatter = StructuredFormatter()
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg="traced",
        args=(),
        exc_info=None,
    )
    record.correlation_id = "test-corr-id"
    output = formatter.format(record)
    parsed = json.loads(output)
    assert parsed["correlation_id"] == "test-corr-id"


def test_16b_3_formatter_includes_tenant_id():
    """StructuredFormatter must include tenant_id if present."""
    formatter = StructuredFormatter()
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg="tenant log",
        args=(),
        exc_info=None,
    )
    record.tenant_id = "tenant_x"
    output = formatter.format(record)
    parsed = json.loads(output)
    assert parsed["tenant_id"] == "tenant_x"


def test_16b_4_formatter_handles_exception_info():
    """StructuredFormatter must include exception field on errors."""
    formatter = StructuredFormatter()
    try:
        raise ValueError("test error")
    except ValueError:
        import sys
        exc_info = sys.exc_info()

    record = logging.LogRecord(
        name="test",
        level=logging.ERROR,
        pathname="",
        lineno=0,
        msg="error occurred",
        args=(),
        exc_info=exc_info,
    )
    output = formatter.format(record)
    parsed = json.loads(output)
    assert "exception" in parsed
    assert "ValueError" in parsed["exception"]


def test_16b_5_missing_fields_use_unknown_sentinel():
    """Records without correlation_id or tenant_id must use _unknown sentinel."""
    formatter = StructuredFormatter()
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg="bare record",
        args=(),
        exc_info=None,
    )
    output = formatter.format(record)
    parsed = json.loads(output)
    assert parsed["correlation_id"] == "_unknown"
    assert parsed["tenant_id"] == "_unknown"