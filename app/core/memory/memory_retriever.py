"""
app/core/memory/memory_retriever.py

Phase 15 — MemoryRetriever

Retrieves all relevant memories for a user.
Called by PromptBuilder before building prompt.
Combines structured (SQLite) + vector (Qdrant) memory
into one context dict.

🔒 RULES:
- Never raises — returns empty structure on any failure
- Both deps optional — returns empty structure if None
- query can be empty — skip vector search if empty
- Singleton: memory_retriever
"""

import logging

logger = logging.getLogger("memory_retriever")


class MemoryRetriever:
    """
    Combines SQLite + Qdrant memory into one context dict.
    Called by PromptBuilder — never during reasoning loop.
    Singleton created in bootstrap.
    """

    def __init__(
        self,
        memory_repository=None,
        vector_memory_store=None,
        top_k: int = 5,
    ) -> None:
        self._memory_repository   = memory_repository
        self._vector_memory_store = vector_memory_store
        self._top_k = max(1, int(top_k)) if isinstance(top_k, int) else 5

    def retrieve(self, identity, query: str = "") -> dict:
        """
        Retrieve all relevant memories for a user.

        Args:
            identity: UserIdentity — source of user_id
            query:    Optional query string for semantic search

        Returns memory context dict. Never raises.
        """
        try:
            user_id = getattr(identity, "user_id", None)
            if not isinstance(user_id, str) or not user_id:
                return {
                    "preferences":   [],
                    "recent_orders": [],
                    "behaviors":     [],
                    "semantic":      [],
                    "session":       {},
                }

            result = {
                "preferences":   [],
                "recent_orders": [],
                "behaviors":     [],
                "semantic":      [],
                "session":       {},
            }

            # ── 1. Preferences ────────────────────────────────────────────────
            if self._memory_repository is not None:
                try:
                    prefs = self._memory_repository.get_preferences(user_id)
                    result["preferences"] = prefs if isinstance(prefs, list) else []
                except Exception as e:
                    logger.warning(
                        "memory_retriever: get_preferences failed: %s", str(e)
                    )

            # ── 2. Recent orders ──────────────────────────────────────────────
            if self._memory_repository is not None:
                try:
                    orders = self._memory_repository.get_orders(user_id, limit=5)
                    result["recent_orders"] = orders if isinstance(orders, list) else []
                except Exception as e:
                    logger.warning(
                        "memory_retriever: get_orders failed: %s", str(e)
                    )

            # ── 3. Behaviors ──────────────────────────────────────────────────
            if self._memory_repository is not None:
                try:
                    behaviors = self._memory_repository.get_behaviors(user_id)
                    result["behaviors"] = behaviors if isinstance(behaviors, list) else []
                except Exception as e:
                    logger.warning(
                        "memory_retriever: get_behaviors failed: %s", str(e)
                    )

            # ── 4. Semantic search ────────────────────────────────────────────
            if (
                self._vector_memory_store is not None
                and isinstance(query, str)
                and query.strip()
            ):
                try:
                    semantic = self._vector_memory_store.search(
                        user_id, query.strip(), self._top_k
                    )
                    result["semantic"] = semantic if isinstance(semantic, list) else []
                except Exception as e:
                    logger.warning(
                        "memory_retriever: vector search failed: %s", str(e)
                    )

            # ── 5. Session context ────────────────────────────────────────────
            if self._memory_repository is not None:
                try:
                    session = self._memory_repository.get_session(
                        user_id, "current_context"
                    )
                    result["session"] = session if isinstance(session, dict) else {}
                except Exception as e:
                    logger.warning(
                        "memory_retriever: get_session failed: %s", str(e)
                    )

            return result

        except Exception as e:
            logger.warning("memory_retriever: retrieve failed: %s", str(e))
            return {
                "preferences":   [],
                "recent_orders": [],
                "behaviors":     [],
                "semantic":      [],
                "session":       {},
            }


memory_retriever = MemoryRetriever()