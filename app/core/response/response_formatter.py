"""
app/core/response/response_formatter.py

Phase 12.7 — StructuredResponseFormatter

Takes ToolExecutor result dict.
Returns normalized structured response for AI consumption.

🔒 RULES:
- Never raises on any method
- Uses .get() with defaults everywhere — defensive extraction
- result key from ToolExecutor mapped to data key in response
- Singleton at module level: response_formatter
"""

import logging
from app.core.response.response_schemas import success_response, error_response

logger = logging.getLogger("response_formatter")


class StructuredResponseFormatter:
    """
    Normalizes ToolExecutor output into standard AI-readable response.

    AI always sees same contract regardless of which tool ran.
    """

    def format(self, tool_result: dict) -> dict:
        """
        Format a ToolExecutor result into standard response.

        Args:
            tool_result: Result dict from ToolExecutor

        Returns ToolResponse dict. Never raises.
        """
        try:
            if not isinstance(tool_result, dict):
                return error_response("unknown", "invalid tool result")
            tool_result = tool_result if isinstance(tool_result, dict) else {}
            success = tool_result.get("success", False)
            if success:
                return self._format_success(tool_result)
            return self._format_error(tool_result)
        except Exception as e:
            logger.warning("response_formatter: format failed: %s", str(e))
            tool = tool_result.get("tool", "unknown") if isinstance(tool_result, dict) else "unknown"
            return error_response(tool, "formatter error")

    def _format_success(self, tool_result: dict) -> dict:
        """
        Format a successful tool result.
        Maps ToolExecutor 'result' key → response 'data' key.
        Never raises.
        """
        try:
            tool = tool_result.get("tool", "unknown")
            data = tool_result.get("result")
            message = self._build_message(tool, data)
            return success_response(tool, data, message)
        except Exception as e:
            logger.warning("response_formatter: _format_success failed: %s", str(e))
            tool = tool_result.get("tool", "unknown") if isinstance(tool_result, dict) else "unknown"
            return error_response(tool, "formatter error")

    def _format_error(self, tool_result: dict) -> dict:
        """
        Format a failed tool result.
        Never raises.
        """
        try:
            tool  = tool_result.get("tool", "unknown")
            error = tool_result.get("error") or "unknown error"
            return error_response(tool, error)
        except Exception as e:
            logger.warning("response_formatter: _format_error failed: %s", str(e))
            return error_response("unknown", "formatter error")

    def _build_message(self, tool_name: str, data) -> str:
        """
        Generate short AI-readable summary per tool.

        Args:
            tool_name: Tool that produced the result
            data:      Raw result data

        Returns summary string. Never raises. Returns "Done" on failure.
        """
        try:
            if tool_name == "search_shops":
                n = len(data) if isinstance(data, list) else 0
                return f"Found {n} shops"

            if tool_name == "get_shop_details":
                return "Shop details retrieved"

            if tool_name == "search_menu_items":
                n = len(data) if isinstance(data, list) else 0
                return f"Found {n} items"

            if tool_name == "create_order":
                return "Order created"

            if tool_name == "add_item_to_order":
                return "Item added to order"

            if tool_name == "remove_item_from_order":
                return "Not available yet"

            if tool_name == "cancel_order":
                return "Order cancelled"

            if tool_name == "check_order_status":
                return "Order status retrieved"

            if tool_name == "get_delivery_eta":
                eta = data.get("eta") if isinstance(data, dict) else None
                return f"ETA: {eta}" if eta is not None else "ETA unavailable"

            return "Done"

        except Exception as e:
            logger.warning(
                "response_formatter: _build_message failed tool=%s: %s",
                tool_name, str(e)
            )
            return "Done"


response_formatter = StructuredResponseFormatter()