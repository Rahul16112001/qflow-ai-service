"""
app/core/guardrails/tool_call_validator.py

Phase 12.9 — Tool Call Validator

Validates structure and parameters of LLM tool call.
Pure function — no class, no side effects.

Uses tool_registry and tool_guard singletons at module level.

Export:
  validate_tool_call(tool_name, params) → dict
  {"valid": True,  "reason": None}
  {"valid": False, "reason": str}
"""

import logging
from app.core.tools.tool_registry import tool_registry
from app.core.tools.tool_guard import tool_guard, SYSTEM_ONLY

logger = logging.getLogger("tool_call_validator")

# Schema type to Python type mapping
_TYPE_MAP = {
    "string":  str,
    "integer": int,
    "number":  (int, float),
    "array":   list,
    "object":  dict,
    "boolean": bool,
}


def validate_tool_call(tool_name: str, params: dict) -> dict:
    """
    Validate structure and parameters of an LLM tool call.

    Checks in order:
      1. tool_name is non-empty string
      2. tool exists in tool_registry
      3. tool is not SYSTEM_ONLY
      4. params is a dict
      5. all required params present
      6. param types match schema where checkable

    Args:
        tool_name: Tool name from LLM output
        params:    Params dict from LLM output

    Returns:
        {"valid": True,  "reason": None}
        {"valid": False, "reason": str}

    Never raises.
    """
    try:
        # ── 1. tool_name guard ────────────────────────────────────────────────
        if not tool_name or not isinstance(tool_name, str):
            return {"valid": False, "reason": "tool_name must be a non-empty string"}

        tool_name = tool_name.strip()
        if not tool_name:
            return {"valid": False, "reason": "tool_name cannot be empty"}

        # ── 2. tool exists ────────────────────────────────────────────────────
        if not tool_registry.is_valid_tool(tool_name):
            return {"valid": False, "reason": f"unknown tool: {tool_name}"}

        # ── 3. permission check ───────────────────────────────────────────────
        if tool_guard.get_permission(tool_name) == SYSTEM_ONLY:
            return {"valid": False, "reason": f"tool {tool_name} is system-only"}

        # ── 4. params guard ───────────────────────────────────────────────────
        params = params if isinstance(params, dict) else {}

        # ── 5. required params ────────────────────────────────────────────────
        schema = tool_registry.get_schema(tool_name)
        if schema:
            parameters = schema.get("parameters") or {}
            required = parameters.get("required", [])
            properties = parameters.get("properties", {})

            for field in required:
                if field not in params:
                    return {"valid": False, "reason": f"missing required param: {field}"}
                value = params[field]
                if value is None:
                    return {"valid": False, "reason": f"required param {field} is None"}

                # ── 6. type check ─────────────────────────────────────────────
                expected_type_str = properties.get(field, {}).get("type")
                if expected_type_str and expected_type_str in _TYPE_MAP:
                    expected_type = _TYPE_MAP[expected_type_str]
                    if not isinstance(value, expected_type):
                        return {
                            "valid": False,
                            "reason": f"param {field} expected {expected_type_str} got {type(value).__name__}"
                        }

        for field in params:
             if field not in properties:
                 return {"valid": False, "reason": f"unknown param: {field}"}

        return {"valid": True, "reason": None}

    except Exception as e:
        logger.warning("tool_call_validator: validate failed tool=%s: %s", tool_name, str(e))
        return {"valid": False, "reason": "validation error"}