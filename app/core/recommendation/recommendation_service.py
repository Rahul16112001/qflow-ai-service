"""
app/core/recommendation/recommendation_service.py

Phase 21 — Recommendation Engine

Combines signals from recommendation rules and trend service.
Returns capped list of recommendation hints for PromptBuilder.

Constraints:
- DO NOT access repositories
- DO NOT call MemoryRetriever
- USE memory_context passed from PromptBuilder
- TrendService is internal — never exposed outside
"""

import logging
from app.core.behavior.behavior_types import UserBehaviorProfile
from app.core.recommendation.recommendation_rules import (
    detect_favorite_item,
    detect_favorite_shop,
    detect_cuisine_recommendation,
)
from app.core.recommendation.trend_service import TrendService

logger = logging.getLogger("recommendation_service")


class RecommendationService:
    """
    Combines memory signals, behavior profile, and trends
    into a capped list of recommendation hints.

    Singleton created in bootstrap.
    Injected into PromptBuilder only.
    """

    MAX_RECOMMENDATIONS = 3

    def __init__(self, trend_service: TrendService) -> None:
        """
        Args:
            trend_service: TrendService instance — internal only
        """
        if not isinstance(trend_service, TrendService):
            raise ValueError(
                "RecommendationService requires TrendService"
            )
        self._trend_service = trend_service
        logger.info("recommendation_service: initialized")

    def get_recommendations(
        self,
        memory_context: dict,
        behavior_profile: UserBehaviorProfile | None,
    ) -> list:
        """
        Generate recommendation hints from available signals.

        Args:
            memory_context:   Dict from MemoryRetriever — passed by PromptBuilder
            behavior_profile: UserBehaviorProfile | None — from BehaviorService

        Returns:
            list of {"type": str, "value": str} — capped at MAX_RECOMMENDATIONS
            Returns [] on any failure.
            Never raises.
        """
        try:
            if not isinstance(memory_context, dict):
                memory_context = {}

            recommendations = []

            # ── 1. Favorite item from memory_context ──────────────────────────
            favorite_item = detect_favorite_item(memory_context)
            if favorite_item is not None:
                recommendations.append(favorite_item)

            if len(recommendations) >= self.MAX_RECOMMENDATIONS:
                return recommendations[:self.MAX_RECOMMENDATIONS]

            # ── 2. Favorite shop from behavior_profile ────────────────────────
            favorite_shop = detect_favorite_shop(behavior_profile)
            if favorite_shop is not None:
                recommendations.append(favorite_shop)

            if len(recommendations) >= self.MAX_RECOMMENDATIONS:
                return recommendations[:self.MAX_RECOMMENDATIONS]

            # ── 3. Cuisine preference from behavior_profile ───────────────────
            cuisine = detect_cuisine_recommendation(behavior_profile)
            if cuisine is not None:
                recommendations.append(cuisine)

            if len(recommendations) >= self.MAX_RECOMMENDATIONS:
                return recommendations[:self.MAX_RECOMMENDATIONS]

            # ── 4. Trending items — fill remaining slots ──────────────────────
            if len(recommendations) < self.MAX_RECOMMENDATIONS:
                try:
                    trending = self._trend_service.get_trending_items()
                    if isinstance(trending, list):
                        for item in trending:
                            if len(recommendations) >= self.MAX_RECOMMENDATIONS:
                                break
                            if isinstance(item, dict) and item.get("type") and item.get("value"):
                                recommendations.append(item)
                except Exception as te:
                    logger.warning(
                        "recommendation_service: trend_service failed: %s",
                        str(te),
                    )

            return recommendations[:self.MAX_RECOMMENDATIONS]

        except Exception as e:
            logger.warning(
                "recommendation_service: get_recommendations failed: %s",
                str(e),
            )
            return []


__all__ = ["RecommendationService"]