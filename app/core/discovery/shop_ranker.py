"""
app/core/discovery/shop_ranker.py
ShopRanker — Phase 7

Responsibility:
- Score and rank shops by ETA and price
- Return top 3 shops

Scoring formula (lower = better):
    score = (eta_minutes * 0.6) + (price_estimate * 0.4)

🔒 RULES:
- Pure function — no I/O, no HTTP, no logging, no side effects
- No dependencies on any other module
- Missing ETA → high penalty (ranks last)
- Missing price → high penalty (ranks last)
- Returns maximum 3 shops
"""

from app.config import config
PENALTY = 999999


class ShopRanker:
    """
    Ranks shops by ETA and price estimate.

    Pure stateless ranker.
    """

    def rank(self, shops: list) -> list:
        if not shops:
            return []

        def score(shop):
            eta = shop.get("eta_minutes")
            price = shop.get("price_estimate")
            eta_value = eta if isinstance(eta, (int, float)) else PENALTY
            price_value = price if isinstance(price, (int, float)) else PENALTY
            return (eta_value * config.DISCOVERY_ETA_WEIGHT) + (price_value * config.DISCOVERY_PRICE_WEIGHT)

        ranked = sorted(shops, key=score)

        return ranked[:config.DISCOVERY_MAX_SHOPS]


__all__ = ["ShopRanker"]