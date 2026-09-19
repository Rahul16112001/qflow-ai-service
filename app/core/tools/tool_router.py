"""
app/core/tools/tool_router.py

Phase 12.6 — ToolRouter

Maps tool name → internal service call.
Translates AI tool call into system operation.
Uses internal routing table — no private orchestrator methods.

Result format (consistent):
  {
    "success": bool,
    "tool":    str,
    "result":  dict or None,
    "error":   str or None
  }

🔒 RULES:
- Never raises — catches all exceptions
- Returns success: False with error on failure
- Logs all routing calls
"""

import logging
from app.core.queue.queue_repository import queue_repository

logger = logging.getLogger("tool_router")


class ToolRouter:
    """
    Routes tool calls to the correct service method.

    Receives services via constructor — no global imports of
    orchestrator or catalog to avoid circular dependencies.
    """

    def __init__(
        self,
        orchestrator=None,
        catalog_adapter=None,
        shop_capability_service=None,
        discovery_service=None,
    ) -> None:
        self._orchestrator = orchestrator
        self._catalog = catalog_adapter
        self._shop_capability_service = shop_capability_service
        self._discovery_service = discovery_service

        self._ROUTES = {
            "search_shops":           self._search_shops,
            "get_shop_details":       self._get_shop_details,
            "search_menu_items":      self._search_menu_items,
            "create_order":           self._create_order,
            "add_item_to_order":      self._add_item_to_order,
            "remove_item_from_order": self._remove_item_from_order,
            "cancel_order":           self._cancel_order,
            "check_order_status":     self._check_order_status,
            "get_delivery_eta":       self._get_delivery_eta,
        }

    def route(self, tool_name: str, params: dict, context: dict) -> dict:
        """
        Route tool_name to correct handler.

        Args:
            tool_name: Tool to call
            params:    Validated params from AI
            context:   Execution context — must contain execution_id

        Returns consistent result dict. Never raises.
        """
        try:
            tool_name = (tool_name or "").strip()
            params = params if isinstance(params, dict) else {}
            context = context if isinstance(context, dict) else {}
            execution_id = context.get("execution_id", "unknown")

            logger.info(
                "tool_router: routing tool=%s execution_id=%s params=%s",
                tool_name,
                execution_id,
                params,
            )

            handler = self._ROUTES.get(tool_name)
            if handler is None:
                return self._error(tool_name, f"no route for tool: {tool_name}")
            return handler(params, context)
        except Exception as e:
            logger.warning(
                "tool_router: route failed tool=%s: %s", tool_name, str(e)
            )
            return self._error(tool_name, str(e))

    # ── Handlers ──────────────────────────────────────────────────────────────

    def _search_shops(self, params: dict, context: dict) -> dict:
        try:
            if self._discovery_service is None:
                return self._error("search_shops", "discovery_service not available")
            query = params.get("query")
            if not query:
                return self._error("search_shops", "query required")
            domain = params.get("domain", "food")
            result = self._discovery_service.discover(domain=domain, item=query)
            return self._ok("search_shops", result)
        except Exception as e:
            return self._error("search_shops", str(e))

    def _get_shop_details(self, params: dict, context: dict) -> dict:
        try:
            if self._shop_capability_service is None:
                return self._error("get_shop_details", "shop_capability_service not available")
            shop_id = params.get("shop_id")
            if not shop_id:
                return self._error("get_shop_details", "shop_id required")
            result = self._shop_capability_service.get_capabilities(shop_id)
            try:
                from app.core.observability.execution_trace_service import (
                    execution_trace_service,
                )
                execution_trace_service.log_step(
                    execution_id=context.get("identity_id", "unknown"),
                    step="capability_check_result",
                    data={
                        "shop_id": shop_id,
                        "success": result is not None,
                    },
                )
            except Exception:
                pass
            return self._ok("get_shop_details", result)
        except Exception as e:
            return self._error("get_shop_details", str(e))

    def _search_menu_items(self, params: dict, context: dict) -> dict:
        try:
            if self._catalog is None:
                return self._error("search_menu_items", "catalog_adapter not available")
            shop_id = params.get("shop_id")
            query   = params.get("query")
            if not shop_id:
                return self._error("search_menu_items", "shop_id required")
            if not query:
                return self._error("search_menu_items", "query required")
            candidates = self._catalog.get_candidates_by_shop(shop_id, query)
            if candidates is None:
                return self._error("search_menu_items", "catalog unavailable")
            result = []
            for c in candidates:
                if isinstance(c, dict):
                    result.append(c)
                else:
                    pid = getattr(c, "product_id", None)
                    result.append({
                        "item_id":     pid,
                        "product_id":  pid,
                        "shop_id":     getattr(c, "shop_id",                   None),
                        "name":        getattr(c, "product_name",              None),
                        "price":       getattr(c, "price",                     None),
                        "available":   getattr(c, "availability",              None),
                        "eta_minutes": getattr(c, "estimated_delivery_time",   None),
                    })
            return self._ok("search_menu_items", result)
        except Exception as e:
            return self._error("search_menu_items", str(e))

    def _create_order(self, params: dict, context: dict) -> dict:
        try:
            if self._orchestrator is None:
                return self._error("create_order", "orchestrator not available")
            identity = context.get("identity")
            if identity is None:
                return self._error("create_order", "identity required in context")
            result = self._orchestrator.handle_message(
                identity=identity,
                intent="start_task",
                entities=params,
            )
            return self._ok("create_order", result)
        except Exception as e:
            return self._error("create_order", str(e))

    def _add_item_to_order(self, params: dict, context: dict) -> dict:
        try:
            if self._orchestrator is None:
                return self._error("add_item_to_order", "orchestrator not available")
            identity = context.get("identity")
            if identity is None:
                return self._error("add_item_to_order", "identity required in context")
            result = self._orchestrator.handle_message(
                identity=identity,
                intent="slot_data",
                entities=params,
            )
            return self._ok("add_item_to_order", result)
        except Exception as e:
            return self._error("add_item_to_order", str(e))

    def _remove_item_from_order(self, params: dict, context: dict) -> dict:
        try:
            if self._orchestrator is None:
                return self._error("remove_item_from_order", "orchestrator not available")
            identity = context.get("identity")
            if identity is None:
                return self._error("remove_item_from_order", "identity required in context")
            item_name = params.get("item_name")
            if not isinstance(item_name, str) or not item_name.strip():
                return self._error("remove_item_from_order", "item_name required")
            result = self._orchestrator.handle_message(
                identity=identity,
                intent="remove_item",
                entities={"item_name": item_name.strip()},
            )
            return self._ok("remove_item_from_order", result)
        except Exception as e:
            return self._error("remove_item_from_order", str(e))

    def _cancel_order(self, params: dict, context: dict) -> dict:
        try:
            if self._orchestrator is None:
                return self._error("cancel_order", "orchestrator not available")
            identity = context.get("identity")
            if identity is None:
                return self._error("cancel_order", "identity required in context")
            result = self._orchestrator.handle_message(
                identity=identity,
                intent="cancel",
                entities=params,
            )
            return self._ok("cancel_order", result)
        except Exception as e:
            return self._error("cancel_order", str(e))

    def _check_order_status(self, params: dict, context: dict) -> dict:
        try:
            execution_id = params.get("execution_id") or context.get("execution_id")
            if not execution_id:
                return self._error("check_order_status", "execution_id required")
            result = queue_repository.get(execution_id)
            return self._ok("check_order_status", result)
        except Exception as e:
            return self._error("check_order_status", str(e))

    def _get_delivery_eta(self, params: dict, context: dict) -> dict:
        try:
            execution_id = params.get("execution_id") or context.get("execution_id")
            if not execution_id:
                return self._error("get_delivery_eta", "execution_id required")
            result = queue_repository.get(execution_id)
            eta = None
            if isinstance(result, dict):
                eta = result.get("expected_finish")
            return self._ok("get_delivery_eta", {"eta": eta, "execution_id": execution_id})
        except Exception as e:
            return self._error("get_delivery_eta", str(e))

    # ── Result helpers ────────────────────────────────────────────────────────

    def _ok(self, tool_name: str, result) -> dict:
        return {"success": True, "tool": tool_name, "result": result, "error": None}

    def _error(self, tool_name: str, error: str) -> dict:
        logger.warning("tool_router: tool=%s error=%s", tool_name, error)
        return {"success": False, "tool": tool_name, "result": None, "error": error}