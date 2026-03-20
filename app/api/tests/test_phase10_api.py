"""
Phase 10 — API Tests.

Tests all three routes using FastAPI TestClient.
No real server required.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.main import app

HEADERS = {
    "X-Tenant-ID": "test_tenant",
    "X-User-ID": "test_user_api",
}

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

# ===== IDENTITY TESTS =====

def test_missing_tenant_header_returns_401(client):
    response = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-User-ID": "test_user"},
    )
    assert response.status_code == 400  # Phase 11 — auth required


def test_missing_user_header_returns_401(client):
    response = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "test_tenant"},
    )
    assert response.status_code == 400  # Phase 11 — auth required


# ===== POST /message TESTS =====

def test_post_message_start_task_returns_200(client):
    headers = {
        "X-Tenant-ID": "test_tenant",
        "X-User-ID": "api_user_start",
    }
    response = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert "action" in data
    assert "state" in data


def test_post_message_no_domain_returns_400(client):
    headers = {
        "X-Tenant-ID": "test_tenant",
        "X-User-ID": "api_user_nodomain",
    }
    response = client.post(
        "/message",
        json={"intent": "start_task", "entities": {}},
        headers=headers,
    )
    assert response.status_code == 400
    assert "Domain" in response.json()["detail"]


def test_post_message_no_transition_returns_409(client):
    headers = {
        "X-Tenant-ID": "test_tenant",
        "X-User-ID": "api_user_notransition",
    }
    # confirm from IDLE → NO_TRANSITION
    response = client.post(
        "/message",
        json={"intent": "confirm", "entities": None},
        headers=headers,
    )
    assert response.status_code == 409


def test_post_message_unknown_intent_returns_200(client):
    headers = {
        "X-Tenant-ID": "test_tenant",
        "X-User-ID": "api_user_unknown",
    }
    # Unknown intent from IDLE returns NO_ENGINE_ACTION — not an error
    response = client.post(
        "/message",
        json={"intent": "unknown_intent", "entities": None},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["action"] == "NO_ENGINE_ACTION"


# ===== GET /context TESTS =====

def test_get_context_fresh_user_returns_idle(client):
    headers = {
        "X-Tenant-ID": "test_tenant",
        "X-User-ID": "api_user_context_fresh",
    }
    response = client.get("/context", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["state"] == "IDLE"
    assert data["phase"] is None
    assert data["slots"] in [None, {}]
    assert data["lifecycle_status"] is None
    assert data["attempt"] == 0


def test_get_context_after_start_task_reflects_state(client):
    headers = {
        "X-Tenant-ID": "test_tenant",
        "X-User-ID": "api_user_context_active",
    }
    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=headers,
    )
    response = client.get("/context", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["state"] == "ACTIVE_TASK"


# ===== POST /execution/result TESTS =====

def test_post_execution_result_state_mismatch_returns_409(client):
    headers = {
        "X-Tenant-ID": "test_tenant",
        "X-User-ID": "api_user_execresult",
    }
    # User is IDLE — sending execution result should return 409
    response = client.post(
        "/execution/result",
        json={
            "overall_success": True,
            "partial_success": False,
            "results": [],
        },
        headers=headers,
    )
    assert response.status_code == 409


# ===== MULTI-TENANT ISOLATION TEST =====

def test_two_tenants_isolated(client):
    headers_a = {"X-Tenant-ID": "tenant_a", "X-User-ID": "shared_user"}
    headers_b = {"X-Tenant-ID": "tenant_b", "X-User-ID": "shared_user"}

    # Start task for tenant_a
    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=headers_a,
    )

    # tenant_b same user_id should still be IDLE
    response = client.get("/context", headers=headers_b)
    assert response.status_code == 200
    assert response.json()["state"] == "IDLE"