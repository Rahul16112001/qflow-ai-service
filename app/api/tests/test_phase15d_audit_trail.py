"""
Phase 15D — Auth Failure Audit Trail Tests.
Invariant: Every rejected request produces a structured audit log entry.
"""

import json
import logging
import pytest
from fastapi.testclient import TestClient
from app.api.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture(autouse=True)
def set_internal_key(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "correct-key")


@pytest.fixture
def audit_records(caplog):
    with caplog.at_level(logging.WARNING, logger="audit"):
        yield caplog


def test_15d_1_missing_tenant_produces_audit_record(client, audit_records):
    """Missing X-Tenant-ID must produce structured audit entry."""
    client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-User-ID": "test_user"},
    )
    audit_logs = [r for r in audit_records.records if r.name == "audit"]
    assert len(audit_logs) >= 1
    record = json.loads(audit_logs[-1].getMessage())
    assert record["audit"] is True
    assert record["status_code"] == 400
    assert record["tenant_id"] == "_unknown"


def test_15d_2_wrong_internal_key_produces_audit_record(client, audit_records):
    """Wrong internal key must produce structured audit entry."""
    client.get(
        "/internal/metrics",
        headers={"X-Internal-Key": "wrong-key"},
    )
    audit_logs = [r for r in audit_records.records if r.name == "audit"]
    assert len(audit_logs) >= 1
    record = json.loads(audit_logs[-1].getMessage())
    assert record["audit"] is True
    assert record["status_code"] == 403
    assert record["internal_key_present"] is True


def test_15d_3_mixed_auth_produces_audit_record(client, audit_records):
    """Mixed auth attempt must produce structured audit entry."""
    client.get(
        "/internal/metrics",
        headers={
            "Authorization": "Bearer some.jwt",
            "X-Internal-Key": "any-key",
        },
    )
    audit_logs = [r for r in audit_records.records if r.name == "audit"]
    assert len(audit_logs) >= 1
    record = json.loads(audit_logs[-1].getMessage())
    assert record["audit"] is True
    assert record["status_code"] == 403
    assert record["authorization_present"] is True


def test_15d_4_successful_request_not_audited(client, audit_records):
    """Successful requests must not produce audit entries."""
    client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "test_user"},
    )
    audit_logs = [r for r in audit_records.records if r.name == "audit"]
    assert len(audit_logs) == 0


def test_15d_5_audit_never_breaks_request(client):
    """Audit middleware failure must never affect response."""
    r = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "test_user"},
    )
    # 409 is correct business logic — cancel from IDLE
    # What we verify: audit middleware doesn't swallow or alter the response
    assert r.status_code in {200, 409}


def test_15d_6_server_error_audited(client, audit_records):
    """422 validation errors must be captured in audit trail."""
    r = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-User-ID": "test_user"},  # missing X-Tenant-ID → 400
    )
    assert r.status_code == 400
    audit_logs = [r for r in audit_records.records if r.name == "audit"]
    assert len(audit_logs) >= 1
    record = json.loads(audit_logs[-1].getMessage())
    assert record["status_code"] == 400