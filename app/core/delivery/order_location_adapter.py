"""
app/core/delivery/order_location_adapter.py

Phase 11 — OrderLocationAdapter

Fetches order delivery coordinates from Node via:
  GET /internal/orders/:orderId/location

Returns dict with deliveryLat, deliveryLng or None on failure.

🔒 RULES:
- Never raises — returns None on all failures
- 404 means order has no delivery location set — not a system error
- Same constructor pattern as ShopLocationAdapter
"""

import logging
import httpx
from app.config import config
from app.core.resilience.circuit_breaker import CircuitBreaker, CircuitOpenError

logger = logging.getLogger("order_location_adapter")


class OrderLocationAdapter:
    """
    Fetches order delivery lat/lng from Node backend.

    Used by Scheduler delivery branch to get user coordinates
    before calling check_delivery_capability().
    """

    def __init__(self, backend_url: str, internal_api_key: str):
        self._backend_url = backend_url.rstrip("/")
        self._internal_api_key = internal_api_key
        self._breaker = CircuitBreaker(
            name="order_location_adapter",
            failure_threshold=config.CIRCUIT_BREAKER_THRESHOLD,
            open_duration=config.CIRCUIT_BREAKER_OPEN_DURATION,
        )

    def get_location(self, order_id: str) -> dict | None:
        """
        Fetch order delivery coordinates from Node.

        Args:
            order_id: Order identifier

        Returns:
            { "deliveryLat": float, "deliveryLng": float } on success
            None if order not found, location not set, or request fails

        Never raises.
        """
        try:
            def _fetch():
                url = f"{self._backend_url}/internal/orders/{order_id}/location"
                with httpx.Client(timeout=5.0) as client:
                    return client.get(
                        url,
                        headers={"x-internal-key": self._internal_api_key}
                    )

            response = self._breaker.call(_fetch)

            if response.status_code == 404:
                logger.warning(
                    "order_location_adapter: location not set order_id=%s",
                    order_id
                )
                return None

            if response.status_code != 200:
                logger.warning(
                    "order_location_adapter: unexpected status=%d order_id=%s",
                    response.status_code, order_id
                )
                return None

            data = response.json()
            delivery_lat = data.get("deliveryLat")
            delivery_lng = data.get("deliveryLng")
            if delivery_lat is None or delivery_lng is None:
                logger.warning(
                    "order_location_adapter: invalid payload order_id=%s",
                    order_id
                )
                return None
            return {"deliveryLat": delivery_lat, "deliveryLng": delivery_lng}

        except CircuitOpenError:
            logger.warning(
                "order_location_adapter: circuit open order_id=%s", order_id
            )
            return None
        except Exception as e:
            logger.warning(
                "order_location_adapter: request failed order_id=%s: %s",
                order_id, str(e)
            )
            return None