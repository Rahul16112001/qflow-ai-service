"""
Phase 18A — Plugin Registry Tests.
Invariant: Plugin system validates at registration, degrades gracefully at runtime.
"""

import pytest
from app.plugins.base import DomainPlugin, PluginResult
from app.plugins.registry import SystemPluginRegistry


class ValidPlugin:
    domain_name = "test_domain"

    def validate_slots(self, slots):
        return True, ""

    def resolve_action(self, slots):
        return PluginResult(success=True, metadata={"plugin": "test"})


class MissingValidateSlots:
    domain_name = "bad_domain"

    def resolve_action(self, slots):
        return PluginResult(success=True)


class MissingResolveAction:
    domain_name = "bad_domain"

    def validate_slots(self, slots):
        return True, ""


class EmptyDomainName:
    domain_name = ""

    def validate_slots(self, slots):
        return True, ""

    def resolve_action(self, slots):
        return PluginResult(success=True)


@pytest.fixture
def registry():
    """Fresh registry per test — no shared state."""
    return SystemPluginRegistry()


def test_18a_1_valid_plugin_registers(registry):
    """Valid plugin must register without error."""
    registry.register(ValidPlugin())
    assert registry.is_registered("test_domain")


def test_18a_2_plugin_retrievable_after_registration(registry):
    """Registered plugin must be retrievable by domain name."""
    plugin = ValidPlugin()
    registry.register(plugin)
    result = registry.get_plugin("test_domain")
    assert result is not None
    assert result.domain_name == "test_domain"


def test_18a_3_missing_validate_slots_raises(registry):
    """Plugin without validate_slots must be rejected at registration."""
    with pytest.raises(ValueError, match="validate_slots"):
        registry.register(MissingValidateSlots())


def test_18a_4_missing_resolve_action_raises(registry):
    """Plugin without resolve_action must be rejected at registration."""
    with pytest.raises(ValueError, match="resolve_action"):
        registry.register(MissingResolveAction())


def test_18a_5_empty_domain_name_raises(registry):
    """Plugin with empty domain_name must be rejected."""
    with pytest.raises(ValueError, match="domain_name"):
        registry.register(EmptyDomainName())


def test_18a_6_unknown_domain_returns_none(registry):
    """get_plugin for unregistered domain must return None."""
    result = registry.get_plugin("nonexistent")
    assert result is None


def test_18a_7_list_plugins_returns_registered_names(registry):
    """list_plugins must return all registered domain names."""
    registry.register(ValidPlugin())
    assert "test_domain" in registry.list_plugins()


def test_18a_8_reset_clears_all_plugins(registry):
    """reset() must clear all registered plugins."""
    registry.register(ValidPlugin())
    registry.reset()
    assert not registry.is_registered("test_domain")
    assert registry.list_plugins() == []


def test_18a_9_plugin_result_is_immutable():
    """PluginResult must be immutable — frozen dataclass."""
    result = PluginResult(success=True, metadata={"key": "val"})
    with pytest.raises((AttributeError, TypeError)):
        result.success = False


def test_18a_10_runtime_checkable_protocol():
    """DomainPlugin Protocol must be runtime-checkable."""
    plugin = ValidPlugin()
    assert isinstance(plugin, DomainPlugin)