"""
app/core/delivery/zone_registry.py

Phase 12 — ZoneRegistry

Loads zones.json once at import time.
Provides zone lookup by coordinates.

🔒 RULES:
- Never raises — file load failure logs error, uses empty registry
- get_zone() returns "DEFAULT" with warning log on no match
- Pure lookup after init — no I/O in get_zone()
- Singleton at module level: zone_registry
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger("zone_registry")


class ZoneRegistry:
    """
    Loads zone definitions from zones.json and provides coordinate lookup.

    Zones loaded once at import time — restart required for changes.
    """

    def __init__(self) -> None:
        self._zones: dict = {}
        self._load()

    def _load(self) -> None:
        """Load zones.json from app/config/zones.json. Logs error on failure."""
        try:
            zones_path = (
                Path(__file__).resolve().parents[2] / "config" / "zones.json"
            )
            with open(zones_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            self._zones = data if isinstance(data, dict) else {}

            logger.info(
                "zone_registry: loaded %d zones from %s",
                len(self._zones), zones_path
            )

        except Exception as e:
            logger.error(
                "zone_registry: failed to load zones.json — using empty registry: %s",
                str(e)
            )
            self._zones = {}

    def get_zone(self, lat: float, lng: float) -> str:
        """
        Look up zone by coordinates.

        Args:
            lat: Latitude
            lng: Longitude

        Returns:
            Zone identifier string on match.
            "DEFAULT" with warning log if no zone matches.

        Never raises.
        """
        if lat is None or lng is None:
            logger.warning("zone_registry: invalid coordinates lat=%s lng=%s", lat, lng)
            return "DEFAULT"
        try:
            for zone_id, zone_data in self._zones.items():
                bounds = zone_data.get("bounds")
                if not bounds or len(bounds) != 4:
                    logger.warning("zone_registry: invalid bounds for zone_id=%s", zone_id)
                    continue
                # bounds format: [lat_min, lng_min, lat_max, lng_max]
                lat_min, lng_min, lat_max, lng_max = bounds
                if lat_min <= lat <= lat_max and lng_min <= lng <= lng_max:
                    return zone_id

            logger.debug("zone_registry: no zone matched lat=%s lng=%s", lat, lng)
            return "DEFAULT"

        except Exception as e:
            logger.warning(
                "zone_registry: get_zone failed lat=%s lng=%s: %s",
                lat, lng, str(e)
            )
            return "DEFAULT"


zone_registry = ZoneRegistry()