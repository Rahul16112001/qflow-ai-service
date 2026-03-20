"""
app/core/models/model_router.py

Phase 16 — ModelRouter

Decides which model to use per request.
Returns model_name string — not client.
Called once per request — before reasoning loop.

Routing rules (in order):
  1. tool_required == True       → reasoning_model
  2. complexity == "high"        → reasoning_model
  3. food domain, no tool        → fast_model
  4. fallback                    → fallback_model

🔒 RULES:
- Returns model_name string always — never None
- Never raises — outer try/except returns fallback_model
- routing_context normalized at entry
- Decision made once — caller uses same client for full loop
- Singleton created in bootstrap
"""

import logging
from app.core.models.model_types import ModelType

logger = logging.getLogger("model_router")


class ModelRouter:
    """
    Routes requests to the appropriate model.
    Singleton created in bootstrap.
    """

    def __init__(
        self,
        model_registry=None,
        reasoning_model: str = "llama3.1:8b",
        fast_model: str      = "mistral",
        cheap_model: str     = "phi3",
        fallback_model: str  = "llama3.1:8b",
    ) -> None:
        self._model_registry  = model_registry
        self._reasoning_model = reasoning_model or "llama3.1:8b"
        self._fast_model      = fast_model      or "mistral"
        self._cheap_model     = cheap_model     or "phi3"
        self._fallback_model  = fallback_model  or "llama3.1:8b"

    def route(self, routing_context: dict) -> str:
        """
        Select model name for this request.

        Args:
            routing_context: {
                "domain":                  str,
                "tool_required":           bool,
                "conversation_complexity": "high" | "low"
            }

        Returns model_name string. Never raises.
        """
        try:
            # Normalize routing context
            routing_context = (
                routing_context
                if isinstance(routing_context, dict)
                else {}
            )

            domain      = routing_context.get("domain") or "food"
            tool_req    = routing_context.get("tool_required", False)
            complexity  = routing_context.get("conversation_complexity", "low")

            # ── Rule 1: tool required → reasoning model ───────────────────────
            if tool_req is True:
                selected = self._reasoning_model

            # ── Rule 2: high complexity → reasoning model ─────────────────────
            elif complexity == "high":
                selected = self._reasoning_model

            # ── Rule 3: food domain, no tool → fast model ─────────────────────
            elif domain == "food" and not tool_req:
                selected = self._fast_model

            # ── Rule 4: fallback ──────────────────────────────────────────────
            else:
                selected = self._fallback_model

            # ── Validate against registry ─────────────────────────────────────
            if (
                self._model_registry is not None
                and not self._model_registry.is_registered(selected)
            ):
                logger.warning(
                    "model_router: selected model not registered: %s — "
                    "falling back to %s",
                    selected, self._fallback_model,
                )
                selected = self._fallback_model

            logger.debug(
                "model_router: domain=%s tool_req=%s complexity=%s → %s",
                domain, tool_req, complexity, selected,
            )
            return selected

        except Exception as e:
            logger.warning("model_router: route failed: %s", str(e))
            return self._fallback_model