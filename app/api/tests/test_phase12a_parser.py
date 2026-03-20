"""
Phase 12A — Intent Parser Tests.

Four tests covering rules layer, fallback, and raw_text API path.
LLM stub is not tested — it returns None by design until Phase 12B.
"""
import pytest
from fastapi.testclient import TestClient
from app.api.main import app
from app.ai.parser import parse


# ===== Unit tests — parser directly =====

def test_12a_1_rules_yes_maps_to_confirm():
    """'yes' must map to confirm via rules layer."""
    result = parse("yes")
    assert result["intent"] == "confirm"
    assert isinstance(result["entities"], dict)


def test_12a_2_rules_cancel_maps_to_cancel():
    """'cancel that' must map to cancel via substring match."""
    result = parse("cancel that order")
    assert result["intent"] == "cancel"


def test_12a_3_fallback_unknown_text_returns_safely():
    """
    Unknown text must return safely via fallback.
    Never raises. Returns dict with intent set to raw text.
    """
    result = parse("xyzzy nonsense gibberish")
    assert isinstance(result, dict)
    assert "intent" in result
    assert "entities" in result


# ===== Integration test — raw_text path through API =====
@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

def test_12a_4_raw_text_reaches_orchestrator(client):
    """
    raw_text path must parse and reach orchestrator.
    'i want food' → start_task with domain=food → 200.
    """
    response = client.post(
        "/message",
        json={"raw_text": "i want food"},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": "parser_api_user"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "action" in data
    assert "state" in data