"""
ShopCapabilityService — Phase 8.2

Wraps CapabilityAdapter with in-memory TTL cache.
Always returns capability dict — never None.
Falls back to config defaults on adapter failure or cache miss.

🔒 RULES:
- Cache TTL 5 minutes — stale returns defaults not error
- Never raises — all failures return defaults
- Adapter owns HTTP — service owns cache + fallback
- Config owns defaults — service never hardcodes values

Layer boundary:
Scheduler → ShopCapabilityService → CapabilityAdapter → Node
"""

import logging
import time
from typing import Optional

from app.config import config

logger = logging.getLogger("shop_capability_service")

CACHE_TTL_SECONDS = 300  # 5 minutes


class ShopCapabilityService:
    """
    Capability fetcher with TTL cache and config fallback.

    Always returns dict — never None.
    Stale cache returns defaults, not stale data.
    Injected into Scheduler via bootstrap.
    """

    def __init__(self, capability_adapter):
        """
        Args:
            capability_adapter: CapabilityAdapter instance
        """
        self.capability_adapter = capability_adapter
        self._cache: dict[str, tuple] = {}  # shop_id → (capabilities, fetched_at)
        self._MAX_CACHE_SIZE = 1000

    def get(self, shop_id: str) -> dict:
        """
        Get capabilities for a shop.

        Returns cached value if fresh.
        Fetches from adapter if cache miss or stale.
        Returns config defaults on any failure.

        Args:
            shop_id: Shop identifier

        Returns:
            dict with parallel_capacity, prep_time_multiplier, max_queue_length
            Never None — always returns valid dict
        """
        if not shop_id:
            return self._defaults()

        # Check cache
        cached = self._cache.get(shop_id)
        if cached is not None:
            capabilities, fetched_at = cached
            age = time.time() - fetched_at
            if age < CACHE_TTL_SECONDS:
                return capabilities
            # Stale — remove and fetch fresh
            del self._cache[shop_id]

        # Fetch from adapter
        try:
            data = self.capability_adapter.get(shop_id)
        except Exception as e:
            logger.warning(
                "shop_capability_service: adapter error shop_id=%s: %s",
                shop_id, str(e)
            )
            data = None

        if data is None:
            logger.info(
                "shop_capability_service: no data for shop_id=%s — using defaults",
                shop_id
            )
            return self._defaults()

        # Normalize and cache
        capabilities = self._normalize(data)
        if len(self._cache) >= self._MAX_CACHE_SIZE:
            self._cache.clear()
        self._cache[shop_id] = (capabilities, time.time())

        return capabilities

    def invalidate(self, shop_id: str) -> None:
        """
        Remove shop from cache. Forces fresh fetch on next call.

        Args:
            shop_id: Shop identifier to invalidate
        """
        self._cache.pop(shop_id, None)

    def _normalize(self, data: dict) -> dict:
        """
        Normalize adapter response — fill missing fields with defaults.

        Args:
            data: Raw dict from adapter

        Returns:
            Normalized capability dict
        """
        defaults = self._defaults()
        parallel_capacity = data.get("parallel_capacity")
        prep_multiplier = data.get("prep_time_multiplier")
        max_queue_length = data.get("max_queue_length")
        return {
            "parallel_capacity": int(parallel_capacity) if parallel_capacity is not None else defaults["parallel_capacity"],
            "prep_time_multiplier": float(prep_multiplier) if prep_multiplier is not None else defaults["prep_time_multiplier"],
            "max_queue_length": int(max_queue_length) if max_queue_length is not None else defaults["max_queue_length"]
        }

    def _defaults(self) -> dict:
        """
        Return config defaults. Never hardcoded.

        Returns:
            dict with default capability values from config
        """
        return {
            "parallel_capacity": config.DEFAULT_PARALLEL_CAPACITY,
            "prep_time_multiplier": config.DEFAULT_PREP_TIME_MULTIPLIER,
            "max_queue_length": config.SCHEDULER_QUEUE_LIMIT
        }


__all__ = ["ShopCapabilityService"]