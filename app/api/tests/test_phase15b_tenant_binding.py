"""
Phase 15B — Mandatory Tenant Binding Tests.
Invariant: No request reaches business logic without validated tenant context.
"""

import pytest
from fastapi.testclient import TestClient
from app.api.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_15b_1_missing_tenant_id_rejected(client):
    """No X-Tenant-ID — must be rejected at middleware."""
    r = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-User-ID": "test_user"},
    )
    assert r.status_code == 400
    assert "X-Tenant-ID" in r.json()["detail"]


def test_15b_2_missing_user_id_rejected(client):
    """No X-User-ID — must be rejected at middleware."""
    r = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-Tenant-ID": "test_tenant"},
    )
    assert r.status_code == 400
    assert "X-User-ID" in r.json()["detail"]


def test_15b_3_both_headers_present_succeeds(client):
    """Both headers present — must reach business logic."""
    r = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "test_user"},
    )
    assert r.status_code != 401
    assert r.status_code != 403
    assert r.status_code != 500


def test_15b_4_internal_route_excluded(client, monkeypatch):
    """Internal routes bypass tenant middleware."""
    monkeypatch.setenv("INTERNAL_API_KEY", "test-key")
    r = client.get(
        "/internal/metrics",
        headers={"X-Internal-Key": "test-key"},
    )
    assert r.status_code == 200


def test_15b_5_empty_tenant_id_rejected(client):
    """Whitespace-only tenant ID must be rejected."""
    r = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-Tenant-ID": "   ", "X-User-ID": "test_user"},
    )
    assert r.status_code == 400


def test_15b_6_existing_suite_unaffected(client):
    """Full happy path still works after middleware added."""
    r = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "test_user"},
    )
    assert r.status_code == 200