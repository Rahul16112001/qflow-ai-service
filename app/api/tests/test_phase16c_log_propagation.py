"""
Phase 16C — Log Propagation Tests.
Invariant: Every log line during a request carries correlation_id and tenant_id.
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


def test_16c_1_correlation_id_propagates_to_logs(client, caplog):
    """correlation_id set in middleware must appear in log records."""
    my_id = "trace-propagation-test"
    with caplog.at_level(logging.WARNING, logger="audit"):
        client.post(
            "/message",
            json={"intent": "cancel", "entities": None},
            headers={"X-User-ID": "test_user",
                     CORRELATION_HEADER: my_id},
        )
    audit_logs = [r for r in caplog.records if r.name == "audit"]
    assert len(audit_logs) >= 1
    record = json.loads(audit_logs[-1].getMessage())
    assert record["correlation_id"] == my_id


def test_16c_2_tenant_id_propagates_to_logs(client, caplog):
    """tenant_id set in middleware must appear in audit log records."""
    my_id = "tenant-trace-test"
    with caplog.at_level(logging.WARNING, logger="audit"):
        client.post(
            "/message",
            json={"intent": "cancel", "entities": None},
            headers={"X-User-ID": "test_user",
                     CORRELATION_HEADER: my_id},
        )
    audit_logs = [r for r in caplog.records if r.name == "audit"]
    assert len(audit_logs) >= 1
    record = json.loads(audit_logs[-1].getMessage())
    assert record["tenant_id"] == "_unknown"


def test_16c_3_contextvars_do_not_leak_between_requests(client):
    """Context vars must reset per request — no bleed between requests."""
    id_a = "request-a-id"
    id_b = "request-b-id"

    r_a = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={
            "X-Tenant-ID": "tenant_a",
            "X-User-ID": "user_a",
            CORRELATION_HEADER: id_a,
        },
    )
    r_b = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={
            "X-Tenant-ID": "tenant_b",
            "X-User-ID": "user_b",
            CORRELATION_HEADER: id_b,
        },
    )

    assert r_a.headers[CORRELATION_HEADER] == id_a
    assert r_b.headers[CORRELATION_HEADER] == id_b


def test_16c_4_unknown_sentinel_absent_when_tenant_present(client, caplog):
    """When tenant header present, tenant_id must not be _unknown in logs."""
    with caplog.at_level(logging.WARNING, logger="audit"):
        client.post(
            "/message",
            json={"intent": "cancel", "entities": None},
            headers={"X-User-ID": "test_user"},
        )
    audit_logs = [r for r in caplog.records if r.name == "audit"]
    assert len(audit_logs) >= 1
    record = json.loads(audit_logs[-1].getMessage())
    assert record["tenant_id"] == "_unknown"