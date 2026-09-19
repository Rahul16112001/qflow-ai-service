"""
app/core/reasoning/reasoning_engine.py

Phase 14 — ReasoningEngine

Owns the iterative reasoning loop.
Calls LLM, executes tools, injects observations,
repeats until LLM returns text or step limit reached.

Flow per step:
  build prompt
       ↓
  llm_client.generate()
       ↓
  llm_output_validator.validate()
       ↓
  if text     → append turn → return
  if tool_call → execute → append observation → loop
  if unknown  → return error

🔒 RULES:
- Never raises — outer try/except returns error response
- All dependencies guarded once at start
- prompt_builder builds prompt at start of every loop iteration
- Observations stored as assistant turns via append_turn only
- ToolExecutor result returned directly — no reformatting
- MAX_REASONING_STEPS = 5 hard limit
- ModelRouter NOT introduced here — Phase 16
"""

import logging
from app.config import config
from app.core.reasoning.loop_guard import LoopGuard
from app.core.reasoning.tool_call_validator import ToolCallValidator

logger = logging.getLogger("reasoning_engine")


class ReasoningEngine:
    """
    Iterative reasoning agent.

    Loops LLM → tool → observation until text response
    or step limit reached.
    Singleton created in bootstrap.
    """

    def __init__(
        self,
        llm_client=None,
        llm_output_validator=None,
        tool_executor=None,
        conversation_context_service=None,
        prompt_builder=None,
        max_steps: int = 5,
        tool_call_validator=None,
    ) -> None:
        self._llm_client                   = llm_client
        self._llm_output_validator         = llm_output_validator
        self._tool_executor                = tool_executor
        self._conversation_context_service = conversation_context_service
        self._prompt_builder               = prompt_builder
        self._tool_call_validator          = tool_call_validator
        self._max_steps = (
            max_steps
            if isinstance(max_steps, int) and max_steps > 0
            else 5
        )

    def reason(self, identity, domain: str = "food", llm_client=None, identity_context: dict = None) -> dict:
        """
        Run iterative reasoning loop.

        Args:
            identity:   UserIdentity — identifies the conversation
            domain:     Domain context, default "food"
            llm_client: Optional injected client — overrides self._llm_client

        Returns consistent dict. Never raises.
        """
        try:
            # ── 0. Normalize identity_context ────────────────────────────────
            identity_context = identity_context if isinstance(identity_context, dict) else {}

            # ── 1. Guard dependencies ─────────────────────────────────────────
            if not all([
                self._llm_client,
                self._llm_output_validator,
                self._tool_executor,
                self._conversation_context_service,
                self._prompt_builder,
            ]):
                logger.warning("reasoning_engine: one or more services not available")
                return {
                    "success": False,
                    "type":    "error",
                    "message": "AI services not available",
                    "data":    None,
                    "tool":    None,
                }

            # ── 2. Reasoning loop ─────────────────────────────────────────────
            guard = LoopGuard(
                max_tool_repeats=config.LOOP_GUARD_MAX_TOOL_REPEATS,
                max_tool_failures=config.LOOP_GUARD_MAX_TOOL_FAILURES,
                max_execution_time=config.LOOP_GUARD_MAX_EXECUTION_TIME,
            )

            for step in range(self._max_steps):
                logger.debug(
                    "reasoning_engine: step %d/%d identity=%s",
                    step + 1, self._max_steps, getattr(identity, "user_id", "?")
                )

                # ── LoopGuard: time check ─────────────────────────────────────
                if not guard.time_allowed():
                    self._trace("reasoning_complete", identity, {
                        "termination_reason": "timeout",
                        "step": step + 1,
                    })
                    return {
                        "success": False,
                        "type":    "error",
                        "message": "I was unable to complete the request.",
                        "data":    None,
                        "tool":    None,
                    }

                # ── Step A — Build prompt ─────────────────────────────────────
                prompt = self._prompt_builder.build(
                    identity,
                    domain,
                    identity_context=identity_context,
                )

                # Trace: reasoning_step_start
                self._trace("reasoning_step_start", identity, {
                    "step": step + 1,
                    "domain": domain,
                })

                # ── Step B — Call LLM ─────────────────────────────────────────
                client = llm_client or self._llm_client
                llm_output = client.generate(prompt)

                if not isinstance(llm_output, dict):
                    return {
                        "success": False,
                        "type": "error",
                        "message": "Invalid LLM response",
                        "data": None,
                        "tool": None,
                    }
                
                # ── Step C — Run guardrails ───────────────────────────────────
                validation = self._llm_output_validator.validate(llm_output)
                if not validation.get("safe") or not validation.get("valid", True):
                    logger.warning(
                        "reasoning_engine: guardrail blocked step=%d reason=%s",
                        step + 1, validation.get("reason"),
                    )
                    self._conversation_context_service.append_turn(
                        identity, "assistant", "I cannot process that request."
                    )
                    self._trace("reasoning_complete", identity, {
                        "termination_reason": "error",
                        "step": step + 1,
                    })
                    return {
                        "success": False,
                        "type":    "error",
                        "message": "I cannot process that request.",
                        "data":    None,
                        "tool":    None,
                    }

                # ── Step D — Check output type ────────────────────────────────
                llm_type = llm_output.get("type") if isinstance(llm_output, dict) else None

                # ── Text response — reasoning complete ────────────────────────
                if llm_type == "text":
                    text = llm_output.get("text")
                    text = text if isinstance(text, str) else ""
                    self._conversation_context_service.append_turn(
                        identity, "assistant", text
                    )
                    self._trace("reasoning_complete", identity, {
                        "termination_reason": "text_response",
                        "step": step + 1,
                    })
                    return {
                        "success": True,
                        "type":    "text",
                        "message": text,
                        "data":    None,
                        "tool":    None,
                    }

                # ── Tool call — execute and loop ──────────────────────────────
                if llm_type == "tool_call":
                    tool_name = llm_output.get("tool_name")
                    if not isinstance(tool_name, str) or not tool_name.strip():
                        self._trace("reasoning_complete", identity, {
                            "termination_reason": "error",
                            "step": step + 1,
                        })
                        return {
                            "success": False,
                            "type":    "error",
                            "message": "Invalid tool call",
                            "data":    None,
                            "tool":    None,
                        }
                    tool_name = tool_name.strip()
                    params = llm_output.get("params")
                    params = params if isinstance(params, dict) else {}

                    # ── LoopGuard: tool repeat check ──────────────────────────
                    if not guard.tool_allowed(tool_name):
                        self._trace("reasoning_complete", identity, {
                            "termination_reason": "tool_repeat_limit",
                            "step": step + 1,
                        })
                        return {
                            "success": False,
                            "type":    "error",
                            "message": "I was unable to complete the request.",
                            "data":    None,
                            "tool":    None,
                        }

                    # ── ToolCallValidator ─────────────────────────────────────
                    if self._tool_call_validator is not None:
                        # Normalize before validation — coerce LLM formatting
                        params = self._tool_call_validator.normalize(
                            tool_name, params
                        )
                        validation = self._tool_call_validator.validate(
                            tool_name, params
                        )
                        if not validation.get("valid", True):
                            logger.warning(
                                "reasoning_engine: invalid tool call "
                                "tool=%s reason=%s step=%d",
                                tool_name, validation.get("reason"), step + 1,
                            )
                            continue

                    # Trace: tool_call
                    self._trace("reasoning_tool_call", identity, {
                        "tool_name": tool_name,
                        "params":    params,
                        "step":      step + 1,
                    })

                    # Execute tool
                    tool_result = self._tool_executor.execute(
                        tool_name=tool_name,
                        params=params,
                        context={"identity": identity},
                    )
                    tool_result = tool_result if isinstance(tool_result, dict) else {}

                    # ── LoopGuard: tool failure + global failure ──────────────
                    if not tool_result.get("success", True):
                        guard.record_tool_failure(tool_name)

                        if not guard.tool_failure_allowed(tool_name):
                            self._trace("reasoning_complete", identity, {
                                "termination_reason": "tool_failure_limit",
                                "step": step + 1,
                            })
                            return {
                                "success": False,
                                "type": "error",
                                "message": "I was unable to complete the request.",
                                "data": None,
                                "tool": None,
                            }

                        if not guard.record_failure():
                            self._trace("reasoning_complete", identity, {
                                "termination_reason": "global_failure_limit",
                                "step": step + 1,
                            })
                            return {
                                "success": False,
                                "type": "error",
                                "message": "I was unable to complete the request.",
                                "data": None,
                                "tool": None,
                            }

                    else:
                        guard.record_tool_call(tool_name)

                    # Trace: tool_result
                    self._trace("reasoning_tool_result", identity, {
                        "tool_name": tool_name,
                        "success":   tool_result.get("success"),
                        "message":   tool_result.get("message"),
                        "step":      step + 1,
                    })

                    # Build and append observation
                    msg = tool_result.get("message")
                    result_summary = msg if isinstance(msg, str) and msg else "completed"
                    observation = f"Observation: tool {tool_name} → {result_summary}"

                    self._conversation_context_service.append_turn(
                        identity, "assistant", observation
                    )

                    # Trace: observation_appended
                    self._trace("reasoning_observation", identity, {
                        "observation": observation,
                        "step":        step + 1,
                    })

                    # Last step — return tool result directly
                    if step + 1 >= self._max_steps:
                        self._trace("reasoning_complete", identity, {
                            "termination_reason": "step_limit",
                            "step": step + 1,
                        })
                        self._conversation_context_service.append_turn(
                            identity, "assistant",
                            "I was unable to complete the request."
                        )
                        return {
                            "success": False,
                            "type":    "error",
                            "message": "I was unable to complete the request.",
                            "data":    None,
                            "tool":    None,
                        }

                    # Continue loop — prompt rebuilt at top of next iteration
                    continue

                # ── Unknown type ──────────────────────────────────────────────
                logger.warning(
                    "reasoning_engine: unknown llm output type: %s", llm_type
                )
                self._trace("reasoning_complete", identity, {
                    "termination_reason": "error",
                    "step": step + 1,
                })
                return {
                    "success": False,
                    "type":    "error",
                    "message": "Invalid LLM output",
                    "data":    None,
                    "tool":    None,
                }

            # ── Step limit reached ────────────────────────────────────────────
            return {
                "success": False,
                "type":    "error",
                "message": "I was unable to complete the request.",
                "data":    None,
                "tool":    None,
            }

        except Exception as e:
            logger.warning("reasoning_engine: reason failed: %s", str(e))
            return {
                "success": False,
                "type":    "error",
                "message": "Reasoning failed",
                "data":    None,
                "tool":    None,
            }

    def _trace(self, step_name: str, identity, data: dict) -> None:
        """
        Fire-and-forget trace. Never raises.
        Uses execution_trace_service singleton directly.
        """
        try:
            from app.core.observability.execution_trace_service import (
                execution_trace_service,
            )
            execution_id = getattr(identity, "user_id", "unknown")
            execution_trace_service.log_step(execution_id, step_name, data)
        except Exception:
            pass