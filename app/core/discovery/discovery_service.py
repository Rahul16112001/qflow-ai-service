"""
DiscoveryService — Phase 7

Responsibility:
- Search marketplace for shops carrying an item
- Normalize shop data for ranking
- Return ranked shop list

Never raises. All failures return [].
"""

import logging
from app.config import config

logger = logging.getLogger("discovery_service")


class DiscoveryService:

    def __init__(self, marketplace_adapter, shop_ranker):
        self.marketplace_adapter = marketplace_adapter
        self.shop_ranker = shop_ranker

    def discover(self, domain: str, item: str) -> list:

        if not domain or not item:
            return []

        results = self.marketplace_adapter.search(domain=domain, item=item)

        if not results:
            return []

        normalized = []

        for shop in results:
            if not isinstance(shop, dict):
                continue

            normalized_shop = self._normalize_shop(shop)

            if normalized_shop:
                normalized.append(normalized_shop)

        if not normalized:
            return []

        return self.shop_ranker.rank(normalized)[:config.DISCOVERY_MAX_SHOPS]

    def _normalize_shop(self, shop: dict):

        products = shop.get("products", [])

        prep_times = [
            p.get("prep_time")
            for p in products
            if isinstance(p.get("prep_time"), (int, float))
        ]

        prices = [
            p.get("price")
            for p in products
            if isinstance(p.get("price"), (int, float))
        ]

        eta_minutes = max(prep_times) if prep_times else None
        price_estimate = min(prices) if prices else None

        shop_id = shop.get("shop_id")
        shop_name = shop.get("shop_name")

        if not shop_id or not shop_name:
            logger.warning("discovery_service: shop missing id or name — skipped")
            return None

        return {
            "shop_id": shop_id,
            "shop_name": shop_name,
            "eta_minutes": eta_minutes,
            "price_estimate": price_estimate
        }


__all__ = ["DiscoveryService"]