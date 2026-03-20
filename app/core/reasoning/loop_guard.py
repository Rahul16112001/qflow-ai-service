"""
app/core/reasoning/loop_guard.py

Phase 22A — System Hardening

Supplements ReasoningEngine loop with safety checks.
Does NOT control the loop — for loop in ReasoningEngine is authoritative.
Adds: tool repeat limit, tool failure limit, execution time limit.

🔒 RULES:
- Never raises — all methods return bool
- Instantiated fresh per reason() call — not singleton
- config.MAX_REASONING_STEPS is authoritative — LoopGuard does not redefine it
"""

import time
import logging
from collections import defaultdict

logger = logging.getLogger("loop_guard")


class LoopGuard:
    """
    Safety guard for ReasoningEngine reasoning loop.

    Instantiated once per reason() call.
    Tracks tool usage, failures, and elapsed time.
    Supplements the for loop — does not replace it.
    """

    def __init__(
        self,
        max_tool_repeats:   int = 3,
        max_tool_failures:  int = 2,
        max_execution_time: int = 20,
    ) -> None:
        """
        Args:
            max_tool_repeats:   Max times same tool can be called in one loop
            max_tool_failures:  Max failures allowed for same tool
            max_execution_time: Max seconds allowed for full reasoning loop
        """
        self._max_tool_repeats   = max_tool_repeats   if isinstance(max_tool_repeats, int)   and max_tool_repeats   > 0 else 3
        self._max_tool_failures  = max_tool_failures  if isinstance(max_tool_failures, int)  and max_tool_failures  > 0 else 2
        self._max_execution_time = max_execution_time if isinstance(max_execution_time, int) and max_execution_time > 0 else 10

        self._tool_counts:   dict[str, int] = defaultdict(int)
        self._tool_failures: dict[str, int] = defaultdict(int)
        self._start_time:    float          = time.monotonic()
        self._failures:      int            = 0

    def tool_allowed(self, tool_name: str) -> bool:
        """
        Return True if tool_name has not exceeded max_tool_repeats.
        Call BEFORE executing tool.
        Never raises.
        """
        try:
            if not isinstance(tool_name, str) or not tool_name:
                return True
            allowed = (self._tool_counts[tool_name] + 1) <= self._max_tool_repeats
            if not allowed:
                logger.warning(
                    "loop_guard: tool_allowed=False tool=%s count=%d max=%d",
                    tool_name,
                    self._tool_counts[tool_name],
                    self._max_tool_repeats,
                )
            return allowed
        except Exception:
            return True

    def record_tool_call(self, tool_name: str) -> None:
        """
        Increment tool call count.
        Call AFTER executing tool successfully.
        Never raises.
        """
        try:
            if isinstance(tool_name, str) and tool_name:
                self._tool_counts[tool_name] += 1
        except Exception:
            pass

    def tool_failure_allowed(self, tool_name: str) -> bool:
        """
        Return True if tool_name has not exceeded max_tool_failures.
        Call AFTER a tool returns success=False.
        Never raises.
        """
        try:
            if not isinstance(tool_name, str) or not tool_name:
                return True
            allowed = (self._tool_failures[tool_name] + 1) <= self._max_tool_failures
            if not allowed:
                logger.warning(
                    "loop_guard: tool_failure_allowed=False tool=%s failures=%d max=%d",
                    tool_name,
                    self._tool_failures[tool_name],
                    self._max_tool_failures,
                )
            return allowed
        except Exception:
            return True
        
    def record_failure(self) -> bool:
        """
        Track global failures across all tools.
        Return True if within allowed limit.
        Never raises.
        """
        try:
            if not hasattr(self, "_failures"):
                self._failures = 0

            self._failures += 1
            return self._failures <= 3
        except Exception:
            return True
        
    def record_tool_failure(self, tool_name: str) -> None:
        """
        Increment tool failure count.
        Call AFTER tool returns success=False.
        Never raises.
        """
        try:
            if isinstance(tool_name, str) and tool_name:
                self._tool_failures[tool_name] += 1
        except Exception:
            pass

    def time_allowed(self) -> bool:
        """
        Return True if elapsed time is within max_execution_time.
        Call at start of every loop iteration.
        Never raises.
        """
        try:
            elapsed = time.monotonic() - self._start_time
            allowed = elapsed < self._max_execution_time
            if not allowed:
                logger.warning(
                    "loop_guard: time_allowed=False elapsed=%.2fs max=%ds",
                    elapsed,
                    self._max_execution_time,
                )
            return allowed
        except Exception:
            return True


__all__ = ["LoopGuard"]