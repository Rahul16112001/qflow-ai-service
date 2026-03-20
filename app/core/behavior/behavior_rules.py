"""
app/core/behavior/behavior_rules.py

Phase 18 — Behavioral Intelligence

Pure heuristic functions that derive behavior signals
from raw memory data.
No database access. No side effects. Stateless.
"""

from collections import Counter
from typing import Tuple
from datetime import datetime, timezone


# ── Constants ─────────────────────────────────────────────────────────────────
# MIN_BEHAVIOR_INTERACTIONS removed — threshold belongs in BehaviorService only
FAVORITE_SHOP_MIN_VISITS  = 3
FAVORITE_ITEM_MIN_ORDERS  = 2


def detect_shop_affinity(orders: list) -> str | None:
    """
    Count shop_id frequency in orders.
    Return shop_id with highest count
    if count >= FAVORITE_SHOP_MIN_VISITS else None.
    Never raises.
    """
    try:
        if not isinstance(orders, list) or not orders:
            return None

        counts = Counter()
        for order in orders:
            if not isinstance(order, dict):
                continue
            shop_id = order.get("shop_id")
            if isinstance(shop_id, str) and shop_id:
                counts[shop_id] += 1

        if not counts:
            return None

        top_shop, top_count = counts.most_common(1)[0]
        return top_shop if top_count >= FAVORITE_SHOP_MIN_VISITS else None

    except Exception:
        return None


def detect_item_preferences(orders: list) -> Tuple[str, ...]:
    """
    Flatten all items from all orders.
    Count item name frequency.
    Return tuple of items with count >= FAVORITE_ITEM_MIN_ORDERS
    sorted by frequency descending.
    Max 5 items.
    Never raises.
    """
    try:
        if not isinstance(orders, list) or not orders:
            return ()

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
            return ()

        result = [
            name for name, count in counts.most_common()
            if count >= FAVORITE_ITEM_MIN_ORDERS
        ]
        return tuple(result[:5])

    except Exception:
        return ()


def detect_cuisine_preferences(preferences: list) -> Tuple[str, ...]:
    """
    Look for memory_type="cuisine" in preferences list.
    Parse value — may be comma separated.
    Return as tuple.
    Returns () if none found.
    Never raises.
    """
    try:
        if not isinstance(preferences, list) or not preferences:
            return ()

        cuisines = []
        for pref in preferences:
            if not isinstance(pref, dict):
                continue
            if pref.get("memory_type") != "cuisine":
                continue
            value = pref.get("value")
            if not isinstance(value, str) or not value.strip():
                continue
            for cuisine in value.split(","):
                cuisine = cuisine.strip()
                if cuisine:
                    cuisines.append(cuisine)

        return tuple(dict.fromkeys(cuisines))

    except Exception:
        return ()


def detect_price_preference(preferences: list) -> str | None:
    """
    Look for memory_type="price_sensitivity" in preferences.
    Return value if found else None.
    Never raises.
    """
    try:
        if not isinstance(preferences, list) or not preferences:
            return None

        for pref in preferences:
            if not isinstance(pref, dict):
                continue
            if pref.get("memory_type") != "price_sensitivity":
                continue
            value = pref.get("value")
            if isinstance(value, str) and value.strip():
                return value.strip()

        return None

    except Exception:
        return None


def detect_preferred_time(behaviors: list) -> str | None:
    """
    Look for order_placed events in behaviors.
    Extract hour from created_at Unix timestamps.
    If 60%+ orders cluster in same 6-hour window:
        return "morning" | "afternoon" | "evening" | "night"
    Return None if no pattern.
    Never raises.

    Windows:
        morning   — 06:00 to 11:59
        afternoon — 12:00 to 17:59
        evening   — 18:00 to 23:59
        night     — 00:00 to 05:59
    """
    try:
        if not isinstance(behaviors, list) or not behaviors:
            return None

        window_counts = Counter({
            "morning":   0,
            "afternoon": 0,
            "evening":   0,
            "night":     0,
        })

        total = 0
        for b in behaviors:
            if not isinstance(b, dict):
                continue
            if b.get("event_type") != "order_placed":
                continue
            created_at = b.get("created_at")
            if not isinstance(created_at, (int, float)):
                continue

            hour = datetime.fromtimestamp(created_at, tz=timezone.utc).hour
            total += 1

            if 6 <= hour <= 11:
                window_counts["morning"] += 1
            elif 12 <= hour <= 17:
                window_counts["afternoon"] += 1
            elif 18 <= hour <= 23:
                window_counts["evening"] += 1
            else:
                window_counts["night"] += 1

        if total == 0:
            return None

        top_window, top_count = window_counts.most_common(1)[0]
        return top_window if (top_count / total) >= 0.6 else None

    except Exception:
        return None


def count_interactions(orders: list, behaviors: list) -> int:
    """
    Return total len(orders) + len(behaviors).
    Used by BehaviorService to check threshold.
    Never raises.
    """
    try:
        order_count    = len(orders)    if isinstance(orders, list)    else 0
        behavior_count = len(behaviors) if isinstance(behaviors, list) else 0
        return order_count + behavior_count
    except Exception:
        return 0