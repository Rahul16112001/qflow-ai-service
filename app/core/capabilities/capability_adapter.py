"""
CapabilityAdapter — Phase 8.2

Fetches shop capability config from Node backend.
Same pattern as MemoryAdapter — None sentinel on failure.

🔒 RULES:
- Never raises — all failures return None
- Circuit breaker protection — name "capabilities"
- Returns dict or None
- No caching — ShopCapabilityService owns cache
- Persistent httpx.Client — close() on shutdown

Layer boundary:
ShopCapabilityService → CapabilityAdapter → Node /internal/shops/:shopId/capabilities
"""

import logging
from typing import Optional
from urllib.parse import quote

import httpx

from app.config import config
from app.core.resilience.circuit_breaker import CircuitBreaker, CircuitOpenError

logger = logging.getLogger("capability_adapter")


class CapabilityAdapter:
    """
    HTTP adapter for fetching shop capabilities from Node backend.

    Read-only. Stateless. No caching.
    Persistent httpx.Client — reused across calls.
    Injected into ShopCapabilityService via bootstrap.
    """

    def __init__(self, base_url: str, internal_api_key: str, timeout: int = 5):
        self.base_url = base_url.rstrip("/")
        self.internal_api_key = internal_api_key
        self.timeout = timeout
        self._breaker = CircuitBreaker(
            name="capabilities",
            failure_threshold=config.CIRCUIT_BREAKER_THRESHOLD,
            open_duration=config.CIRCUIT_BREAKER_OPEN_DURATION
        )
        self._client = httpx.Client(timeout=self.timeout)

    def get(self, shop_id: str) -> Optional[dict]:
        """
        Fetch capabilities for a shop.

        Returns dict or None on failure.
        """
        try:
            return self._breaker.call(self._fetch_capabilities, shop_id)
        except CircuitOpenError:
            logger.warning("capabilities circuit open — returning None")
            return None

    def _fetch_capabilities(self, shop_id: str) -> Optional[dict]:
        """Internal fetch — wrapped by circuit breaker."""
        if not self.internal_api_key:
            logger.warning("capability_adapter: missing internal_api_key — skipping")
            return None

        if not shop_id:
            logger.warning("capability_adapter: missing shop_id")
            return None

        url = f"{self.base_url}/internal/shops/{quote(str(shop_id))}/capabilities"
        headers = {"x-internal-key": self.internal_api_key}

        try:
            response = self._client.get(url, headers=headers)

            if response.status_code != 200:
                logger.warning(
                    "capability_adapter: non-200 response %d for shop_id=%s",
                    response.status_code, shop_id
                )
                return None

            try:
                data = response.json()
            except ValueError:
                logger.warning(
                    "capability_adapter: non-JSON response for shop_id=%s", shop_id
                )
                return None

            if not isinstance(data, dict):
                logger.warning("capability_adapter: malformed response payload")
                return None

            return data

        except httpx.TimeoutException:
            logger.warning(
                "capability_adapter: timeout after %ds for shop_id=%s",
                self.timeout, shop_id
            )
            return None

        except Exception as e:
            logger.warning(
                "capability_adapter: unexpected error for shop_id=%s: %s",
                shop_id, str(e)
            )
            return None

    def close(self) -> None:
        """Close HTTP client. Called on shutdown."""
        try:
            self._client.close()
        except Exception:
            pass


__all__ = ["CapabilityAdapter"]