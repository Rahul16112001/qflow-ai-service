"""
MarketplaceAdapter — Phase 5

Responsibility:
- Call Node marketplace search endpoint
- Return shop list for recovery strategy

Return contract (mirrors HTTPCatalogAdapter):
    List[dict] — marketplace reachable, results found (may be empty list)
    None       — infrastructure failure (timeout, 500, bad key, network error)

🔒 BOUNDARY RULES:
- No ranking logic here
- No filtering logic here
- No caching here
- Returns raw shop+product data only
- RecoveryService owns all strategy decisions

Layer boundary:
RecoveryService → MarketplaceAdapter → Node /internal/marketplace/search
"""

import logging
from typing import Optional

import httpx
from app.config import config
from app.core.resilience.circuit_breaker import CircuitBreaker, CircuitOpenError

logger = logging.getLogger("marketplace_adapter")


class MarketplaceAdapter:
    """
    HTTP adapter for Node marketplace search endpoint.

    Single responsibility: call endpoint, return raw results.
    No ranking. No filtering. No state.

    Return contract:
        List[dict] — success (may be empty if no shops found)
        None       — infrastructure failure (caller must not retry blindly)

    Injected into RecoveryService via bootstrap.
    """

    def __init__(self, base_url: str, internal_api_key: str, timeout: int = 5):
        """
        Args:
            base_url: Node backend base URL (e.g. "http://localhost:4000")
            internal_api_key: Internal API key for x-internal-key header
            timeout: Request timeout in seconds (default 5)
        """
        self.base_url = base_url.rstrip("/")
        self.internal_api_key = internal_api_key
        self.timeout = timeout
        self._breaker = CircuitBreaker(
            name="marketplace",
            failure_threshold=config.CIRCUIT_BREAKER_THRESHOLD,
            open_duration=config.CIRCUIT_BREAKER_OPEN_DURATION
        )

    def search(self, domain: str, item: str) -> Optional[list]:
        try:
            return self._breaker.call(self._fetch_search, domain, item)
        except CircuitOpenError:
            logger.warning("marketplace circuit open — returning None")
            return None

    def _fetch_search(self, domain: str, item: str) -> Optional[list]:
        """
        Search marketplace for shops carrying a specific item.

        Args:
            domain: Order domain (e.g. "food")
            item: Item name to search for (e.g. "burger")

        Returns:
            List[dict] — shops with matching products (may be empty)
            None       — infrastructure failure

        Each shop dict:
            {
                "shop_id": "...",
                "shop_name": "...",
                "products": [
                    {
                        "product_id": "...",
                        "name": "...",
                        "price": float or null,
                        "prep_time": int or null
                    }
                ]
            }
        """
        # Guard 1: missing API key
        if not self.internal_api_key:
            logger.warning("marketplace_adapter: missing internal_api_key — skipping search")
            return None

        # Guard 2: invalid params
        if not domain or not item:
            logger.warning(
                "marketplace_adapter: invalid search params domain=%s item=%s",
                domain, item
            )
            return None

        url = f"{self.base_url}/internal/marketplace/search"
        headers = {"x-internal-key": self.internal_api_key}
        params = {"domain": domain, "item": item}

        try:
            response = httpx.get(
                url,
                headers=headers,
                params=params,
                timeout=self.timeout
            )

            # Non-200 → infrastructure failure (401, 500, etc.)
            if response.status_code != 200:
                logger.warning(
                    "marketplace_adapter: non-200 response %d for domain=%s item=%s",
                    response.status_code, domain, item
                )
                return None

            # JSON decode safety
            try:
                data = response.json()
            except ValueError:
                logger.warning(
                    "marketplace_adapter: non-JSON response for domain=%s item=%s",
                    domain, item
                )
                return None

            # Validate response structure
            shops = data.get("shops")
            if not isinstance(shops, list):
                logger.warning(
                    "marketplace_adapter: missing or invalid shops field in response"
                )
                return None

            return shops

        except httpx.TimeoutException:
            logger.warning(
                "marketplace_adapter: timeout after %ds for domain=%s item=%s",
                self.timeout, domain, item
            )
            return None

        except Exception as e:
            logger.warning(
                "marketplace_adapter: unexpected error for domain=%s item=%s: %s",
                domain, item, str(e)
            )
            return None


__all__ = ["MarketplaceAdapter"]