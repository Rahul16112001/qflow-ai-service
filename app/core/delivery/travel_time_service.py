"""
app/core/delivery/travel_time_service.py

Phase 9.4 — TravelTimeService

Pure function. No I/O. No HTTP. No DB.
Input:  origin and destination coordinates
Output: distance_km and travel_time_minutes

Uses Haversine from geo_utils.
Future: replace formula with Google Maps / OSRM via Node adapter.

🔒 RULES:
- Never raises — returns safe default on failure
- Safe default: travel_time_minutes = config.DEFAULT_RIDER_TRAVEL_TIME
- Returns dict always
- distance_km: 0 in safe default is known behavior — see code review note
"""

import logging
import math
from app.core.delivery.geo_utils import haversine_distance
from app.config import config

logger = logging.getLogger("travel_time_service")


def estimate_travel_time(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> dict:
    """
    Estimate travel time between two coordinates.

    Args:
        origin_lat: Shop latitude
        origin_lng: Shop longitude
        dest_lat:   User/destination latitude
        dest_lng:   User/destination longitude

    Returns:
        {
            "distance_km":          float,
            "travel_time_minutes":  float
        }

    Never raises — returns safe default on any failure.
    Safe default: distance_km=0, travel_time_minutes=DEFAULT_RIDER_TRAVEL_TIME
    Note: distance_km=0 in safe default is a known silent lie — callers
    with bad coordinates should fail on their own guards before consuming this.
    """
    try:
        distance_km = haversine_distance(
            origin_lat, origin_lng,
            dest_lat, dest_lng,
        )

        avg_speed = config.DELIVERY_AVG_SPEED_KMH
        if avg_speed <= 0:
            avg_speed = 25.0

        travel_time_minutes = (distance_km / avg_speed) * 60

        if not math.isfinite(travel_time_minutes):
            raise ValueError(f"travel_time_minutes is not finite: {travel_time_minutes}")

        # Floor clamp — scheduler and ETA logic require >= 1 minute
        travel_time_minutes = max(1, travel_time_minutes)

        return {
            "distance_km": distance_km,
            "travel_time_minutes": travel_time_minutes,
        }

    except Exception as e:
        logger.warning(
            "travel_time_service: estimate failed origin=(%s,%s) dest=(%s,%s): %s",
            origin_lat, origin_lng, dest_lat, dest_lng, str(e)
        )
        return {
            "distance_km": 0,
            "travel_time_minutes": getattr(config, "DEFAULT_RIDER_TRAVEL_TIME", 15),
        }
