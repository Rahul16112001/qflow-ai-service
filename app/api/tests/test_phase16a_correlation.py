"""
Phase 16A — Correlation ID Tests.
Invariant: Every request carries a correlation ID through its full lifecycle.
"""

import pytest
from fastapi.testclient import TestClient
from app.api.main import app

CORRELATION_HEADER = "X-Correlation-ID"


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_16a_1_correlation_id_generated_if_absent(client):
    """Server must generate correlation ID if not provided."""
    r = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "test_user"},
    )
    assert r.status_code in {200, 409}
    assert CORRELATION_HEADER in r.headers
    assert len(r.headers[CORRELATION_HEADER]) > 0


def test_16a_2_client_correlation_id_preserved(client):
    """Client-supplied correlation ID must be returned unchanged."""
    my_id = "my-trace-id-12345"
    r = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={
            "X-Tenant-ID": "test_tenant",
            "X-User-ID": "test_user",
            CORRELATION_HEADER: my_id,
        },
    )
    assert r.status_code in {200, 409}
    assert r.headers[CORRELATION_HEADER] == my_id


def test_16a_3_each_request_gets_unique_id(client):
    """Two requests without correlation ID must get different IDs."""
    r1 = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "test_user"},
    )
    r2 = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "test_user"},
    )
    assert r1.headers[CORRELATION_HEADER] != r2.headers[CORRELATION_HEADER]


def test_16a_4_correlation_id_present_on_rejected_request(client):
    """Rejected requests must also return correlation ID."""
    r = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-User-ID": "test_user"},
    )
    assert r.status_code == 400
    assert CORRELATION_HEADER in r.headers


def test_16a_5_audit_record_includes_correlation_id(client, caplog):
    """Audit record must include correlation ID."""
    import json
    import logging
    my_id = "audit-trace-99"
    with caplog.at_level(logging.WARNING, logger="audit"):
        client.post(
            "/message",
            json={"intent": "cancel", "entities": None},
            headers={
                "X-User-ID": "test_user",
                CORRELATION_HEADER: my_id,
            },
        )
    audit_logs = [r for r in caplog.records if r.name == "audit"]
    assert len(audit_logs) >= 1
    record = json.loads(audit_logs[-1].getMessage())
    assert record["correlation_id"] == my_id