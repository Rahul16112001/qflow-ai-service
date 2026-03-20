"""
app/core/learning/learning_collector.py

Phase 17 — LearningCollector

Captures interaction signals after each response.
Fire and forget — never blocks response.
Called by ConversationEngine after reasoning returns.

🔒 RULES:
- Never raises — outer try/except
- enabled flag checked first — zero overhead if disabled
- Fire and forget — caller does not wait
- Returns None always
- Singleton: learning_collector
"""

import logging

logger = logging.getLogger("learning_collector")


class LearningCollector:
    """
    Records interaction signals to LearningRepository.
    Singleton created at module level.
    """

    def __init__(
        self,
        learning_repository=None,
        enabled: bool = True,
    ) -> None:
        self._learning_repository = learning_repository
        self._enabled = enabled if isinstance(enabled, bool) else True

    def record(
        self,
        identity,
        user_message: str,
        model_name: str,
        result: dict,
        latency_ms: float = 0.0,
        domain: str = "food",
    ) -> None:
        """
        Record an interaction signal.

        Args:
            identity:     UserIdentity
            user_message: Raw user input
            model_name:   Model used for this request
            result:       Response dict from ReasoningEngine
            latency_ms:   Time taken for reasoning loop
            domain:       Domain context

        Returns None. Never raises.
        """
        try:
            # ── 0. Check enabled ──────────────────────────────────────────────
            if not self._enabled:
                return
            if self._learning_repository is None:
                return

            # ── 1. Extract user_id ────────────────────────────────────────────
            user_id = getattr(identity, "user_id", None)
            if not isinstance(user_id, str) or not user_id:
                return

            # ── 2. Normalize inputs ───────────────────────────────────────────
            result = result if isinstance(result, dict) else {}
            latency_ms = float(latency_ms) if isinstance(latency_ms, (int, float)) else 0.0
            model_name = model_name if isinstance(model_name, str) and model_name else "unknown"

            # ── 3. Extract from result ────────────────────────────────────────
            tool = result.get("tool")
            tools_called = []
            if isinstance(tool, str) and tool:
                tools_called = [tool]
            elif isinstance(tool, list):
             tools_called = [t for t in tool if isinstance(t, str)]

            response = result.get("message")
            response = response if isinstance(response, str) else ""
            success  = result.get("success", True)
            if not isinstance(success, bool):
                success = bool(success)

            # ── 4. Save interaction ───────────────────────────────────────────
            interaction_id = self._learning_repository.save_interaction(
                user_id=user_id,
                message=user_message if isinstance(user_message, str) else "",
                model_used=model_name,
                tools_called=tools_called,
                response=response,
                success=success,
                latency_ms=latency_ms,
                domain=domain if isinstance(domain, str) else "food",
            )

            # ── 5. Save tool event if tool was called ─────────────────────────
            if tools_called and interaction_id:
                try:
                    params = result.get("data")
                    params = params if isinstance(params, dict) else {}

                    self._learning_repository.save_tool_event(
                        user_id=user_id,
                        interaction_id=interaction_id,
                        tool_name=tools_called[0],
                        params=params,
                        success=success,
                    )
                except Exception as e:
                    logger.warning(
                        "learning_collector: save_tool_event failed: %s", str(e)
                    )

            # ── 6. Infer and save outcome ─────────────────────────────────────
            outcome = None
            if tool == "create_order" and success:
                outcome = "order_placed"
            elif tool == "search_menu_items" and success:
                outcome = "menu_viewed"
            elif not success:
                outcome = "abandoned"

            if outcome:
                try:
                    self._learning_repository.save_outcome(
                        user_id=user_id,
                        outcome=outcome,
                        metadata=result.get("data") or {},
                    )
                except Exception as e:
                    logger.warning(
                        "learning_collector: save_outcome failed: %s", str(e)
                    )

        except Exception as e:
            logger.warning("learning_collector: record failed: %s", str(e))


learning_collector = LearningCollector()