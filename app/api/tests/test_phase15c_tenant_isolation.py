"""
Phase 15C — Architectural Tenant Isolation Tests.
Invariant: No query returns data without tenant scoping.
Cross-tenant data access must be architecturally impossible.
"""

import pytest
from fastapi.testclient import TestClient
from app.api.main import app
from app.core.context.context_provider import context_repository
from app.core.identity.user_identity import UserIdentity


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_15c_1_tenant_a_cannot_read_tenant_b_context(client):
    """Tenant A data must not be visible to Tenant B."""
    # Write data as tenant_a
    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "tenant_a", "X-User-ID": "iso_user_1"},
    )

    # Read as tenant_b with same user_id
    r = client.get(
        "/context",
        headers={"X-Tenant-ID": "tenant_b", "X-User-ID": "iso_user_1"},
    )
    assert r.status_code == 200
    data = r.json()
    # tenant_b must have clean IDLE context — not tenant_a's COLLECTING_SLOT
    assert data["state"] == "IDLE"
    assert data["slots"] is None


def test_15c_2_same_user_different_tenants_isolated(client):
    """Same user_id under different tenants must have isolated contexts."""
    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "tenant_a", "X-User-ID": "shared_user"},
    )
    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "shoes"}},
        headers={"X-Tenant-ID": "tenant_b", "X-User-ID": "shared_user"},
    )

    r_a = client.get(
        "/context",
        headers={"X-Tenant-ID": "tenant_a", "X-User-ID": "shared_user"},
    )
    r_b = client.get(
        "/context",
        headers={"X-Tenant-ID": "tenant_b", "X-User-ID": "shared_user"},
    )

    assert r_a.status_code == 200
    assert r_b.status_code == 200
    # Contexts must differ — different domains were started
    assert r_a.json() != r_b.json()
    assert r_a.json()["slots"]["domain"] == "food"
    assert r_b.json()["slots"]["domain"] == "shoes"


def test_15c_3_tenant_id_from_body_ignored(client):
    """tenant_id in request body must never override middleware identity.
    API rejects unknown fields — body injection is structurally impossible."""
    r = client.post(
        "/message",
        json={
            "intent": "cancel",
            "entities": None,
            "tenant_id": "tenant_evil",
        },
        headers={"X-Tenant-ID": "tenant_a", "X-User-ID": "iso_user_2"},
    )
    # 422 proves the model rejects unknown fields — tenant override structurally impossible
    assert r.status_code == 422


def test_15c_4_repository_rejects_empty_tenant_id():
    """Empty tenant_id must never reach repository layer."""
    from app.core.identity.user_identity import UserIdentity
    bad_identity = UserIdentity(tenant_id="", user_id="some_user")
    with pytest.raises(AssertionError):
        context_repository._identity_to_key(bad_identity)


def test_15c_5_repository_rejects_empty_user_id():
    """Empty user_id must never reach repository layer."""
    bad_identity = UserIdentity(tenant_id="tenant_a", user_id="")
    with pytest.raises(AssertionError):
        context_repository._identity_to_key(bad_identity)