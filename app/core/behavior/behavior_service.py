"""
app/core/behavior/behavior_service.py

Phase 18 — Behavioral Intelligence

Orchestrates cache lookup → profile build → cache store.
Single public method: get_profile(identity, memory_context) → UserBehaviorProfile | None
"""

import logging

from app.core.behavior.behavior_types        import UserBehaviorProfile
from app.core.behavior.behavior_profile_builder import BehaviorProfileBuilder
from app.core.behavior.behavior_profile_cache   import BehaviorProfileCache

logger = logging.getLogger("behavior_service")


class BehaviorService:
    """
    Orchestrates behavioral profile resolution.

    Flow:
        1. Check cache → return if hit
        2. Build profile from memory_context via BehaviorProfileBuilder
        3. Check interaction threshold
        4. Cache and return profile if above threshold
        5. Return None if below threshold

    Injected via bootstrap. Singleton.
    """

    def __init__(
        self,
        builder:          BehaviorProfileBuilder,
        cache:            BehaviorProfileCache,
        min_interactions: int = 5,
    ) -> None:
        """
        Args:
            builder:          BehaviorProfileBuilder instance
            cache:            BehaviorProfileCache instance
            min_interactions: Minimum interaction count to return a profile
        """
        if not isinstance(builder, BehaviorProfileBuilder):
            raise ValueError("BehaviorService requires BehaviorProfileBuilder")

        if not isinstance(cache, BehaviorProfileCache):
            raise ValueError("BehaviorService requires BehaviorProfileCache")

        self._builder = builder
        self._cache = cache
        self._min_interactions = (
            min_interactions if isinstance(min_interactions, int) and min_interactions > 0 else 5
        )

        logger.info(
            "behavior_service: initialized with min_interactions=%d",
            self._min_interactions,
        )

    def get_profile(
        self,
        identity,
        memory_context: dict,
    ) -> UserBehaviorProfile | None:
        """
        Resolve behavior profile for identity.

        Args:
            identity:       UserIdentity — provides user_id for cache key
            memory_context: Dict from MemoryRetriever.retrieve()

        Returns:
            UserBehaviorProfile if interaction count >= min_interactions
            None otherwise.
            Never raises.
        """
        try:
            user_id = getattr(identity, "user_id", None)
            if not isinstance(user_id, str) or not user_id:
                logger.warning(
                    "behavior_service: get_profile called with "
                    "invalid identity — no user_id"
                )
                return None

            # Step 1 — cache lookup
            cached = self._cache.get(user_id)
            if cached is not None:
                logger.debug(
                    "behavior_service: cache hit for user_id=%s", user_id
                )
                return cached

            # Step 2 — build profile
            profile, interaction_count = self._builder.build(memory_context)
            if not isinstance(profile, UserBehaviorProfile):
               return None

            # Step 3 — threshold check
            if interaction_count < self._min_interactions:
                logger.debug(
                    "behavior_service: below threshold for user_id=%s "
                    "interactions=%d min=%d",
                    user_id, interaction_count, self._min_interactions,
                )
                return None

            # Step 4 — cache and return
            self._cache.set(user_id, profile)
            logger.debug(
                "behavior_service: profile built and cached for "
                "user_id=%s interactions=%d",
                user_id, interaction_count,
            )
            return profile

        except Exception as e:
            logger.warning(
                "behavior_service: get_profile failed for "
                "user_id=%s: %s",
                getattr(identity, "user_id", "unknown"), str(e),
            )
            return None

    def build_prompt_block(self, profile: UserBehaviorProfile) -> str:  
        """  
        Convert UserBehaviorProfile into formatted prompt string.  
        Only includes fields that are not None/empty.  
        Returns "" if profile is None or all fields empty.  
        Pure — no side effects. Never raises.  
        """  
        try:  
            if profile is None:  
                return ""  
  
            lines = []  
  
            if profile.favorite_shop:  
                lines.append(f"favorite_shop: {profile.favorite_shop}")  
  
            if profile.favorite_items:  
                items_str = ", ".join(profile.favorite_items)  
                lines.append(f"favorite_items: {items_str}")  
  
            if profile.cuisine_preferences:  
                cuisine_str = ", ".join(profile.cuisine_preferences)  
                lines.append(f"cuisine_preferences: {cuisine_str}")  
  
            if profile.price_preference:  
                lines.append(f"price_preference: {profile.price_preference}")  
  
            if profile.preferred_order_time:  
                lines.append(f"preferred_time: {profile.preferred_order_time}")  
  
            if not lines:  
                return ""  
  
            return (  
                "[User Behavior]\n"  
                + "\n".join(lines)  
                + "\n[End User Behavior]"  
            )  
  
        except Exception as e:  
            logger.warning(  
                "behavior_service: build_prompt_block failed: %s", str(e)  
            )  
            return ""  
  
    def invalidate(self, identity) -> None:
        """
        Invalidate cached profile for identity.
        Called by MemoryWriter after saving new behavior.
        Never raises.
        """
        try:
            self._cache.invalidate_by_identity(identity)
            logger.debug(
                "behavior_service: invalidated cache for "
                "user_id=%s",
                getattr(identity, "user_id", "unknown"),
            )
        except Exception as e:
            logger.warning(
                "behavior_service: invalidate failed: %s", str(e)
            )