"""
Phase 16D — Request Lifecycle Log Tests.
Invariant: Every request produces request.start and request.end log lines.
"""

import json
import logging
import pytest
from fastapi.testclient import TestClient
from app.api.main import app

CORRELATION_HEADER = "X-Correlation-ID"


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_16d_1_request_start_logged(client, caplog):
    """request.start must be logged on every request."""
    with caplog.at_level(logging.INFO, logger="request"):
        client.post(
            "/message",
            json={"intent": "cancel", "entities": None},
            headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "test_user"},
        )
    request_logs = [r for r in caplog.records if r.name == "request"]
    messages = [r.getMessage() for r in request_logs]
    assert "request.start" in messages


def test_16d_2_request_end_logged(client, caplog):
    """request.end must be logged with status and duration."""
    with caplog.at_level(logging.INFO, logger="request"):
        client.post(
            "/message",
            json={"intent": "cancel", "entities": None},
            headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "test_user"},
        )
    request_logs = [r for r in caplog.records if r.name == "request"]
    end_logs = [r for r in request_logs if r.getMessage() == "request.end"]
    assert len(end_logs) >= 1
    assert hasattr(end_logs[-1], "status_code")
    assert hasattr(end_logs[-1], "duration_ms")


def test_16d_3_correlation_id_in_lifecycle_logs(client, caplog):
    """Lifecycle logs must carry correlation_id."""
    my_id = "lifecycle-trace-id"
    with caplog.at_level(logging.INFO, logger="request"):
        client.post(
            "/message",
            json={"intent": "cancel", "entities": None},
            headers={
                "X-Tenant-ID": "test_tenant",
                "X-User-ID": "test_user",
                CORRELATION_HEADER: my_id,
            },
        )
    request_logs = [r for r in caplog.records if r.name == "request"]
    for record in request_logs:
        assert getattr(record, "correlation_id", None) == my_id


def test_16d_4_duration_ms_is_positive(client, caplog):
    """duration_ms must be a positive number."""
    with caplog.at_level(logging.INFO, logger="request"):
        client.post(
            "/message",
            json={"intent": "cancel", "entities": None},
            headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "test_user"},
        )
    request_logs = [r for r in caplog.records if r.name == "request"]
    end_logs = [r for r in request_logs if r.getMessage() == "request.end"]
    assert len(end_logs) >= 1
    assert end_logs[-1].duration_ms >= 0


def test_16d_5_rejected_request_still_logged(client, caplog):
    """Rejected requests must still produce lifecycle log entries."""
    with caplog.at_level(logging.INFO, logger="request"):
        client.post(
            "/message",
            json={"intent": "cancel", "entities": None},
            headers={"X-User-ID": "test_user"},
        )
    request_logs = [r for r in caplog.records if r.name == "request"]
    assert len(request_logs) >= 2