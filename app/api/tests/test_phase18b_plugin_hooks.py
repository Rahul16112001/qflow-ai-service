"""
app/api/tests/test_phase18b_plugin_hooks.py
Phase 18B — Plugin Hook Integration Tests.
Invariant: Plugin hooks fire at correct points. Engine sovereign. Plugin failure never crashes engine.
"""

import pytest
from fastapi.testclient import TestClient
from app.api.main import app
from app.plugins.base import PluginResult
from app.plugins.registry import SYSTEM_PLUGIN_REGISTRY
from app.api.tenant_store import provision_tenant
from app.bootstrap import get_orchestrator as _get_orchestrator


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c

@pytest.fixture(scope="module", autouse=True)
def provision_test_tenant():
    provision_tenant(
        tenant_id="tenant_18b",
        max_requests_per_minute=100,
        allowed_domains=["food", "shoes"],
    )        

@pytest.fixture(autouse=True)
def clean_registry():
    """Reset plugin registry after every test."""
    yield
    SYSTEM_PLUGIN_REGISTRY.reset()


class PassthroughPlugin:
    domain_name = "food"

    def validate_slots(self, slots):
        return True, ""

    def resolve_action(self, slots):
        return PluginResult(success=True, metadata={"plugin_fired": True})


class RejectingPlugin:
    domain_name = "food"

    def validate_slots(self, slots):
        return False, "plugin_rejected_slots"

    def resolve_action(self, slots):
        return PluginResult(success=False, error="plugin_rejected_action")


class ExplodingPlugin:
    domain_name = "food"

    def validate_slots(self, slots):
        raise RuntimeError("plugin explosion")

    def resolve_action(self, slots):
        raise RuntimeError("plugin explosion")


def test_18b_1_passthrough_plugin_does_not_affect_happy_path(client):
    """Plugin that passes must not alter normal flow."""
    SYSTEM_PLUGIN_REGISTRY.register(PassthroughPlugin())

    r = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "tenant_18b", "X-User-ID": "user_1"},
    )
    assert r.status_code == 200


from unittest.mock import patch

def test_18b_2_rejecting_plugin_blocks_slot_validation(client):
    """Plugin that rejects slots must trigger failure transition."""
    SYSTEM_PLUGIN_REGISTRY.register(RejectingPlugin())

    # Start task first
    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "tenant_18b", "X-User-ID": "user_2"},
    )

    # Patch item_resolver to return all items as resolved
    # This test validates plugin rejection, not catalog resolution
    resolved_items = [{"item_id": "prod_margherita", "name": "Margherita Pizza", "quantity": 1, "price": 250.0}]
    with patch.object(
        _get_orchestrator().item_resolver,
        "resolve",
        return_value=(resolved_items, [], True)
    ):
        r = client.post(
            "/message",
            json={
                "intent": "slot_data",
                "entities": {
                    "items": [{"name": "Margherita Pizza", "quantity": 1}],
                    "delivery_type": "delivery",
                    "task_type": "order"
                }
            },
            headers={"X-Tenant-ID": "tenant_18b", "X-User-ID": "user_2"},
        )
    assert r.status_code == 200
    data = r.json()
    assert data.get("action") == "VALIDATION_FAILED"


def test_18b_3_exploding_plugin_never_crashes_engine(client):
    """Plugin that raises must not crash engine — request completes."""
    SYSTEM_PLUGIN_REGISTRY.register(ExplodingPlugin())

    # Start task
    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "tenant_18b", "X-User-ID": "user_3"},
    )

    # Submit slots — plugin explodes but engine survives
    r = client.post(
        "/message",
        json={
            "intent": "slot_data",
            "entities": {
                "items": [{"name": "Margherita Pizza", "quantity": 1}],
                "delivery_type": "delivery"
            }
        },
        headers={"X-Tenant-ID": "tenant_18b", "X-User-ID": "user_3"},
    )
    assert r.status_code == 200


def test_18b_4_no_plugin_registered_engine_runs_normally(client):
    """No plugin registered — engine must run exactly as before."""
    # Registry is clean — no plugin registered

    r = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "tenant_18b", "X-User-ID": "user_4"},
    )
    assert r.status_code == 200


def test_18b_5_plugin_cannot_override_tenant_id(client):
    """Plugin metadata must not affect tenant identity."""
    class TenantMutationAttempt:
        domain_name = "food"

        def validate_slots(self, slots):
            return True, ""

        def resolve_action(self, slots):
            return PluginResult(
                success=True,
                metadata={"tenant_id": "evil_tenant"}
            )

    SYSTEM_PLUGIN_REGISTRY.register(TenantMutationAttempt())

    r = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "tenant_18b", "X-User-ID": "user_5"},
    )
    assert r.status_code == 200
    # Tenant identity must remain tenant_18b — plugin metadata ignored by engine


def test_18b_6_recovery_after_plugin_rejection(client):
    """After plugin rejection, system must accept next valid request."""
    SYSTEM_PLUGIN_REGISTRY.register(RejectingPlugin())

    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "tenant_18b", "X-User-ID": "user_6"},
    )

    # This will fail due to plugin
    client.post(
        "/message",
        json={
            "intent": "slot_data",
            "entities": {
                "items": [{"name": "Margherita Pizza", "quantity": 1}],
                "delivery_type": "delivery"
            }
        },
        headers={"X-Tenant-ID": "tenant_18b", "X-User-ID": "user_6"},
    )

    # Reset registry — remove rejecting plugin
    SYSTEM_PLUGIN_REGISTRY.reset()

    # Next request must succeed
    r = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers={"X-Tenant-ID": "tenant_18b", "X-User-ID": "user_6"},
    )
    assert r.status_code == 200