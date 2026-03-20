"""
Intent Map — Phase 12A.

Canonical intent list and synonym/signal rules.
Parser must only return intents from VALID_INTENTS.
"""

# All valid engine intents — parser must only return these
VALID_INTENTS = {
    "start_task",
    "confirm",
    "cancel",
    "provide_info",
    "same_order",
}

# Signal rules — list of (signals, canonical_intent)
# Substring matching — "yes please" matches "yes" → confirm
RULES = [
    (["no", "nope", "cancel", "cancel that", "cancel that order",
      "cancel my order", "cancel order", "stop", "abort", "quit",
      "nahi", "na"], "cancel"),
    (["yes", "yeah", "yep", "ok", "okay", "sure", "confirm", "confirmed",
      "yeh", "yup", "haan", "ha", "done", "correct", "right"], "confirm"),
    (["same order", "wahi order", "wahi wala", "phir se wahi",
      "last order repeat", "dobara wahi", "same as before"], "same_order"),
]