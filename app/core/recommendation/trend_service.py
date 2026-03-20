"""
app/core/recommendation/trend_service.py

Phase 21 — Recommendation Engine

Returns trending marketplace items.
Internal to RecommendationService only.
PromptBuilder must NOT call this directly.

Phase 22 debt:
  Replace static mock with live data from:
  - learning pipeline
  - catalog analytics
  - marketplace trending API
"""

import logging

logger = logging.getLogger("trend_service")


class TrendService:
    """
    Provides trending item signals.

    Internal to RecommendationService — never injected elsewhere.
    Singleton created in bootstrap via RecommendationService.

    Phase 22 debt: integrate with live marketplace data.
    """

    def get_trending_items(self) -> list:
        """
        Return list of trending item recommendation dicts.

        Returns:
            list of {"type": "trending_item", "value": str}
            Returns [] on any failure.
            Never raises.

        # MOCK — Phase 22 debt: replace with live catalog/learning data
        """
        try:
            return [
                {"type": "trending_item", "value": "Veg Supreme Pizza"},
            ]
        except Exception as e:
            logger.warning("trend_service: get_trending_items failed: %s", str(e))
            return []


__all__ = ["TrendService"]