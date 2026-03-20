"""
MemoryAdapter — Phase 6

Responsibility:
- Fetch user memory from Node backend
- Return memory dict or None

Return contract (mirrors HTTPCatalogAdapter):
    dict  — memory found and reachable
    None  — infrastructure failure OR found: false (no memory yet)

🔒 BOUNDARY RULES:
- No memory mutation here — read only
- No caching
- No retry logic
- Never raises — failures return None
- Orchestrator owns all strategy decisions

Layer boundary:
MemoryService → MemoryAdapter → Node /internal/memory/by-chat/:chatId/:shopId
"""

import logging
from typing import Optional

import httpx
from app.config import config
from app.core.resilience.circuit_breaker import CircuitBreaker, CircuitOpenError

logger = logging.getLogger("memory_adapter")


class MemoryAdapter:
    """
    HTTP adapter for fetching user memory from Node backend.

    Read-only. Stateless. No caching.

    Return contract:
        dict — memory record found
        None — not found OR infrastructure failure

    Injected into MemoryService via bootstrap.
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
            name="memory",
            failure_threshold=config.CIRCUIT_BREAKER_THRESHOLD,
            open_duration=config.CIRCUIT_BREAKER_OPEN_DURATION
        )

    def get(self, chat_id: str, shop_id: str) -> Optional[dict]:
        try:
            return self._breaker.call(self._fetch_memory, chat_id, shop_id)
        except CircuitOpenError:
            logger.warning("memory circuit open — returning None")
            return None

    def _fetch_memory(self, chat_id: str, shop_id: str) -> Optional[dict]:
        """
        Fetch memory for a user.

        Args:
            chat_id: Telegram chat ID (stored as Customer.phone)
            shop_id: Shop identifier (tenant_id)

        Returns:
            dict — memory record if found
            None — not found or infrastructure failure

        Memory dict shape:
            {
                "lastOrderItems": [...] or None,
                "preferredShopId": "..." or None,
                "deliveryAddress": "..." or None,
                "dietaryPreference": "..." or None
            }
        """
        # Guard 1 — missing API key
        if not self.internal_api_key:
            logger.warning("memory_adapter: missing internal_api_key — skipping fetch")
            return None

        # Guard 2 — invalid params
        if not chat_id or not shop_id:
            logger.warning(
                "memory_adapter: invalid params chat_id=%s shop_id=%s",
                chat_id, shop_id
            )
            return None

        from urllib.parse import quote
        url = f"{self.base_url}/internal/memory/by-chat/{quote(str(chat_id))}/{quote(str(shop_id))}"
        headers = {"x-internal-key": self.internal_api_key}

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(url, headers=headers)

            # Non-200 → infrastructure failure
            if response.status_code != 200:
                logger.warning(
                    "memory_adapter: non-200 response %d for chat_id=%s shop_id=%s",
                    response.status_code, chat_id, shop_id
                )
                return None

            # JSON decode safety
            try:
                data = response.json()
            except ValueError:
                logger.warning(
                    "memory_adapter: non-JSON response for chat_id=%s shop_id=%s",
                    chat_id, shop_id
                )
                return None

            # found: false → no memory yet, normal for new user
            if not data.get("found"):
                logger.info(
                    "memory_adapter: no memory found for chat_id=%s shop_id=%s",
                    chat_id, shop_id
                )
                return None

            memory = data.get("memory")
            if not isinstance(memory, dict):
                logger.warning("memory_adapter: malformed memory payload")
                return None
            return memory

        except httpx.TimeoutException:
            logger.warning(
                "memory_adapter: timeout after %ds for chat_id=%s shop_id=%s",
                self.timeout, chat_id, shop_id
            )
            return None

        except Exception as e:
            logger.warning(
                "memory_adapter: unexpected error for chat_id=%s shop_id=%s: %s",
                chat_id, shop_id, str(e)
            )
            return None


__all__ = ["MemoryAdapter"]