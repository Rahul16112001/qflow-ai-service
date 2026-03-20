"""
app/core/conversation_engine/conversation_engine.py

Phase 13 — ConversationEngine

Owns the full AI conversation loop.
Single entry point for all AI conversations.

Flow:
  validate message
       ↓
  append user turn
       ↓
  build prompt
       ↓
  llm_client.generate()
       ↓
  llm_output_validator.validate()
       ↓
  if tool_call → tool_executor.execute()
       ↓
  append assistant turn
       ↓
  return response

🔒 RULES:
- Never raises — outer try/except returns error response
- All dependencies optional with None default
- Dependencies guarded once at start of process()
- response_formatter NOT injected — ToolExecutor handles formatting
- execution_id NOT passed in context — lower layers handle execution state
- Single tool call per turn — Phase 14 adds multi-step loop
"""

import logging
import time

logger = logging.getLogger("conversation_engine")


class ConversationEngine:
    """
    Orchestrates the full AI conversation loop.

    All dependencies injected — no module-level imports of services.
    Singleton created in bootstrap.
    """

    def __init__(
        self,
        conversation_context_service=None,
        prompt_builder=None,
        reasoning_engine=None,
        memory_writer=None,
        model_router=None,
        model_client_factory=None,
        llm_client=None,
        learning_collector=None,
        identity_context_resolver=None,
    ) -> None:
        self._conversation_context_service = conversation_context_service
        self._prompt_builder               = prompt_builder
        self._reasoning_engine             = reasoning_engine
        self._memory_writer                = memory_writer
        self._model_router                 = model_router
        self._model_client_factory         = model_client_factory
        self._llm_client                   = llm_client
        self._learning_collector           = learning_collector
        self._identity_context_resolver    = identity_context_resolver

    def process(self, identity, user_message: str, domain: str = "food") -> dict:
        """
        Process a user message and return an AI response.

        Args:
            identity:     UserIdentity — identifies the conversation
            user_message: Raw user input string
            domain:       Domain context, default "food"

        Returns consistent dict. Never raises.
        """
        try:
            # ── 1. Validate user message ──────────────────────────────────────
            if not isinstance(user_message, str):
                return {
                    "success": False,
                    "type":    "error",
                    "message": "Invalid user message",
                    "data":    None,
                    "tool":    None,
                }
            user_message = user_message.strip()
            if not user_message:
                return {
                    "success": False,
                    "type":    "error",
                    "message": "Invalid user message",
                    "data":    None,
                    "tool":    None,
                }

            # ── 2. Guard all dependencies ─────────────────────────────────────
            if not all([
                self._conversation_context_service,
                self._prompt_builder,
                self._reasoning_engine,
            ]):
                logger.warning("conversation_engine: one or more services not available")
                return {
                    "success": False,
                    "type":    "error",
                    "message": "AI services not available",
                    "data":    None,
                    "tool":    None,
                }

            # ── 3. Append user turn ───────────────────────────────────────────
            self._conversation_context_service.append_turn(
                identity, "user", user_message
            )

            # ── 3b. Resolve identity context — once per request ───────────────
            identity_context = {}
            if self._identity_context_resolver is not None:
                try:
                    identity_context = self._identity_context_resolver.resolve(
                        identity
                    )
                except Exception as e:
                    logger.warning(
                        "conversation_engine: identity resolution failed: %s",
                        str(e),
                    )

            # ── 4. Route to model ─────────────────────────────────────────────
            llm_client = None
            model_name = "llama3.1:8b"  # default
            if (
                self._model_router is not None
                and self._model_client_factory is not None
            ):
                routing_context = {
                    "domain":                  domain,
                    "tool_required":           True,  # DEBT: Phase 17 — populate from intent classifier
                    "conversation_complexity": (
                        "high" if len(user_message) > 120 else "low"
                    ),
                }
                model_name = self._model_router.route(routing_context)
                llm_client = self._model_client_factory.create_client(model_name)
            else:
                llm_client = self._llm_client

            # ── 5. Delegate to ReasoningEngine — track latency ────────────────
            _start = time.time()
            result = self._reasoning_engine.reason(
                identity=identity,
                domain=domain,
                llm_client=llm_client,
                identity_context=identity_context,
            )
            latency_ms = (time.time() - _start) * 1000

            # ── 6. Fire and forget — memory write ─────────────────────────────
            if self._memory_writer is not None and isinstance(result, dict):
                try:
                    self._memory_writer.update(identity, result)
                except Exception:
                    pass

            # ── 7. Fire and forget — learning collector ───────────────────────
            if self._learning_collector is not None:
                try:
                    self._learning_collector.record(
                        identity=identity,
                        user_message=user_message,
                        model_name=model_name,
                        result=result,
                        latency_ms=latency_ms,
                        domain=domain,
                    )
                except Exception:
                    pass

            return result

        except Exception as e:
            logger.warning("conversation_engine: process failed: %s", str(e))
            return {
                "success": False,
                "type":    "error",
                "message": "Conversation processing failed",
                "data":    None,
                "tool":    None,
            }