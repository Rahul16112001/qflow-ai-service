"""
app/core/delivery/shop_location_adapter.py

Phase 11 — ShopLocationAdapter

Fetches shop coordinates from Node via:
  GET /internal/shops/:shopId/location

Returns dict with lat, lng or None on failure.

🔒 RULES:
- Never raises — returns None on all failures
- 404 means shop has no location set — not a system error
- Same constructor pattern as other adapters
"""

import logging
import httpx
from app.config import config
from app.core.resilience.circuit_breaker import CircuitBreaker, CircuitOpenError

logger = logging.getLogger("shop_location_adapter")


class ShopLocationAdapter:
    """
    Fetches shop lat/lng from Node backend.

    Used by Scheduler delivery branch to get shop coordinates
    before calling check_delivery_capability().
    """

    def __init__(self, backend_url: str, internal_api_key: str):
        self._backend_url = backend_url.rstrip("/")
        self._internal_api_key = internal_api_key
        self._breaker = CircuitBreaker(
            name="shop_location_adapter",
            failure_threshold=config.CIRCUIT_BREAKER_THRESHOLD,
            open_duration=config.CIRCUIT_BREAKER_OPEN_DURATION,
        )

    def get_location(self, shop_id: str) -> dict | None:
        """
        Fetch shop coordinates from Node.

        Args:
            shop_id: Shop identifier

        Returns:
            { "lat": float, "lng": float } on success
            None if shop not found, location not set, or request fails

        Never raises.
        """
        try:
            def _fetch():
                url = f"{self._backend_url}/internal/shops/{shop_id}/location"
                with httpx.Client(timeout=5.0) as client:
                    return client.get(
                        url,
                        headers={"x-internal-key": self._internal_api_key}
                    )

            response = self._breaker.call(_fetch)

            if response.status_code == 404:
                logger.warning(
                    "shop_location_adapter: location not set shop_id=%s",
                    shop_id
                )
                return None

            if response.status_code != 200:
                logger.warning(
                    "shop_location_adapter: unexpected status=%d shop_id=%s",
                    response.status_code, shop_id
                )
                return None

            data = response.json()

            lat = data.get("lat")
            lng = data.get("lng")

            if lat is None or lng is None:
                logger.warning(
                    "shop_location_adapter: invalid payload shop_id=%s",
                    shop_id
                )
                return None

            return {"lat": lat, "lng": lng}

        except CircuitOpenError:
            logger.warning(
                "shop_location_adapter: circuit open shop_id=%s", shop_id
            )
            return None
        except Exception as e:
            logger.warning(
                "shop_location_adapter: request failed shop_id=%s: %s",
                shop_id, str(e)
            )
            return None