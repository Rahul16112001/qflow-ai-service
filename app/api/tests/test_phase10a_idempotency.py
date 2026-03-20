"""
Phase 10A — Idempotency Tests.

Tests idempotency layer on mutation endpoints.
Five tests covering: cache hit, mismatch, no-key, cross-tenant isolation, keyless replay.
"""

import uuid
import pytest
from fastapi.testclient import TestClient

from app.api.main import app

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def make_key() -> str:
    """Generate a unique idempotency key per test."""
    return str(uuid.uuid4())


def tenant_headers(tenant_id: str, user_id: str) -> dict:
    return {
        "X-Tenant-ID": tenant_id,
        "X-User-ID": user_id,
    }


# ===== TEST 1 — Same key + same body → cached response returned =====

def test_10a_1_same_key_same_body_returns_cached(client):
    """
    Second request with same idempotency key and same body
    must return identical response without re-executing.
    """
    key = make_key()
    headers = {
        **tenant_headers("tenant_idem", "user_idem_1"),
        "Idempotency-Key": key,
    }
    payload = {"intent": "start_task", "entities": {"domain": "food"}}

    # First request — executes
    r1 = client.post("/message", json=payload, headers=headers)
    assert r1.status_code == 200

    # Second request — must return cached response
    r2 = client.post("/message", json=payload, headers=headers)
    assert r2.status_code == 200
    assert r1.json() == r2.json(), \
        f"Cached response mismatch: {r1.json()} != {r2.json()}"

    print("✅ Same key + same body returns cached response")


# ===== TEST 2 — Same key + different body → 409 Conflict =====

def test_10a_2_same_key_different_body_returns_409(client):
    """
    Same idempotency key with different request body must return 409.
    Fingerprint mismatch — client bug, must be surfaced.
    """
    key = make_key()
    headers = {
        **tenant_headers("tenant_idem", "user_idem_2"),
        "Idempotency-Key": key,
    }

    # First request
    r1 = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=headers,
    )
    assert r1.status_code == 200

    # Second request — same key, different body
    r2 = client.post(
        "/message",
        json={"intent": "confirm", "entities": {}},
        headers=headers,
    )
    assert r2.status_code == 409
    assert "reused" in r2.json()["detail"].lower() or \
           "mismatch" in r2.json()["detail"].lower(), \
        f"Expected mismatch detail, got: {r2.json()['detail']}"

    print("✅ Same key + different body returns 409")


# ===== TEST 3 — No idempotency key → normal execution, no caching =====

def test_10a_3_no_key_executes_normally(client):
    """
    Requests without Idempotency-Key must execute normally every time.
    No caching side effects.
    """
    headers = tenant_headers("tenant_idem", "user_idem_3")
    payload = {"intent": "start_task", "entities": {"domain": "food"}}

    r1 = client.post("/message", json=payload, headers=headers)
    assert r1.status_code == 200

    # Second request without key — fresh execution, not cached
    # User is now in ACTIVE_TASK — start_task redirects to slot update
    # Second request without key — fresh execution, not cached
    # User is now in ACTIVE_TASK — start_task blocked
    r2 = client.post("/message", json=payload, headers=headers)
    assert r2.status_code == 409
    assert "active" in r2.json()["detail"].lower(), \
    f"Expected normal execution response, got {r2.status_code}"

    print("✅ No idempotency key executes normally without caching")


# ===== TEST 4 — Cross-tenant isolation =====

def test_10a_4_cross_tenant_isolation(client):
    """
    Same Idempotency-Key value used by two different tenants
    must not share cache. Tenant A cache must not bleed into Tenant B.
    """
    key = make_key()  # Same key value for both tenants
    payload = {"intent": "start_task", "entities": {"domain": "food"}}

    headers_a = {
        **tenant_headers("tenant_alpha", "shared_user"),
        "Idempotency-Key": key,
    }
    headers_b = {
        **tenant_headers("tenant_beta", "shared_user"),
        "Idempotency-Key": key,
    }

    # Tenant A executes
    r_a1 = client.post("/message", json=payload, headers=headers_a)
    assert r_a1.status_code == 200

    # Tenant B with same key — must execute independently, not hit tenant A cache
    r_b1 = client.post("/message", json=payload, headers=headers_b)
    assert r_b1.status_code == 200

    # Tenant B second request — must hit its own cache
    r_b2 = client.post("/message", json=payload, headers=headers_b)
    assert r_b2.status_code == 200
    assert r_b1.json() == r_b2.json(), \
        "Tenant B second request must return Tenant B cached response"

    print("✅ Cross-tenant idempotency isolation confirmed")


# ===== TEST 5 — Keyless requests replay independently =====

def test_10a_5_keyless_requests_are_independent(client):
    """
    Two identical requests without Idempotency-Key are treated
    as independent executions — no shared cache state.
    """
    headers = tenant_headers("tenant_idem", "user_idem_5")

    # Start task
    r1 = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=headers,
    )
    assert r1.status_code == 200
    assert r1.json()["state"] == "ACTIVE_TASK"

    # Cancel back to IDLE
    client.post(
        "/message",
        json={"intent": "cancel", "entities": {}},
        headers=headers,
    )

    # Start task again — executes fresh, not cached
    r2 = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=headers,
    )
    assert r2.status_code == 200
    assert r2.json()["state"] == "ACTIVE_TASK"

    print("✅ Keyless requests execute independently with no cache interference")
