"""
app/core/delivery/delivery_state_adapter.py

Phase 9.12 — DeliveryStateAdapter

HTTP adapter — talks to Node DeliveryRecord endpoints.
Creates and updates delivery records in Node DB.

Input:  execution_id, rider_id, status, dispatch_time
Output: delivery record dict or None

🔒 RULES:
- Never raises — returns None on all failures
- Uses circuit breaker — same pattern as RiderAssignmentService
- execution_id is primary reference — not orderId
"""

import logging
from app.config import config
from app.core.resilience.circuit_breaker import CircuitBreaker

logger = logging.getLogger("delivery_state_adapter")


class DeliveryStateAdapter:

    def __init__(self, backend_url: str, internal_api_key: str):
        self.backend_url = backend_url.rstrip("/")
        self.internal_api_key = internal_api_key
        self._circuit_breaker = CircuitBreaker(
            name="delivery_state",
            failure_threshold=config.CIRCUIT_BREAKER_THRESHOLD,
            open_duration=config.CIRCUIT_BREAKER_OPEN_DURATION,
        )

    def create(
        self,
        execution_id: str,
        shop_id: str,
        dispatch_time: float,
        rider_id: str = None,
        order_id: str = None,
        eta: float = None,
    ) -> dict | None:
        """
        Create delivery record in Node DB.

        Returns delivery record dict or None on failure.
        """
        if not execution_id:
          return None
        try:
            import httpx
            url = f"{self.backend_url}/internal/delivery"

            payload = {
                "executionId": execution_id,
                "shopId": shop_id,
                "dispatchTime": dispatch_time,
            }
            if rider_id:
                payload["riderId"] = rider_id
            if order_id:
                payload["orderId"] = order_id
            if eta is not None:
                payload["eta"] = eta

            def _call():
                with httpx.Client(timeout=5.0) as client:
                    response = client.post(
                    url,
                    json=payload,
                    headers={"x-internal-key": self.internal_api_key},
                )
                if response.status_code == 409:
                    # Delivery already exists — fetch existing record
                    return self.get(execution_id)

                response.raise_for_status()
                return response.json()
            return self._circuit_breaker.call(_call)

        except Exception as e:
            logger.warning(
                "delivery_state_adapter: create failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return None

    def update_status(
        self,
        delivery_id: str,
        status: str,
        rider_id: str = None,
        eta: float = None,
    ) -> dict | None:
        """
        Update delivery record status.

        Returns updated record dict or None on failure.
        """
        try:
            import httpx
            url = f"{self.backend_url}/internal/delivery/{delivery_id}/status"

            payload = {"status": status}
            if rider_id:
                payload["riderId"] = rider_id
            if eta is not None:
                payload["eta"] = eta

            def _call():
                with httpx.Client(timeout=5.0) as client:
                    response = client.put(
                        url,
                        json=payload,
                        headers={"x-internal-key": self.internal_api_key},
                    )
                    response.raise_for_status()
                    return response.json()

            return self._circuit_breaker.call(_call)

        except Exception as e:
            logger.warning(
                "delivery_state_adapter: update_status failed delivery_id=%s: %s",
                delivery_id, str(e)
            )
            return None

    def get(self, execution_id: str) -> dict | None:
        """
        Fetch delivery record by execution_id.

        Returns delivery record dict or None if not found.
        """
        if not execution_id:
          return None
        try:
            import httpx
            url = f"{self.backend_url}/internal/delivery"

            def _call():
                with httpx.Client(timeout=5.0) as client:
                    response = client.get(
                        url,
                        params={"executionId": execution_id},
                        headers={"x-internal-key": self.internal_api_key},
                    )
                    if response.status_code == 404:
                        return None
                    response.raise_for_status()
                    return response.json()

            return self._circuit_breaker.call(_call)

        except Exception as e:
            logger.warning(
                "delivery_state_adapter: get failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return None
