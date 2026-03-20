"""
app/core/delivery/rider_assignment_service.py

Phase 9.11 — RiderAssignmentService

Assigns nearest available rider via Node API.
Atomic assignment — race condition safe via 409 retry.

Input:  shop_id, service_zone, delivery_type, shop_lat, shop_lng
Output: assigned rider dict or None

🔒 RULES:
- Never raises — returns None on all failures
- Retries up to RIDER_MAX_ASSIGNMENT_ATTEMPTS on 409
- Uses circuit breaker — same pattern as other adapters
- SHOP_RIDER filtered by shop_id
- QFLOW_RIDER filtered by zone only (shop_id IS NULL)
"""

import logging
from app.config import config
from app.core.delivery.geo_utils import haversine_distance
from app.core.resilience.circuit_breaker import CircuitBreaker

logger = logging.getLogger("rider_assignment_service")


class RiderAssignmentService:
    """
    Assigns available rider for delivery dispatch.

    Fetches candidates from Node, sorts by distance,
    attempts atomic assignment with retry on race condition.
    """

    def __init__(self, backend_url: str, internal_api_key: str):
        self.backend_url = backend_url.rstrip("/")
        self.internal_api_key = internal_api_key
        # Circuit breaker instantiated in __init__ — not at module level
        self._circuit_breaker = CircuitBreaker(
            name="rider_assignment",
            failure_threshold=config.CIRCUIT_BREAKER_THRESHOLD,
            open_duration=config.CIRCUIT_BREAKER_OPEN_DURATION,
        )

    def assign(
        self,
        shop_id: str,
        service_zone: str,
        delivery_type: str,
        shop_lat: float = None,
        shop_lng: float = None,
    ) -> dict | None:
        """
        Assign nearest available rider.

        Args:
            shop_id:       Shop identifier
            service_zone:  Zone string for filtering
            delivery_type: SHOP_RIDER or QFLOW_RIDER
            shop_lat:      Shop latitude for distance sorting
            shop_lng:      Shop longitude for distance sorting

        Returns:
            Assigned rider dict or None if no rider available

        Never raises.
        """
        try:
            # ── 1. Fetch available riders ─────────────────────────────────────
            candidates = self._fetch_candidates(shop_id, service_zone, delivery_type)
            if not candidates:
                return None

            # ── 2. Sort by distance to shop ───────────────────────────────────
            if shop_lat is not None and shop_lng is not None:
                candidates = self._sort_by_distance(candidates, shop_lat, shop_lng)

            # ── 3. Attempt atomic assignment with retry ───────────────────────
            max_attempts = max(1, getattr(config, "RIDER_MAX_ASSIGNMENT_ATTEMPTS", 5))
            attempts = 0
            for rider in candidates:
                if attempts >= max_attempts:
                    break
                rider_id = rider.get("rider_id")
                if not rider_id:
                    continue
                result = self._attempt_assign(rider_id)

                attempts += 1
                if result:
                    return {**rider, **result}

            logger.warning(
                "rider_assignment: no rider assigned shop_id=%s zone=%s type=%s",
                shop_id, service_zone, delivery_type
            )
            return None

        except Exception as e:
            logger.warning(
                "rider_assignment: assign failed shop_id=%s: %s",
                shop_id, str(e)
            )
            return None

    def _fetch_candidates(
        self,
        shop_id: str,
        service_zone: str,
        delivery_type: str,
    ) -> list:
        """Fetch available riders from Node API."""
        try:
            import httpx

            # Fix 3 — filter by riderType + shopId for SHOP_RIDER
            params = {
                "zone": service_zone,
                "status": "AVAILABLE",
                "riderType": delivery_type,
            }
            if delivery_type == "SHOP_RIDER":
                params["shopId"] = shop_id

            url = f"{self.backend_url}/internal/riders"

            def _call():
                with httpx.Client(timeout=5.0) as client:
                    response = client.get(
                        url,
                        params=params,
                        headers={"x-internal-key": self.internal_api_key},
                    )
                    response.raise_for_status()
                    return response.json().get("riders", [])

            result = self._circuit_breaker.call(_call)
            return result if isinstance(result, list) else []

        except Exception as e:
            logger.warning(
                "rider_assignment: fetch candidates failed: %s", str(e)
            )
            return []

    def _sort_by_distance(
        self,
        candidates: list,
        shop_lat: float,
        shop_lng: float,
    ) -> list:
        """Sort riders by distance to shop — nearest first."""
        def distance(rider):
            # Fix 4 — guard missing coordinates
            lat = rider.get("current_lat")
            lng = rider.get("current_lng")
            if lat is None or lng is None:
                return float("inf")
            try:
                return haversine_distance(shop_lat, shop_lng, lat, lng)
            except Exception:
                return float("inf")

        return sorted(candidates, key=distance)

    def _attempt_assign(self, rider_id: str) -> dict | None:
        """
        Attempt atomic assignment via Node PUT /internal/riders/:id/assign.
        Returns result dict on success, None on 409 or failure.
        """
        try:
            import httpx
            url = f"{self.backend_url}/internal/riders/{rider_id}/assign"

            def _call():
                with httpx.Client(timeout=5.0) as client:
                    response = client.put(
                        url,
                        headers={"x-internal-key": self.internal_api_key},
                    )
                    if response.status_code == 409:
                        return None  # Race condition — try next rider
                    response.raise_for_status()
                    return response.json()

            return self._circuit_breaker.call(_call)

        except Exception as e:
            logger.warning(
                "rider_assignment: attempt assign failed rider_id=%s: %s",
                rider_id, str(e)
            )
            return None