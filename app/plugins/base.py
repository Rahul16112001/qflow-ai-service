"""
Plugin Base — Phase 18A.

DomainPlugin Protocol and PluginResult wrapper.
Plugins propose. Engine disposes.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DomainPlugin(Protocol):
    """
    Structural interface for all domain plugins.

    Plugins sit above execution layer.
    Plugins never access repository directly.
    Plugins never mutate tenant_id.
    Plugins propose actions — engine validates and applies.
    """

    domain_name: str

    def validate_slots(self, slots: dict[str, Any]) -> tuple[bool, str]:
        """
        Validate slots before domain validation runs.

        Returns:
            (True, "") if valid
            (False, reason) if invalid
        """
        ...

    def resolve_action(self, slots: dict[str, Any]) -> "PluginResult":
        """
        Propose an action based on current slots.

        Returns:
            PluginResult — engine validates before applying
        """
        ...


@dataclass(frozen=True)
class PluginResult:
    """
    Immutable wrapper for plugin output.

    Plugins return PluginResult — never raw engine mutations.
    Engine validates before applying.
    metadata is for observability only — never affects state.
    """

    success: bool
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str = ""