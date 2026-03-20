"""
Phase 18D — Plugin Observability Tests.
Invariant: Every plugin execution emits structured log with required fields.
"""

import logging
import pytest
from fastapi.testclient import TestClient
from app.api.main import app
from app.plugins.base import PluginResult
from app.plugins.registry import SYSTEM_PLUGIN_REGISTRY
from app.api.tenant_store import provision_tenant


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture(scope="module", autouse=True)
def provision_test_tenant():
    provision_tenant(
        tenant_id="tenant_18d",
        max_requests_per_minute=100,
        allowed_domains=["food", "shoes"],
    )


@pytest.fixture(autouse=True)
def clean_registry():
    yield
    SYSTEM_PLUGIN_REGISTRY.reset()


class ObservablePlugin:
    domain_name = "food"

    def validate_slots(self, slots):
        return True, ""

    def resolve_action(self, slots):
        return PluginResult(success=True, metadata={"plugin_fired": True})


class FailingPlugin:
    domain_name = "food"

    def validate_slots(self, slots):
        return False, "slot_rejected"

    def resolve_action(self, slots):
        return PluginResult(success=False, error="action_rejected")


def test_18d_1_validate_slots_emits_plugin_executed_log(client, caplog):
    """validate_slots hook must emit plugin.executed log."""
    SYSTEM_PLUGIN_REGISTRY.register(ObservablePlugin())

    with caplog.at_level(logging.INFO, logger="orchestrator"):
        client.post(
            "/message",
            json={"intent": "start_task", "entities": {"domain": "food"}},
            headers={"X-Tenant-ID": "tenant_18d", "X-User-ID": "user_1"},
        )
        client.post(
            "/message",
            json={
                "intent": "slot_data",
                "entities": {
                    "items": [{"name": "Margherita Pizza", "quantity": 1}],
                    "delivery_type": "delivery",
                    "task_type": "order",
                }
            },
            headers={"X-Tenant-ID": "tenant_18d", "X-User-ID": "user_1"},
        )

    plugin_logs = [
        r for r in caplog.records
        if r.name == "orchestrator" and r.getMessage() == "plugin.executed"
    ]
    assert len(plugin_logs) >= 1
    record = plugin_logs[0]
    assert hasattr(record, "plugin_name")
    assert hasattr(record, "domain")
    assert hasattr(record, "hook")
    assert hasattr(record, "duration_ms")
    assert hasattr(record, "success")
    assert record.domain == "food"
    assert record.hook == "validate_slots"
    assert record.duration_ms >= 0


def test_18d_2_resolve_action_emits_plugin_executed_log(client, caplog):
    """resolve_action hook must emit plugin.executed log."""
    SYSTEM_PLUGIN_REGISTRY.register(ObservablePlugin())

    client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "tenant_18d", "X-User-ID": "user_2"},
    )
    client.post(
        "/message",
        json={
            "intent": "slot_data",
            "entities": {
                "items": [{"name": "Margherita Pizza", "quantity": 1}],
                "delivery_type": "delivery",
                "task_type": "order",
            }
        },
        headers={"X-Tenant-ID": "tenant_18d", "X-User-ID": "user_2"},
    )

    with caplog.at_level(logging.INFO, logger="orchestrator"):
        client.post(
            "/message",
            json={"intent": "confirm", "entities": None},
            headers={"X-Tenant-ID": "tenant_18d", "X-User-ID": "user_2"},
        )

    plugin_logs = [
        r for r in caplog.records
        if r.name == "orchestrator" and r.getMessage() == "plugin.executed"
    ]
    assert len(plugin_logs) >= 1
    resolve_logs = [r for r in plugin_logs if r.hook == "resolve_action"]
    assert len(resolve_logs) >= 1
    assert resolve_logs[0].domain == "food"
    assert resolve_logs[0].duration_ms >= 0


def test_18d_3_plugin_name_captured_in_log(client, caplog):
    """plugin_name must be class name of plugin instance."""
    SYSTEM_PLUGIN_REGISTRY.register(ObservablePlugin())

    with caplog.at_level(logging.INFO, logger="orchestrator"):
        client.post(
            "/message",
            json={"intent": "start_task", "entities": {"domain": "food"}},
            headers={"X-Tenant-ID": "tenant_18d", "X-User-ID": "user_3"},
        )
        client.post(
            "/message",
            json={
                "intent": "slot_data",
                "entities": {
                    "items": [{"name": "Margherita Pizza", "quantity": 1}],
                    "delivery_type": "delivery",
                    "task_type": "order",
                }
            },
            headers={"X-Tenant-ID": "tenant_18d", "X-User-ID": "user_3"},
        )

    plugin_logs = [
        r for r in caplog.records
        if r.name == "orchestrator" and r.getMessage() == "plugin.executed"
    ]
    assert len(plugin_logs) >= 1
    assert plugin_logs[0].plugin_name == "ObservablePlugin"


def test_18d_4_failed_plugin_still_emits_log(client, caplog):
    """Failed plugin execution must still emit plugin.executed log with success=False."""
    SYSTEM_PLUGIN_REGISTRY.register(FailingPlugin())

    with caplog.at_level(logging.INFO, logger="orchestrator"):
        client.post(
            "/message",
            json={"intent": "start_task", "entities": {"domain": "food"}},
            headers={"X-Tenant-ID": "tenant_18d", "X-User-ID": "user_4"},
        )
        client.post(
            "/message",
            json={
                "intent": "slot_data",
                "entities": {
                    "items": [{"name": "Margherita Pizza", "quantity": 1}],
                    "delivery_type": "delivery",
                    "task_type": "order",
                }
            },
            headers={"X-Tenant-ID": "tenant_18d", "X-User-ID": "user_4"},
        )

    plugin_logs = [
        r for r in caplog.records
        if r.name == "orchestrator" and r.getMessage() == "plugin.executed"
    ]
    assert len(plugin_logs) >= 1
    assert plugin_logs[0].success is False


def test_18d_5_no_plugin_no_log_emitted(client, caplog):
    """No plugin registered — no plugin.executed log must appear."""
    with caplog.at_level(logging.INFO, logger="orchestrator"):
        client.post(
            "/message",
            json={"intent": "start_task", "entities": {"domain": "food"}},
            headers={"X-Tenant-ID": "tenant_18d", "X-User-ID": "user_5"},
        )

    plugin_logs = [
        r for r in caplog.records
        if r.name == "orchestrator" and r.getMessage() == "plugin.executed"
    ]
    assert len(plugin_logs) == 0