"""
app/core/delivery/delivery_selector.py

Phase 9.10 — DeliverySelector

Pure function. No I/O. No HTTP. No DB.
Input:  delivery_options list
Output: selected delivery option dict or None

Scoring rule (locked):
  score = (price * DELIVERY_COST_WEIGHT) + (eta_minutes * DELIVERY_ETA_WEIGHT)
  lowest score wins

Tiebreak:
  prefer SHOP_RIDER over QFLOW_RIDER — cheaper for platform
  sort is deterministic — not dependent on list order

🔒 RULES:
- Never raises — returns None if no options
- Returns dict always on valid input
- Pure function — no side effects
- Scores must not be recomputed between DeliveryCapabilityService and here
"""

import logging
import math

logger = logging.getLogger("delivery_selector")


def select_delivery_option(delivery_options: list) -> dict | None:
    """
    Select best delivery option from scored list.

    Args:
        delivery_options: List of option dicts — each must have:
                          type, estimated_price, estimated_eta_minutes, score

    Returns:
        Selected option dict, or None if no valid options

    Never raises — returns None on failure.
    """
    try:
        if not delivery_options:
            return None

        # ── 1. Filter valid options — must be finite ──────────────────────────
        valid = [
            o for o in delivery_options
            if isinstance(o, dict)
            and isinstance(o.get("score"), (int, float))
            and math.isfinite(o["score"])
            and isinstance(o.get("estimated_price"), (int, float))
            and isinstance(o.get("estimated_eta_minutes"), (int, float))
        ]

        if not valid:
            return None

        # ── 2. Find lowest score ──────────────────────────────────────────────
        min_score = min(o["score"] for o in valid)

        # ── 3. Collect tied options — float tolerance safe ────────────────────
        tied = [o for o in valid if abs(o["score"] - min_score) < 1e-6]

        # ── 4. Tiebreak — prefer SHOP_RIDER, deterministic sort ───────────────
        type_priority = {"SHOP_RIDER": 0, "QFLOW_RIDER": 1}
        tied.sort(
            key=lambda o: (
                type_priority.get(o.get("type"), 99),
                o.get("estimated_price", float("inf")),
                o.get("estimated_eta_minutes", float("inf")),
            )
        )
        return tied[0]

    except Exception as e:
        logger.warning(
            "delivery_selector: select failed: %s", str(e)
        )
        return None
