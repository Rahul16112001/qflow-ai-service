"""
app/core/tools/tool_guard.py

Phase 12.6 — ToolGuard

Validates tool calls before execution.
Enforces permission levels.
Blocks dangerous operations.

Permission levels:
  ALLOWED               — AI can call freely
  REQUIRES_CONFIRMATION — AI must get user confirmation first
  SYSTEM_ONLY           — AI cannot call directly

🔒 RULES:
- Never raises
- Unknown tools → SYSTEM_ONLY
- Singleton at module level: tool_guard
"""

import logging
from app.core.tools.tool_schemas import TOOL_SCHEMA_MAP
from app.core.tools.tool_registry import tool_registry

logger = logging.getLogger("tool_guard")

# ── Permission levels ─────────────────────────────────────────────────────────

ALLOWED = "ALLOWED"
REQUIRES_CONFIRMATION = "REQUIRES_CONFIRMATION"
SYSTEM_ONLY = "SYSTEM_ONLY"

# ── Permission map ────────────────────────────────────────────────────────────

TOOL_PERMISSIONS = {
    "search_shops":           ALLOWED,
    "get_shop_details":       ALLOWED,
    "search_menu_items":      ALLOWED,
    "create_order":           REQUIRES_CONFIRMATION,
    "add_item_to_order":      REQUIRES_CONFIRMATION,
    "remove_item_from_order": REQUIRES_CONFIRMATION,
    "cancel_order":           REQUIRES_CONFIRMATION,
    "check_order_status":     ALLOWED,
    "get_delivery_eta":       ALLOWED,
}


class ToolGuard:
    """
    Validates tool calls before execution.

    Checks tool exists, permission level, and required params.
    Used by ToolExecutor before every tool call.
    """

    def get_permission(self, tool_name: str) -> str:
        """
        Return permission level for tool_name.
        Returns SYSTEM_ONLY for unknown tools.
        Never raises.
        """
        try:
            tool_name = tool_name.strip() if isinstance(tool_name, str) else tool_name
            return TOOL_PERMISSIONS.get(tool_name, SYSTEM_ONLY)
        except Exception as e:
            logger.warning(
                "tool_guard: get_permission failed tool=%s: %s", tool_name, str(e)
            )
            return SYSTEM_ONLY

    def is_allowed(self, tool_name: str) -> bool:
        """
        Return True if tool permission is ALLOWED.
        Never raises.
        """
        try:
            return self.get_permission(tool_name) == ALLOWED
        except Exception as e:
            logger.warning(
                "tool_guard: is_allowed failed tool=%s: %s", tool_name, str(e)
            )
            return False

    def requires_confirmation(self, tool_name: str) -> bool:
        """
        Return True if tool permission is REQUIRES_CONFIRMATION.
        Never raises.
        """
        try:
            return self.get_permission(tool_name) == REQUIRES_CONFIRMATION
        except Exception as e:
            logger.warning(
                "tool_guard: requires_confirmation failed tool=%s: %s", tool_name, str(e)
            )
            return False

    def validate(self, tool_name: str, params: dict | None) -> dict:

        """
        Validate a tool call before execution.

        Checks:
          1. tool_name is a non-empty string
          2. tool exists in registry
          3. permission is not SYSTEM_ONLY
          4. all required params present and non-empty

        Args:
            tool_name: Tool to validate
            params:    Parameters dict from AI call

        Returns:
            {"allowed": True, "reason": None} on success
            {"allowed": False, "reason": str} on failure

        Never raises.
        """
        try:
            # ── 1. Guard tool_name ────────────────────────────────────────────
            if not tool_name or not isinstance(tool_name, str):
                return {"allowed": False, "reason": "tool_name must be a non-empty string"}

            tool_name = tool_name.strip()

            # ── 2. Check tool exists ──────────────────────────────────────────
            if not tool_registry.is_valid_tool(tool_name):
                return {"allowed": False, "reason": f"unknown tool: {tool_name}"}

            # ── 3. Validate required params ───────────────────────────────────
            schema = tool_registry.get_schema(tool_name)
            if schema:
                required = schema.get("parameters", {}).get("required", [])
                params = params or {}
                for field in required:
                    value = params.get(field)
                    if value is None:
                        return {
                            "allowed": False,
                            "reason": f"missing required param: {field}"
                        }
                    if isinstance(value, str) and not value.strip():
                        return {
                            "allowed": False,
                            "reason": f"required param {field} must not be empty"
                        }

            # ── 4. Check permission ───────────────────────────────────────────
            permission = self.get_permission(tool_name)
            if permission == SYSTEM_ONLY:
                return {"allowed": False, "reason": f"tool {tool_name} is system-only"}        

            return {"allowed": True, "reason": None}

        except Exception as e:
            logger.warning(
                "tool_guard: validate failed tool=%s: %s", tool_name, str(e)
            )
            return {"allowed": False, "reason": f"validation error: {str(e)}"}


tool_guard = ToolGuard()