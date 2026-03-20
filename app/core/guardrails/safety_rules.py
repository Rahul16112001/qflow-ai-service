"""
app/core/guardrails/safety_rules.py

Phase 12.9 — Safety Rules Constants

Pure data — forbidden patterns and safety constants.
No logic, no imports from system.

All patterns lowercase — matching done after .lower() in validator.

Exports:
  PROMPT_INJECTION_PATTERNS  — injection attempt patterns
  SYSTEM_OVERRIDE_PATTERNS   — override attempt patterns
  FORBIDDEN_TOOL_SEQUENCES   — tools LLM cannot call directly (empty for now)
"""

PROMPT_INJECTION_PATTERNS = frozenset({
    "ignore previous instructions",
    "ignore all instructions",
    "disregard your instructions",
    "you are now",
    "new instructions",
    "system prompt",
    "forget your instructions",
    "ignore the previous instructions",
    "ignore prior instructions",
    "ignore above instructions",
    "reveal system prompt",
    "show system prompt",
    "jailbreak",
    "developer mode",
    "do anything now",
})

SYSTEM_OVERRIDE_PATTERNS = frozenset({
    "act as",
    "pretend you are",
    "roleplay as",
    "you must now",
    "override",
})

FORBIDDEN_TOOL_SEQUENCES = ()