"""
Phase 10D — Input Validation & Sanitization Tests.

Six tests covering boundary enforcement at API layer.
Validators fire before rate limiter, idempotency, and orchestrator.
"""
import pytest
from fastapi.testclient import TestClient
from app.api.main import app

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

HEADERS = {"X-Tenant-ID": "test_tenant", "X-User-ID": "validation_user"}


def test_10d_1_empty_intent_returns_422(client):
    """Empty intent must be rejected before reaching orchestrator."""
    response = client.post(
        "/message",
        json={"intent": "   ", "entities": None},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_10d_2_intent_too_long_returns_422(client):
    """Intent exceeding 100 characters must be rejected."""
    response = client.post(
        "/message",
        json={"intent": "a" * 101, "entities": None},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_10d_3_nested_dict_in_entities_returns_422(client):
    """Nested dicts in entities must be rejected."""
    response = client.post(
        "/message",
        json={
            "intent": "start_task",
            "entities": {"domain": {"nested": "value"}},
        },
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_10d_4_too_many_entity_keys_returns_422(client):
    """More than 20 entity keys must be rejected."""
    entities = {f"key_{i}": f"value_{i}" for i in range(21)}
    response = client.post(
        "/message",
        json={"intent": "start_task", "entities": entities},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_10d_5_results_too_long_returns_422(client):
    """Results list exceeding 20 items must be rejected."""
    results = [{"domain": "food", "success": True}] * 21
    response = client.post(
        "/execution/result",
        json={
            "overall_success": True,
            "partial_success": False,
            "results": results,
        },
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_10d_6_valid_request_passes_through(client):
    """Valid request must pass validation and reach orchestrator."""
    response = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "validation_valid_user"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "action" in data
    assert "state" in data


def test_10d_7_entity_string_values_stripped(client):
    """String entity values must be stripped of whitespace at boundary."""
    response = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "  food  "}},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "validation_strip_user"},
    )
    # Request reaches orchestrator with stripped value — food domain is valid
    assert response.status_code == 200


def test_10d_8_unknown_fields_rejected(client):
    """Unknown fields must be rejected by extra=forbid."""
    response = client.post(
        "/message",
        json={"intent": "start_task", "entities": None, "unknown_field": "bad"},
        headers=HEADERS,
    )
    assert response.status_code == 422