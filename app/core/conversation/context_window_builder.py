"""
app/core/conversation/context_window_builder.py

Phase 12.8 — Context Window Builder

Builds LLM context object from raw system state.
Pure function — no storage, no side effects, no imports from system.

Conversation history turn structure:
      {"role": "user" | "assistant", "content": str}

🔒 RULES:
- Pure function — no class, no system imports
- Never raises — returns minimal dict on failure
- max_turns enforced via history[-max_turns:]
"""


def build_context_window(
    execution_id,
    slots,
    conversation_history,
    max_turns=10,
) -> dict:
    """
    Build LLM-readable context object from raw system state.

    Args:
        execution_id:         Current execution identifier or None
        slots:                Current slot dict or None
        conversation_history: List of turn dicts or None
        max_turns:            Max turns to include (default 10)

    Returns:
        {
            "execution_id":         str or None,
            "conversation_history": list of last N turns,
            "active_order":         slots["order"] or None
            "active_shop":          slots["shop_id"] or None,
            "slots":                dict
        }

    Never raises — returns minimal dict on failure.
    """
    try:
        # ── Normalize inputs ──────────────────────────────────────────────────
        slots = slots if isinstance(slots, dict) else {}
        history = conversation_history if isinstance(conversation_history, list) else []
        max_turns = max(1, int(max_turns))
        execution_id = execution_id if isinstance(execution_id, str) else None

        # ── Filter + trim history ─────────────────────────────────────────────
        history = [
            t for t in history
            if isinstance(t, dict) and "role" in t and "content" in t
        ]
        history = list(history[-max_turns:])

        # ── Assemble context ──────────────────────────────────────────────────
        return {
            "execution_id":         execution_id,
            "conversation_history": history,
            "active_order":         slots.get("order"),
            "active_shop":          slots.get("shop_id"),
            "slots":                slots,
        }

    except Exception:
        return {
            "execution_id":         None,
            "conversation_history": [],
            "active_order":         None,
            "active_shop":          None,
            "slots":                {},
        }