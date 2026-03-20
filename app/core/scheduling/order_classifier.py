"""
app/core/scheduling/order_classifier.py

Phase 8.3 — OrderClassifier

Pure function. No I/O. No HTTP. No DB.
Input:  slots dict + shop_capabilities dict + config
Output: dict with order_type, prep_time_minutes, target_ready_time

🔒 RULES:
- Never raises
- target_ready_time is unix timestamp (float) — not a string
- prep_time derived from items, multiplied by shop capability
- delivery_type drives order_type classification
"""

import logging
from app.core.time.time_service import time_service

logger = logging.getLogger("order_classifier")


def classify_order(slots: dict, shop_capabilities: dict, config, travel_time_minutes: float = None) -> dict:
    """
    Classify order and compute target_ready_time.

    Args:
        slots:             Slot dict — must contain items, delivery_type
        shop_capabilities: Shop capability dict — must contain prep_time_multiplier
        config:            App config — must have DEFAULT_RIDER_TRAVEL_TIME

    Returns:
        {
            "order_type":        str,   # DELIVERY | PICKUP | DINE_IN | NORMAL_ORDER
            "prep_time_minutes": int,   # computed prep time in minutes
            "target_ready_time": float  # unix timestamp
        }

    Never raises — failures return safe defaults.
    """
    try:
        # ── 1. Compute prep_time ─────────────────────────────────────────────

        items = slots.get("items") or []
        prep_values = [
            item.get("prep_time", 15)
            for item in items
            if isinstance(item, dict)
        ]
        raw_prep = max(prep_values) if prep_values else 15

        multiplier = shop_capabilities.get("prep_time_multiplier", 1.0)
        prep_time = max(1, int(round(raw_prep * multiplier)))

        # ── 2. Classify order_type ───────────────────────────────────────────

        delivery_type = (slots.get("delivery_type") or "").lower()

        if delivery_type == "dine_in":
            order_type = "DINE_IN"
            travel_time = 0
        elif delivery_type == "delivery":
            order_type = "DELIVERY"
            travel_time = travel_time_minutes if travel_time_minutes is not None else config.DEFAULT_RIDER_TRAVEL_TIME
        elif delivery_type == "pickup":
            order_type = "PICKUP"
            travel_time = 0
        else:
            order_type = "NORMAL_ORDER"
            travel_time = 0

        # ── 3. Compute target_ready_time (unix timestamp) ────────────────────

        now = time_service.now().timestamp()
        target_ready_time = now + ((prep_time + travel_time) * 60)

        # ── 4. Validate scheduled_time if present ─────────────────────────────
        scheduled_time = slots.get("scheduled_time")
        if scheduled_time is not None:
            travel_time = slots.get("travel_time_minutes", 0)
            if not isinstance(travel_time, (int, float)):
                travel_time = 0
            minimum_possible = now + ((prep_time + travel_time) * 60)
            if scheduled_time < now:
                return {
                    "valid": False,
                    "reason": "SCHEDULED_TIME_IN_PAST",
                    "order_type": order_type,
                    "prep_time_minutes": prep_time,
                    "target_ready_time": target_ready_time,
                }
            if scheduled_time < minimum_possible:
                minimum_minutes = int((minimum_possible - now) / 60) + 1
                return {
                    "valid": False,
                    "reason": "SCHEDULED_TIME_TOO_SOON",
                    "minimum_minutes": minimum_minutes,
                    "order_type": order_type,
                    "prep_time_minutes": prep_time,
                    "target_ready_time": target_ready_time,
                }

        # ── 5. Return result ─────────────────────────────────────────────────

        return {
            "valid": True,
            "order_type": order_type,
            "prep_time_minutes": prep_time,
            "target_ready_time": target_ready_time,
        }

    except Exception as e:
        logger.warning("order_classifier: classify_order failed: %s", str(e))

        # Safe default — 15 min from now, NORMAL_ORDER
        return {
            "valid": True,
            "order_type": "NORMAL_ORDER",
            "prep_time_minutes": 15,
            "target_ready_time": time_service.now().timestamp() + (15 * 60),
        }
