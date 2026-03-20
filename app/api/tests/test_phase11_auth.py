"""
Phase 11 — JWT Auth Tests.

Six tests covering auth layer behavior.
Uses PyJWT to generate tokens directly — no mocking.
"""

import time
import jwt
import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.api.auth import JWT_SECRET, JWT_ALGORITHM

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def make_token(tenant_id: str, user_id: str, exp_offset: int = 3600) -> str:
    """Generate a valid JWT with given claims and expiry offset in seconds."""
    payload = {
        "tenant_id": tenant_id,
        "user_id": user_id,
        "exp": int(time.time()) + exp_offset,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ===== TEST 1 — Valid JWT returns 200 =====

def test_11_1_valid_jwt_returns_200(client):
    """Valid JWT with correct claims must authenticate and reach orchestrator."""
    token = make_token("jwt_tenant", "jwt_user_1")
    response = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers=auth_headers(token),
    )
    # cancel from IDLE returns 409 — but auth passed (not 401)
    assert response.status_code != 401


# ===== TEST 2 — Expired token returns 401 =====

def test_11_2_expired_token_returns_401(client):
    """Expired JWT must be rejected with 401."""
    token = make_token("jwt_tenant", "jwt_user_2", exp_offset=-1)
    response = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers=auth_headers(token),
    )
    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()


# ===== TEST 3 — Invalid signature returns 401 =====

def test_11_3_invalid_signature_returns_401(client):
    """Token signed with wrong secret must be rejected with 401."""
    payload = {
        "tenant_id": "jwt_tenant",
        "user_id": "jwt_user_3",
        "exp": int(time.time()) + 3600,
    }
    token = jwt.encode(payload, "wrong-secret-key-must-be-32-bytes!!", algorithm=JWT_ALGORITHM)
    response = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers=auth_headers(token),
    )
    assert response.status_code == 401
    assert "invalid" in response.json()["detail"].lower()


# ===== TEST 4 — Missing tenant_id claim returns 401 =====

def test_11_4_missing_tenant_id_claim_returns_401(client):
    """JWT missing tenant_id claim must be rejected with 401."""
    payload = {
        "user_id": "jwt_user_4",
        "exp": int(time.time()) + 3600,
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    response = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers=auth_headers(token),
    )
    assert response.status_code == 401
    assert "claims" in response.json()["detail"].lower()


# ===== TEST 5 — Header fallback (no JWT) returns 200 =====

def test_11_5_header_fallback_returns_200(client):
    """Header-only identity must still work — internal/test fallback preserved."""
    response = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-Tenant-ID": "fallback_tenant", "X-User-ID": "fallback_user"},
    )
    # cancel from IDLE returns 409 — but auth passed (not 401)
    assert response.status_code != 401


# ===== TEST 6 — Header/JWT mismatch returns 401 =====

def test_11_6_header_jwt_mismatch_returns_401(client):
    """JWT identity must match headers if both provided — mismatch returns 401."""
    token = make_token("jwt_tenant", "jwt_user_6")
    response = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={
            **auth_headers(token),
            "X-Tenant-ID": "different_tenant",
            "X-User-ID": "jwt_user_6",
        },
    )
    assert response.status_code == 401
    assert "mismatch" in response.json()["detail"].lower()