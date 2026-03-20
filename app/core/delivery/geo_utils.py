"""
app/core/delivery/geo_utils.py

Phase 9.3 — Haversine distance utility

Pure function. No I/O. No HTTP. No DB.
Returns distance in kilometers.

Used by:
  TravelTimeService  (Step 4)
  RadiusChecker      (Step 5)

🔒 RULES:
- Raises ValueError on invalid inputs — callers must guard
- Returns float (km) always on valid input
- Never returns None
"""

import math
import logging
from app.core.delivery.zone_cache import zone_cache
from app.core.delivery.zone_registry import zone_registry

logger = logging.getLogger("zone_cache")


EARTH_RADIUS_KM = 6371.0


def haversine_distance(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> float:
    """
    Calculate great-circle distance between two points using Haversine formula.

    Args:
        origin_lat: Origin latitude  (-90 to 90)
        origin_lng: Origin longitude (-180 to 180)
        dest_lat:   Destination latitude  (-90 to 90)
        dest_lng:   Destination longitude (-180 to 180)

    Returns:
        Distance in kilometers (float)

    Raises:
        ValueError: If any input is None, not a number, or out of valid range
    """
    # ── 1. None check ─────────────────────────────────────────────────────────
    for name, value in [
        ("origin_lat", origin_lat),
        ("origin_lng", origin_lng),
        ("dest_lat", dest_lat),
        ("dest_lng", dest_lng),
    ]:
        if value is None:
            raise ValueError(f"haversine_distance: {name} is None")
        if not isinstance(value, (int, float)):
            raise ValueError(f"haversine_distance: {name} must be a number, got {type(value)}")
        if not math.isfinite(value):
            raise ValueError(f"haversine_distance: {name} is not finite ({value})")

    # ── 2. Range check ────────────────────────────────────────────────────────
    if not (-90 <= origin_lat <= 90):
        raise ValueError(f"haversine_distance: origin_lat out of range ({origin_lat})")
    if not (-180 <= origin_lng <= 180):
        raise ValueError(f"haversine_distance: origin_lng out of range ({origin_lng})")
    if not (-90 <= dest_lat <= 90):
        raise ValueError(f"haversine_distance: dest_lat out of range ({dest_lat})")
    if not (-180 <= dest_lng <= 180):
        raise ValueError(f"haversine_distance: dest_lng out of range ({dest_lng})")

    # ── 3. Haversine formula ──────────────────────────────────────────────────
    lat1 = math.radians(origin_lat)
    lat2 = math.radians(dest_lat)
    dlat = math.radians(dest_lat - origin_lat)
    dlng = math.radians(dest_lng - origin_lng)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    )
    c = 2 * math.asin(math.sqrt(min(1.0, a)))

    return EARTH_RADIUS_KM * c

def compute_zone(lat: float, lng: float) -> str:
    """
    Compute service zone identifier from coordinates.

    Flow: cache check → registry lookup → cache store → return zone_id
    Falls back to "DEFAULT" on any failure.

    Args:
        lat: Latitude
        lng: Longitude

    Returns:
        Zone identifier string — e.g. "DELHI_CP", "DEFAULT"

    Never raises.
    """
    try:
        if lat is None or lng is None:
         return "DEFAULT"
        cached = zone_cache.get(lat, lng)
        if cached is not None:
            return cached

        zone_id = zone_registry.get_zone(lat, lng)

        zone_cache.set(lat, lng, zone_id)

        return zone_id

    except Exception as e:
        logger.warning("compute_zone failed lat=%s lng=%s: %s", lat, lng, str(e))
        return "DEFAULT"