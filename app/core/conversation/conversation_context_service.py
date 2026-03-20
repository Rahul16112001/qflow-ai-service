"""
app/core/conversation/conversation_context_service.py

Phase 12.8 — ConversationContextService

Fetches current state from context_repository.
Assembles LLM context object via context_window_builder.

🔒 RULES:
- Never raises on any method
- Reads context_repository — does not write slots or execution state
- append_turn is the only write operation — writes to meta only
- Singleton created in bootstrap (needs context_repository injection)
- MAX_CONVERSATION_HISTORY and max_turns read from config
"""

import logging
from app.config import config
from app.core.conversation.context_window_builder import build_context_window

logger = logging.getLogger("conversation_context_service")

MAX_CONVERSATION_HISTORY: int = config.MAX_CONVERSATION_HISTORY



class ConversationContextService:
    """
    Assembles LLM-readable context from current system state.

    Reads slots, execution_id, and conversation history
    from context_repository. Never writes slots or execution state.
    """

    def __init__(self, context_repository, max_turns: int = 10) -> None:
        self._repo = context_repository
        self._max_turns = max(1, int(max_turns))

    def get_context(self, identity) -> dict:
        """
        Build LLM context object for identity.

        Loads slots, execution_id, and conversation history
        from context_repository. Calls build_context_window.

        Args:
            identity: UserIdentity

        Returns context dict. Never raises.
        """
        try:
            slots = self._repo.get_slots(identity)
            slots = slots if isinstance(slots, dict) else {}
            execution_id = self._repo.get_execution_id(identity)
            execution_id = execution_id if isinstance(execution_id, str) else None
            conversation_history = self._repo.get_meta(
                identity, "conversation_history", []
            )
            conversation_history = (
                conversation_history
                if isinstance(conversation_history, list)
                else list(conversation_history) if conversation_history else []
            )
            return build_context_window(
                execution_id=execution_id,
                slots=slots,
                conversation_history=conversation_history,
                max_turns=self._max_turns,
            )
        except Exception as e:
            logger.warning(
                "conversation_context_service: get_context failed: %s", str(e)
            )
            return {
                "execution_id":         None,
                "conversation_history": [],
                "active_order":         None,
                "active_shop":          None,
            }

    def append_turn(self, identity, role: str, message: str) -> None:
        """
        Append one conversation turn to history in meta storage.

        Args:
            identity: UserIdentity
            role:     "user" or "assistant"
            message:  Message text

        Trims to last MAX_CONVERSATION_HISTORY turns before saving.
        Never raises.
        """
        try:
            if role not in ("user", "assistant") or not message:
                return

            history = self._repo.get_meta(
                identity, "conversation_history", []
            )
            if not isinstance(history, list):
                history = list(history) if history else []

            message = str(message)
            history.append({"role": role, "content": message})

            # Trim to storage limit
            if len(history) > MAX_CONVERSATION_HISTORY:
                history = history[-MAX_CONVERSATION_HISTORY:]

            self._repo.set_meta(identity, "conversation_history", history)

        except Exception as e:
            logger.warning(
                "conversation_context_service: append_turn failed: %s", str(e)
            )