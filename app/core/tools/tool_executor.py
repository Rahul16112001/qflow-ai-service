"""
app/core/tools/tool_executor.py

Phase 12.6 — ToolExecutor

Single entry point for all tool calls.
Combines Guard + Router + Trace into one call.

Flow:
  execute(tool_name, params, context)
    ↓ ToolGuard.validate()
    ↓ trace: tool_called
    ↓ ToolRouter.route()
    ↓ trace: tool_result
    ↓ return result

🔒 RULES:
- Never raises — outer try/except
- execution_id read from context dict
- execution_trace_service optional — None default
- if self.execution_trace_service is not None guard on every trace call
- Singleton at module level: tool_executor
"""

import logging

logger = logging.getLogger("tool_executor")


class ToolExecutor:
    """
    Single entry point for all tool calls.

    Combines Guard + Router + Trace into one call.
    Used by Phase 13 LLM integration layer.
    """

    def __init__(
        self,
        tool_registry=None,
        tool_guard=None,
        tool_router=None,
        execution_trace_service=None,
        response_formatter=None,
    ) -> None:
        self._registry = tool_registry
        self._guard = tool_guard
        self._router = tool_router
        self.execution_trace_service = execution_trace_service
        self._response_formatter = response_formatter

    def execute(self, tool_name: str, params: dict | None, context: dict | None) -> dict:
        """
        Execute a tool call end-to-end.

        Steps:
          1. Normalize inputs
          2. Guard check — block if not allowed
          3. Trace tool_called
          4. Route to service
          5. Trace tool_result
          6. Return result

        Args:
            tool_name: Tool to execute
            params:    Parameters dict from AI
            context:   Execution context — must contain execution_id

        Returns consistent result dict. Never raises.
        """
        try:
            # ── 1. Normalize ──────────────────────────────────────────────────
            tool_name = (tool_name or "").strip()
            if not tool_name:
                return {
                    "success": False,
                    "tool": tool_name,
                    "result": None,
                    "error": "tool_name required",
                }
            params = params if isinstance(params, dict) else {}
            context = context if isinstance(context, dict) else {}
            execution_id = context.get("execution_id", "unknown")

            # ── 2. Guard check ────────────────────────────────────────────────
            if self._guard is not None:
                guard_result = self._guard.validate(tool_name, params)
                if not guard_result.get("allowed"):
                    reason = guard_result.get("reason", "blocked by guard")
                    logger.warning(
                        "tool_executor: blocked tool=%s reason=%s execution_id=%s",
                        tool_name, reason, execution_id
                    )
                    return {
                        "success": False,
                        "tool": tool_name,
                        "result": None,
                        "error": reason
                    }

            # ── 3. Trace before ───────────────────────────────────────────────
            if self.execution_trace_service is not None:
                self.execution_trace_service.log_step(
                    execution_id=execution_id,
                    step="tool_called",
                    data={"tool": tool_name, "params": dict(params)}
                )

            # ── 4. Route ──────────────────────────────────────────────────────
            if self._router is None:
                return {
                    "success": False,
                    "tool": tool_name,
                    "result": None,
                    "error": "tool_router not available"
                }

            result = self._router.route(tool_name, params, context)
            if not isinstance(result, dict):
                result = {
                    "success": False,
                    "tool": tool_name,
                    "result": None,
                    "error": "invalid router response",
                }

            # ── 5. Trace after ────────────────────────────────────────────────
            if self.execution_trace_service is not None:
                self.execution_trace_service.log_step(
                    execution_id=execution_id,
                    step="tool_result",
                    data={
                        "tool": tool_name,
                        "success": result.get("success"),
                        "error": result.get("error"),
                    }
                )

             # ── 6. Validate and return ────────────────────────────────────────
            result = self.validate_result(result)

            if self._response_formatter is not None:
                return self._response_formatter.format(result)

            return result

        except Exception as e:
            logger.warning(
                "tool_executor: execute failed tool=%s: %s", tool_name, str(e)
            )
            return {
                "success": False,
                "tool": tool_name,
                "result": None,
                "error": "tool execution failed"
            }

    def list_tools(self) -> list:
        """
        Return all available tool schemas.
        Delegates to registry. Used by LLM to discover tools.
        Never raises.
        """
        try:
            if self._registry is None:
                return []
            return self._registry.list_tools()
        except Exception as e:
            logger.warning("tool_executor: list_tools failed: %s", str(e))
            return []
        
    def validate_result(self, result) -> dict:
        """
        Validate tool result is a dict.
        Returns safe error dict if not.
        Never raises.
        """
        try:
            if isinstance(result, dict):
                return {
                    "success": bool(result.get("success", False)),
                    "tool":    result.get("tool"),
                    "result":  result.get("result"),
                    "error":   result.get("error"),
                }

            logger.warning(
                "tool_executor: validate_result — invalid type=%s",
                type(result).__name__,
            )

            return {
                "success": False,
                "tool":    result.get("tool") if isinstance(result, dict) else None,
                "result":  None,
                "error":   "invalid_tool_response",
            }

        except Exception:
            return {
                "success": False,
                "tool":    result.get("tool") if isinstance(result, dict) else None,
                "result":  None,
                "error":   "invalid_tool_response",
            }