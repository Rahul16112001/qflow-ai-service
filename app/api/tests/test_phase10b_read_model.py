"""
Phase 10B — Read Model API Tests.

Tests for GET /v1/context, GET /v1/execution, GET /v1/timeline.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.main import app

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def make_headers(user_id: str, tenant_id: str = "test_tenant") -> dict:
    return {"X-Tenant-ID": tenant_id, "X-User-ID": user_id}


# ===== GET /v1/context =====

def test_v1_context_fresh_user(client):
    headers = make_headers("v1_ctx_fresh")
    response = client.get("/v1/context", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["state"] == "IDLE"
    assert data["phase"] is None
    assert data["slots"] in [None, {}]
    assert data["last_execution_id"] is None


def test_v1_context_after_start_task(client):
    headers = make_headers("v1_ctx_active")
    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=headers,
    )
    response = client.get("/v1/context", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["state"] == "ACTIVE_TASK"
    assert data["slots"] is not None


def test_v1_context_tenant_isolation(client):
    headers_a = make_headers("shared_user", tenant_id="tenant_read_a")
    headers_b = make_headers("shared_user", tenant_id="tenant_read_b")

    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=headers_a,
    )

    response = client.get("/v1/context", headers=headers_b)
    assert response.status_code == 200
    assert response.json()["state"] == "IDLE"


# ===== GET /v1/execution =====

def test_v1_execution_fresh_user(client):
    headers = make_headers("v1_exec_fresh")
    response = client.get("/v1/execution", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["execution_id"] is None
    assert data["lifecycle_status"] is None
    assert data["in_progress"] is False
    assert data["attempt"] == 0


def test_v1_execution_schema_fields_present(client):
    headers = make_headers("v1_exec_fields")
    response = client.get("/v1/execution", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "execution_id" in data
    assert "lifecycle_status" in data
    assert "execution_mode" in data
    assert "attempt" in data
    assert "started_at" in data
    assert "in_progress" in data


# ===== GET /v1/timeline =====

def test_v1_timeline_fresh_user_empty(client):
    headers = make_headers("v1_timeline_fresh")
    response = client.get("/v1/timeline", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "events" in data
    assert data["events"] == []


def test_v1_timeline_after_state_transition(client):
    headers = make_headers("v1_timeline_active")
    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=headers,
    )
    response = client.get("/v1/timeline", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data["events"]) > 0
    event = data["events"][0]
    assert "event_type" in event
    assert "timestamp" in event


def test_v1_timeline_limit_respected(client):
    headers = make_headers("v1_timeline_limit")
    response = client.get("/v1/timeline?limit=1", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data["events"]) <= 1


def test_v1_timeline_limit_cap_enforced(client):
    headers = make_headers("v1_timeline_cap")
    # limit=200 exceeds MAX_LIMIT=100 — FastAPI Query constraint returns 422
    response = client.get("/v1/timeline?limit=200", headers=headers)
    assert response.status_code == 422


def test_v1_timeline_event_schema(client):
    headers = make_headers("v1_timeline_schema")
    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=headers,
    )
    response = client.get("/v1/timeline", headers=headers)
    assert response.status_code == 200
    events = response.json()["events"]
    if events:
        event = events[0]
        assert "event_type" in event
        assert "timestamp" in event
        assert event["event_type"] in (
            "STATE_TRANSITION", "LIFECYCLE_TRANSITION", "SLOT_MUTATION"
        )