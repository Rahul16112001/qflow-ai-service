"""
Phase 11B — Tenant Provisioning & Quota Management Tests.

Four tests covering tenant enforcement at API boundary.
"""

import pytest
from fastapi.testclient import TestClient
from app.api.main import app
from app.api.tenant_store import provision_tenant, reset_tenants

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def make_headers(tenant_id: str, user_id: str) -> dict:
    return {"X-Tenant-ID": tenant_id, "X-User-ID": user_id}


# ===== TEST 1 — Unknown tenant returns 403 =====

def test_11b_1_unknown_tenant_returns_403(client):
    """Tenant not in registry must be rejected with 403."""
    response = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers=make_headers("unknown_tenant_xyz", "some_user"),
    )
    assert response.status_code == 403
    assert "provisioned" in response.json()["detail"].lower()


# ===== TEST 2 — Inactive tenant returns 403 =====

def test_11b_2_inactive_tenant_returns_403(client):
    """Suspended tenant must be rejected with 403."""
    from sqlalchemy import text
    from app.db.engine import get_engine
    from app.api.tenant_store import _cache

    # Provision then deactivate
    provision_tenant("suspended_tenant", max_requests_per_minute=30, allowed_domains=["food"])

    # Directly deactivate in DB
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE tenants SET is_active = 0 WHERE tenant_id = :tid"),
            {"tid": "suspended_tenant"}
        )
    # Clear cache so deactivation is visible
    _cache.pop("suspended_tenant", None)

    response = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers=make_headers("suspended_tenant", "some_user"),
    )
    assert response.status_code == 403
    assert "suspended" in response.json()["detail"].lower()


# ===== TEST 3 — Domain not in allowed list returns 403 =====

def test_11b_3_domain_not_allowed_returns_403(client):
    """start_task with domain not in tenant's allowed_domains must return 403."""
    provision_tenant("restricted_tenant", max_requests_per_minute=30, allowed_domains=["shoes"])

    response = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=make_headers("restricted_tenant", "some_user"),
    )
    assert response.status_code == 403
    assert "domain" in response.json()["detail"].lower()


# ===== TEST 4 — Valid tenant + allowed domain passes through =====

def test_11b_4_valid_tenant_allowed_domain_passes(client):
    """Valid provisioned tenant with allowed domain must reach orchestrator."""
    provision_tenant("valid_tenant_11b", max_requests_per_minute=30, allowed_domains=["food", "shoes"])

    response = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=make_headers("valid_tenant_11b", "some_user"),
    )
    assert response.status_code == 200
    data = response.json()
    assert "action" in data
    assert "state" in data