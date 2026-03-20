"""
app/core/guardrails/llm_output_validator.py

Phase 12.9 — LLMOutputValidator

Validates LLM output before any execution happens.
Two responsibilities:
  1. Safety check  — detect injection/override attempts
  2. Structure check — LLM output is valid tool call or text response

LLM output format:
{
  "type":      "tool_call" | "text",
  "tool_name": str or None,
  "params":    dict or None,
  "text":      str or None
}

🔒 RULES:
- Never raises on any method
- validate_safety runs on params string values for tool calls
- Singleton at module level: llm_output_validator
"""

import logging
from app.core.guardrails.safety_rules import (
    PROMPT_INJECTION_PATTERNS,
    SYSTEM_OVERRIDE_PATTERNS,
)
from app.core.guardrails.tool_call_validator import validate_tool_call

logger = logging.getLogger("llm_output_validator")


class LLMOutputValidator:
    """
    Validates LLM output before execution.

    Called by Phase 13 LLM integration after every AI response
    and before ToolExecutor is called.
    """

    def validate_safety(self, text: str) -> dict:
        """
        Check text for injection and override patterns.

        Args:
            text: Any text from LLM output

        Returns:
            {"safe": True,  "reason": None}
            {"safe": False, "reason": str}

        Never raises.
        """
        try:
            if not text or not isinstance(text, str):
                return {"safe": True, "reason": None}

            lowered = text.lower()

            for pattern in PROMPT_INJECTION_PATTERNS:
                if pattern in lowered:
                    logger.warning(
                        "llm_output_validator: injection pattern detected: %s", pattern
                    )
                    return {"safe": False, "reason": "prompt injection detected"}

            for pattern in SYSTEM_OVERRIDE_PATTERNS:
                if pattern in lowered:
                    logger.warning(
                        "llm_output_validator: override pattern detected: %s", pattern
                    )
                    return {"safe": False, "reason": "system override attempt detected"}

            return {"safe": True, "reason": None}

        except Exception as e:
            logger.warning("llm_output_validator: validate_safety failed: %s", str(e))
            return {"safe": False, "reason": "safety check error"}

    def validate_tool_call(self, tool_name: str, params: dict) -> dict:
        """
        Delegate to tool_call_validator.validate_tool_call().

        Returns:
            {"valid": True,  "reason": None}
            {"valid": False, "reason": str}

        Never raises.
        """
        try:
            return validate_tool_call(tool_name, params)
        except Exception as e:
            logger.warning(
                "llm_output_validator: validate_tool_call failed: %s", str(e)
            )
            return {"valid": False, "reason": "validation error"}

    def validate(self, llm_output: dict) -> dict:
        """
        Main entry point. Validates full LLM output dict.

        Steps:
          1. Check llm_output is dict
          2. Extract type, tool_name, params, text
          3. If type == "text"      → safety check on text
          4. If type == "tool_call" → safety check on params values
                                    → structural validation
          5. Unknown type           → invalid

        Args:
            llm_output: Output dict from LLM

        Returns:
            {"valid": True,  "safe": True,  "reason": None}
            {"valid": False, "safe": False, "reason": str}

        Never raises.
        """
        try:
            # ── 1. Type guard ─────────────────────────────────────────────────
            if not isinstance(llm_output, dict):
                return {"valid": False, "safe": False, "reason": "llm_output must be a dict"}

            # ── 2. Extract fields ─────────────────────────────────────────────
            output_type = llm_output.get("type")
            tool_name   = llm_output.get("tool_name")
            tool_name   = tool_name.strip() if isinstance(tool_name, str) else tool_name
            params      = llm_output.get("params") or {}
            text        = llm_output.get("text") or ""

            # ── 2b. Validate output_type ──────────────────────────────────────
            if not isinstance(output_type, str):
                return {"valid": False, "safe": False, "reason": "type must be string"}

            # ── 3. Text response ──────────────────────────────────────────────
            if output_type == "text":
                safety = self.validate_safety(text)
                return {
                    "valid": safety["safe"],
                    "safe":  safety["safe"],
                    "reason": safety["reason"],
                }

            # ── 4. Tool call ──────────────────────────────────────────────────
            if output_type == "tool_call":
                if not tool_name or not isinstance(tool_name, str):
                    return {"valid": False, "safe": False, "reason": "tool_name must be string"}
                # Safety check on param string values
                params = params if isinstance(params, dict) else {}
                for value in params.values():
                    targets = []
                    if isinstance(value, str):
                        targets = [value]
                    elif isinstance(value, list):
                        targets = [v for v in value if isinstance(v, str)]
                    elif isinstance(value, dict):
                        targets = [v for v in value.values() if isinstance(v, str)]
                    for target in targets:
                        safety = self.validate_safety(target)
                        if not safety["safe"]:
                            return {
                                "valid": False,
                                "safe":  False,
                                "reason": safety["reason"],
                            }

                # Structural validation
                result = self.validate_tool_call(tool_name, params)
                return {
                    "valid": result["valid"],
                    "safe":  True,
                    "reason": result["reason"],
                }

            # ── 5. Unknown type ───────────────────────────────────────────────
            return {
                "valid": False,
                "safe":  False,
                "reason": f"unknown output type: {output_type}",
            }

        except Exception as e:
            logger.warning("llm_output_validator: validate failed: %s", str(e))
            return {"valid": False, "safe": False, "reason": "validation error"}


llm_output_validator = LLMOutputValidator()