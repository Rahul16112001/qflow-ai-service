"""
app/core/delivery/zone_cache.py

Phase 12 — ZoneCache

In-memory cache for coordinate → zone_id lookups.
Avoids repeated registry iteration for same coordinates.

Cache key: (round(lat, 3), round(lng, 3)) — ~100m precision
Storage:   Plain dict — zones are static, no TTL needed

🔒 RULES:
- Never raises
- Thread-safe reads — dict reads in CPython are GIL-safe
- if cached is not None — "DEFAULT" is a valid cached value
- Singleton at module level: zone_cache
"""

import logging

logger = logging.getLogger("zone_cache")


class ZoneCache:
    """
    In-memory coordinate → zone_id cache.

    Keyed by rounded coordinates to ~100m precision.
    Populated on first lookup, served from cache thereafter.
    """

    def __init__(self) -> None:
        self._cache: dict[tuple[float, float], str] = {}

    def get(self, lat: float, lng: float) -> str | None:
        """
        Look up cached zone for coordinates.

        Args:
            lat: Latitude
            lng: Longitude

        Returns:
            Cached zone_id string if present.
            None on cache miss.

        Never raises.
        """
        try:
            if lat is None or lng is None:
             return None
            key = (round(lat, 3), round(lng, 3))
            return self._cache.get(key)
        except Exception as e:
            logger.warning("zone_cache: get failed lat=%s lng=%s: %s", lat, lng, str(e))
            return None

    def set(self, lat: float, lng: float, zone_id: str) -> None:
        """
        Store zone_id for coordinates.

        Args:
            lat:     Latitude
            lng:     Longitude
            zone_id: Zone identifier to cache

        Never raises.
        """
        try:
            if lat is None or lng is None:
              return
            key = (round(lat, 3), round(lng, 3))
            self._cache[key] = zone_id
        except Exception as e:
            logger.warning("zone_cache: set failed lat=%s lng=%s: %s", lat, lng, str(e))


zone_cache = ZoneCache()