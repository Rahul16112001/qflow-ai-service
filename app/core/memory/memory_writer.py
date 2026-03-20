"""
app/core/memory/memory_writer.py

Phase 15 — MemoryWriter

Updates memory after conversation completes.
Called by ConversationEngine after reasoning returns.
Never called during reasoning loop.

🔒 RULES:
- Never raises — outer try/except
- Fire and forget — ConversationEngine does not wait
- All deps optional — guards before use
- Returns None always
- Instantiated in bootstrap only — no module-level singleton
"""

import logging

logger = logging.getLogger("memory_writer")


class MemoryWriter:
    """
    Writes conversation outcomes to SQLite + Qdrant memory.
    Called after ConversationEngine gets final response.
    Singleton created in bootstrap.
    """

    def __init__(
        self,
        memory_repository=None,
        vector_memory_store=None,
        behavior_service=None,
    ) -> None:
        self._memory_repository   = memory_repository
        self._vector_memory_store = vector_memory_store
        self._behavior_service    = behavior_service

    def update(self, identity, result: dict) -> None:
        """
        Update memory based on conversation result.

        Args:
            identity: UserIdentity — source of user_id
            result:   Response dict from ConversationEngine

        Returns None. Never raises.
        """
        try:
            if not isinstance(result, dict):
                return

            user_id = getattr(identity, "user_id", None)
            if not isinstance(user_id, str) or not user_id:
                return

            tool = result.get("tool")

            # ── 1. Order/item tool — save behavior + vector ───────────────────
            if tool in {"create_order", "add_item_to_order"}:
                data = result.get("data")
                data = data if isinstance(data, dict) else {}

                # Save order placed behavior
                if self._memory_repository is not None:
                    try:
                        self._memory_repository.save_behavior(
                            user_id, "order_placed", data
                        )
                    except Exception as e:
                        logger.warning(
                            "memory_writer: save_behavior order_placed failed: %s",
                            str(e),
                        )

                # Save shop visit behavior
                shop_id = (
                    data.get("shop_id")
                    if isinstance(data, dict)
                    else None
                )
                if shop_id and self._memory_repository is not None:
                    try:
                        self._memory_repository.save_behavior(
                            user_id, "shop_visit", {"shop_id": shop_id}
                        )
                    except Exception as e:
                        logger.warning(
                            "memory_writer: save_behavior shop_visit failed: %s",
                            str(e),
                        )

                # Store order in vector memory
                if self._vector_memory_store is not None:
                    try:
                        msg = result.get("message")
                        msg = msg if isinstance(msg, str) else ""
                        if msg:
                            content = f"User action: tool={tool} message={msg}"
                            self._vector_memory_store.store(
                                user_id=user_id,
                                memory_type="order",
                                content=content,
                                metadata=data,
                            )
                    except Exception as e:
                        logger.warning(
                            "memory_writer: vector store order failed: %s", str(e)
                        )

            # ── 2. Text response — save to session ────────────────────────────
            if result.get("type") == "text":
                if self._memory_repository is not None:
                    try:
                        self._memory_repository.save_session(
                            user_id=user_id,
                            key="last_response",
                            value=result,
                            ttl_seconds=3600,
                        )
                    except Exception as e:
                        logger.warning(
                            "memory_writer: save_session failed: %s", str(e)
                        )

            # ── 3. Store conversation summary — text responses only ────────────
            if self._vector_memory_store is not None and result.get("type") == "text":
                try:
                    msg = result.get("message")
                    msg = msg if isinstance(msg, str) else ""
                    if msg:
                        content = f"User action: tool={result.get('tool')} message={msg}"
                        self._vector_memory_store.store(
                            user_id=user_id,
                            memory_type="session",
                            content=content,
                            metadata={},
                        )
                except Exception as e:
                    logger.warning(
                        "memory_writer: vector store session failed: %s", str(e)
                    )

            # ── 4. Invalidate behavior cache ──────────────────────────────────
            if self._behavior_service is not None:
                try:
                    self._behavior_service.invalidate(identity)
                except Exception as e:
                    logger.warning(
                        "memory_writer: behavior cache invalidate failed: %s",
                        str(e),
                    )

        except Exception as e:
            logger.warning("memory_writer: update failed: %s", str(e))