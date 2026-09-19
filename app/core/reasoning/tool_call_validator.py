"""
app/core/reasoning/tool_call_validator.py

Phase 22A — System Hardening

Validates LLM-generated tool calls before execution.
Uses TOOL_SCHEMA_MAP as single source of truth — no new schemas.

🔒 RULES:
- Never raises — returns validation result dict
- Validates: tool exists, required fields present, argument types valid
- Invalid call → ignore and continue reasoning loop
- Singleton created in bootstrap
"""

import logging
from app.core.tools.tool_schemas import TOOL_SCHEMA_MAP

logger = logging.getLogger("tool_call_validator")


class ToolCallValidator:
    """
    Validates LLM tool calls against registered tool schemas.

    Uses TOOL_SCHEMA_MAP — single source of truth.
    No new schemas created.
    Singleton created in bootstrap.
    """

    def normalize(self, tool_name: str, params: dict) -> dict:
        """
        Pre-validation normalization — coerce known LLM formatting failures.
        Only for create_order.items — no other fields touched.
        Deterministic, minimal, safe. Never raises.
        """
        try:
            if tool_name != "create_order":
                return params
            if not isinstance(params, dict):
                return params

            items = params.get("items")
            if isinstance(items, list):
                return params  # already correct

            if isinstance(items, str) and items.strip():
                # Parse "cmm6m8faw0004e5s8ozvueb9pp_0 x 2" → [{"item_id": "...", "quantity": 2}]
                import re
                match = re.match(r"^(\S+)\s+x\s+(\d+)$", items.strip())
                if match:
                    item_id  = match.group(1)
                    quantity = int(match.group(2))
                    logger.info(
                        "tool_call_validator: coerced items string → array "
                        "item_id=%s quantity=%d", item_id, quantity
                    )
                    return {**params, "items": [{"item_id": item_id, "quantity": quantity}]}

                # Try plain item_id with no quantity
                match = re.match(r"^(\S+)$", items.strip())
                if match:
                    item_id = match.group(1)
                    logger.info(
                        "tool_call_validator: coerced bare item_id → array "
                        "item_id=%s quantity=1", item_id
                    )
                    return {**params, "items": [{"item_id": item_id, "quantity": 1}]}

            return params

        except Exception as e:
            logger.warning("tool_call_validator: normalize failed: %s", str(e))
            return params

    def validate(self, tool_name: str, params: dict) -> dict:
        """
        Validate tool_name and params against TOOL_SCHEMA_MAP.

        Args:
            tool_name: Tool name from LLM output
            params:    Parameters dict from LLM output

        Returns:
            {"valid": bool, "reason": str | None}
            Never raises.
        """
        try:
            # ── 1. Normalize inputs ───────────────────────────────────────────
            if not isinstance(tool_name, str) or not tool_name.strip():
                return self._invalid("tool_name missing or empty")

            tool_name = tool_name.strip()
            params    = params if isinstance(params, dict) else {}

            # ── 2. Check tool exists ──────────────────────────────────────────
            schema = TOOL_SCHEMA_MAP.get(tool_name)
            if schema is None:
                return self._invalid(
                    f"unknown tool: {tool_name}"
                )

            # ── 3. Get parameter schema ───────────────────────────────────────
            param_schema = schema.get("parameters")
            if not isinstance(param_schema, dict):
                return self._valid()

            properties = param_schema.get("properties") or {}
            required   = param_schema.get("required")   or []

            # ── Reject unknown params ───────────────────────────────
            for field in params:
                if field not in properties:
                    return self._invalid(f"unknown param: {field}")

            # ── 4. Check required fields present ─────────────────────────────
            for field in required:
                if field not in params:
                    return self._invalid(
                        f"missing required param: {field}"
                    )
                if params[field] is None:
                    return self._invalid(
                        f"required param is None: {field}"
                    )
                
            logger.info("tool_call_validator: validating tool=%s params=%s", tool_name, params)    

            # ── 5. Check argument types ───────────────────────────────────────
            for field, value in params.items():
                field_schema = properties.get(field)
                if not isinstance(field_schema, dict):
                    continue

                expected_type = field_schema.get("type")
                if expected_type is None:
                    continue

                if not self._check_type(value, expected_type):
                    return self._invalid(
                        f"param {field} expected {expected_type} "
                        f"got {type(value).__name__}"
                    )

                # ── Check minLength for strings ───────────────────────────────
                if expected_type == "string":
                    min_len = field_schema.get("minLength")
                    if isinstance(min_len, int) and isinstance(value, str):
                        if len(value) < min_len:
                            return self._invalid(
                                f"param {field} too short: "
                                f"len={len(value)} min={min_len}"
                            )

                # ── Check minimum for integers ────────────────────────────────
                if expected_type == "integer":
                    minimum = field_schema.get("minimum")
                    if isinstance(minimum, (int, float)) and isinstance(value, int):
                        if value < minimum:
                            return self._invalid(
                                f"param {field} below minimum: "
                                f"value={value} min={minimum}"
                            )

                # ── Check enum values ─────────────────────────────────────────
                enum_values = field_schema.get("enum")
                if isinstance(enum_values, list) and value not in enum_values:
                    return self._invalid(
                        f"param {field} not in enum: "
                        f"value={value} allowed={enum_values}"
                    )

            return self._valid()

        except Exception as e:
            logger.warning(
                "tool_call_validator: validate failed tool=%s: %s",
                tool_name, str(e)
            )
            return self._invalid("validation error")

    def _check_type(self, value, expected_type: str) -> bool:
        """
        Check value matches JSON schema type string.
        Never raises.
        """
        try:
            type_map = {
                "string":  str,
                "integer": int,
                "number":  (int, float),
                "boolean": bool,
                "array":   list,
                "object":  dict,
            }
            expected = type_map.get(expected_type)
            if expected is None:
                return True
            # bool is subclass of int in Python — guard against it
            if expected_type in ("integer", "number") and isinstance(value, bool):
                return False
            return isinstance(value, expected)
        except Exception:
            return True

    def _valid(self) -> dict:
        return {"valid": True, "reason": None}

    def _invalid(self, reason: str) -> dict:
        logger.warning("tool_call_validator: invalid — %s", reason)
        return {"valid": False, "reason": reason}


__all__ = ["ToolCallValidator"]