"""
Plugin Guardrails — Phase 18C.

Validates plugin output before engine applies it.
Plugin cannot bypass tenant isolation.
Plugin cannot inject forbidden fields.
Plugin cannot produce invalid state transitions.

Called by orchestrator after every plugin hook.
Never raises — returns structured validation result.
"""

from __future__ import annotations
import logging
from dataclasses import dataclass
from app.plugins.base import PluginResult

logger = logging.getLogger("plugins.guardrails")

# Fields plugins must never inject into metadata
FORBIDDEN_METADATA_FIELDS = {
    "tenant_id",
    "user_id",
    "state",
    "phase",
    "execution_id",
    "storage_key",
}


@dataclass(frozen=True)
class GuardrailResult:
    passed: bool
    violation: str = ""


def validate_plugin_result(
    plugin_result: PluginResult,
    tenant_id: str,
) -> GuardrailResult:
    """
    Validate plugin output before engine applies it.

    Never raises. Returns GuardrailResult with passed=False on any violation.
    """
    try:
        # Check 1 — correct type
        if not isinstance(plugin_result, PluginResult):
            return GuardrailResult(
                passed=False,
                violation=f"Plugin must return PluginResult, got {type(plugin_result).__name__}"
            )

        # Check 2 — metadata must be a dict (no silent coercion)
        metadata = plugin_result.metadata
        if not isinstance(metadata, dict):
            return GuardrailResult(
                passed=False,
                violation=f"Plugin metadata must be dict, got {type(metadata).__name__}"
            )

        # Check 3 — forbidden fields (covers tenant_id, user_id, state, phase, etc.)
        for field in FORBIDDEN_METADATA_FIELDS:
            if field in metadata:
                logger.warning(
                    "guardrail.forbidden_field",
                    extra={"field": field, "tenant_id": tenant_id}
                )
                return GuardrailResult(
                    passed=False,
                    violation=f"Plugin metadata contains forbidden field: '{field}'"
                )

        return GuardrailResult(passed=True)

    except Exception as e:
        logger.error(
            "guardrail.validation_error",
            extra={"error": str(e), "tenant_id": tenant_id}
        )
        return GuardrailResult(
            passed=False,
            violation=f"Guardrail validation error: {str(e)}"
        )