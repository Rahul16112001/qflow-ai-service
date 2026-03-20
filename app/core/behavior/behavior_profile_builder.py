"""
app/core/behavior/behavior_profile_builder.py

Phase 18 — Behavioral Intelligence

Converts memory_context dict → UserBehaviorProfile.
Pure transformation — no DB access, no caching, no identity.
"""

import logging

from app.core.behavior.behavior_types import UserBehaviorProfile
from app.core.behavior.behavior_rules import (
    detect_shop_affinity,
    detect_item_preferences,
    detect_cuisine_preferences,
    detect_price_preference,
    detect_preferred_time,
    count_interactions,
)

logger = logging.getLogger("behavior_profile_builder")


class BehaviorProfileBuilder:
    """
    Converts memory_context dict into UserBehaviorProfile.
    Pure transformer — no repository access, no caching.
    Singleton created in bootstrap.
    """

    def build(self, memory_context: dict) -> tuple[UserBehaviorProfile, int]:
        """
        Build behavior profile from memory context.

        Args:
            memory_context: Dict from MemoryRetriever.retrieve()

        Returns:
            tuple[UserBehaviorProfile, int] — profile and interaction count
            Returns (empty_profile, 0) on any failure.
            Never raises.
        """
        empty_profile = UserBehaviorProfile()

        try:
            # Step 1 — validate input
            if not isinstance(memory_context, dict):
                return empty_profile, 0

            # Step 2 — extract raw lists
            orders      = memory_context.get("recent_orders") or []
            preferences = memory_context.get("preferences")   or []
            behaviors   = memory_context.get("behaviors")     or []

            # Ensure all are lists — guard against malformed context
            orders      = orders      if isinstance(orders, list)      else []
            preferences = preferences if isinstance(preferences, list) else []
            behaviors   = behaviors   if isinstance(behaviors, list)   else []

            # Step 3 — count interactions
            interaction_count = count_interactions(orders, behaviors)

            # Step 4 — apply behavior rules
            favorite_shop        = detect_shop_affinity(orders)
            favorite_items       = detect_item_preferences(orders)
            cuisine_preferences  = detect_cuisine_preferences(preferences)
            price_preference     = detect_price_preference(preferences)
            preferred_order_time = detect_preferred_time(behaviors)

            # Step 5 — build and return
            profile = UserBehaviorProfile(
                favorite_shop=favorite_shop,
                favorite_items=favorite_items,
                cuisine_preferences=cuisine_preferences,
                price_preference=price_preference,
                preferred_order_time=preferred_order_time,
            )

            return profile, interaction_count

        except Exception as e:
            logger.warning(
                "behavior_profile_builder: build failed: %s", str(e)
            )
            return empty_profile, 0