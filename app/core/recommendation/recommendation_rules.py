"""
app/core/recommendation/recommendation_rules.py

Phase 21 — Recommendation Engine

Pure heuristic functions that derive recommendation signals
from memory_context and behavior_profile.
No database access. No side effects. Stateless.
"""

from collections import Counter
from app.core.behavior.behavior_types import UserBehaviorProfile


# ── Constants ──────────────────────────────────────────────────────────────────
FAVORITE_ITEM_MIN_ORDERS = 2
FAVORITE_SHOP_MIN_VISITS = 3


def detect_favorite_item(memory_context: dict) -> dict | None:
    """
    Flatten order["items"] from recent_orders.
    Count item name frequency.
    Return highest frequency item if count >= FAVORITE_ITEM_MIN_ORDERS.
    Returns None if no pattern found.
    Never raises.
    """
    try:
        if not isinstance(memory_context, dict):
            return None

        orders = memory_context.get("recent_orders") or []
        if not isinstance(orders, list) or not orders:
            return None

        counts = Counter()
        for order in orders:
            if not isinstance(order, dict):
                continue
            items = order.get("items")
            if not isinstance(items, list):
                continue
            for item in items:
                if not isinstance(item, dict):
                    continue
                name = item.get("name")
                if isinstance(name, str) and name.strip():
                    counts[name.strip()] += 1

        if not counts:
            return None

        top_item, top_count = counts.most_common(1)[0]
        if top_count >= FAVORITE_ITEM_MIN_ORDERS:
            return {"type": "favorite_item", "value": top_item}

        return None

    except Exception:
        return None


def detect_favorite_shop(behavior_profile: UserBehaviorProfile | None) -> dict | None:
    """
    Read favorite_shop from behavior_profile.
    Returns recommendation dict if present else None.
    Never raises.
    """
    try:
        if behavior_profile is None:
            return None
        shop = behavior_profile.favorite_shop
        if isinstance(shop, str) and shop.strip():
            return {"type": "favorite_shop", "value": shop.strip()}
        return None

    except Exception:
        return None


def detect_cuisine_recommendation(
    behavior_profile: UserBehaviorProfile | None,
) -> dict | None:
    """
    Read first cuisine preference from behavior_profile.
    Returns recommendation dict if present else None.
    Never raises.
    """
    try:
        if behavior_profile is None:
            return None
        cuisines = behavior_profile.cuisine_preferences
        if isinstance(cuisines, tuple) and cuisines:
            return {"type": "cuisine_preference", "value": cuisines[0]}
        return None

    except Exception:
        return None