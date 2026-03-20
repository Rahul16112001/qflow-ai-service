"""
System Plugin Registry — Phase 18A.

Global registry for all domain plugins.
Named SYSTEM_PLUGIN_REGISTRY to signal scope explicitly.
Future per-tenant registries will compose with this one.

Mirrors DomainRegistry pattern exactly.
Fails loud at registration — never at request time.
"""

from __future__ import annotations
import logging
from typing import Any
from app.plugins.base import DomainPlugin

logger = logging.getLogger("plugins")


class SystemPluginRegistry:
    """
    Central registry for domain plugins.

    🔒 RULES:
    - No direct plugin instantiation elsewhere
    - All plugin lookups go through registry
    - Missing plugin → None (graceful degradation)
    - Validation at register() time — never at request time
    - Plugin cannot bypass tenant isolation
    - Plugin cannot access repository directly
    """

    def __init__(self) -> None:
        self._plugins: dict[str, DomainPlugin] = {}
        self._frozen: bool = False

    def register(self, plugin: DomainPlugin) -> None:
        """
        Register a domain plugin.

        Validates plugin interface at startup.
        Fails loud — never silently.

        Args:
            plugin: Instance implementing DomainPlugin Protocol
        """
        if self._frozen:
            raise RuntimeError("Plugin registry is frozen")

        if not isinstance(plugin.domain_name, str) or not plugin.domain_name.strip():
            raise ValueError(
                f"Plugin must have non-empty string domain_name, "
                f"got: {plugin.domain_name!r}"
            )

        if not callable(getattr(plugin, "validate_slots", None)):
            raise ValueError(
                f"Plugin '{plugin.domain_name}' must implement validate_slots()"
            )

        if not callable(getattr(plugin, "resolve_action", None)):
            raise ValueError(
                f"Plugin '{plugin.domain_name}' must implement resolve_action()"
            )

        if plugin.domain_name in self._plugins:
            raise ValueError(
                f"Plugin already registered for domain '{plugin.domain_name}'"
            )

        self._plugins[plugin.domain_name] = plugin
        logger.info(
            "plugin.registered",
            extra={"domain": plugin.domain_name},
        )

    def get_plugin(self, domain_name: str) -> DomainPlugin | None:
        """
        Get plugin for domain.

        Returns None if no plugin registered — graceful degradation.
        Core engine continues without plugin.

        Args:
            domain_name: Domain name

        Returns:
            Plugin instance or None
        """
        return self._plugins.get(domain_name)

    def list_plugins(self) -> list[str]:
        """List all registered plugin domain names."""
        return list(self._plugins.keys())

    def is_registered(self, domain_name: str) -> bool:
        """Check if plugin registered for domain."""
        return domain_name in self._plugins

    def freeze(self) -> None:
        """Lock registry after startup. No registrations permitted after this point."""
        self._frozen = True

    def reset(self) -> None:
        """
        Clear all registered plugins.

        🔒 TEST ONLY — never call in production.
        """
        self._plugins.clear()
        self._frozen = False


# Global registry instance
SYSTEM_PLUGIN_REGISTRY = SystemPluginRegistry()