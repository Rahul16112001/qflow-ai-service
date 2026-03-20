"""
Phase 15A — Internal Route Lockdown Tests.
Invariant: Tenant JWT must never authorize /internal/* routes.
"""

import pytest
from fastapi.testclient import TestClient
from app.api.main import app

INTERNAL_KEY = "test-internal-key-12345"


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture(autouse=True)
def set_internal_key(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", INTERNAL_KEY)


def test_15a_1_internal_metrics_blocked_without_key(client):
    """No key — must be denied."""
    r = client.get("/internal/metrics")
    assert r.status_code == 403


def test_15a_2_internal_metrics_blocked_with_tenant_jwt(client):
    """Tenant JWT must never authorize internal route."""
    r = client.get(
        "/internal/metrics",
        headers={"Authorization": "Bearer some.tenant.jwt"},
    )
    assert r.status_code == 403


def test_15a_3_internal_metrics_accessible_with_correct_key(client):
    """Correct internal key — must succeed."""
    r = client.get(
        "/internal/metrics",
        headers={"X-Internal-Key": INTERNAL_KEY},
    )
    assert r.status_code == 200


def test_15a_4_internal_metrics_blocked_with_wrong_key(client):
    """Wrong key — must be denied."""
    r = client.get(
        "/internal/metrics",
        headers={"X-Internal-Key": "wrong-key"},
    )
    assert r.status_code == 403


def test_15a_5_mixed_auth_rejected(client):
    """Both JWT and internal key — must be denied. Confused-deputy prevention."""
    r = client.get(
        "/internal/metrics",
        headers={
            "Authorization": "Bearer some.tenant.jwt",
            "X-Internal-Key": INTERNAL_KEY,
        },
    )
    assert r.status_code == 403


def test_15a_6_tenant_routes_unaffected(client):
    """Locking internal routes must not break tenant routes."""
    r = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={
            "X-Tenant-ID": "test_tenant",
            "X-User-ID": "test_user",
        },
    )
    # 409 is correct — cancel from IDLE is a business logic rejection
    # What we're verifying: tenant route is reachable and auth works (not 401/403/500)
    assert r.status_code != 401
    assert r.status_code != 403
    assert r.status_code != 500