"""
app/core/delivery/radius_checker.py

Phase 9.5 — RadiusChecker

Pure function. No I/O. No HTTP. No DB.
Input:  shop coordinates, user coordinates, delivery radius
Output: within_radius bool and distance_km

Uses Haversine from geo_utils.

🔒 RULES:
- Never raises — returns safe default on failure
- Safe default: within_radius=False (deny on failure — safer than allow)
- Returns dict always
"""

import logging
from app.core.delivery.geo_utils import haversine_distance
from app.config import config

logger = logging.getLogger("radius_checker")


def check_radius(
    shop_lat: float,
    shop_lng: float,
    user_lat: float,
    user_lng: float,
    delivery_radius_km: float = None,
) -> dict:
    """
    Check if user is within shop delivery radius.

    Args:
        shop_lat:           Shop latitude
        shop_lng:           Shop longitude
        user_lat:           User latitude
        user_lng:           User longitude
        delivery_radius_km: Max delivery radius in km
                            Defaults to config.DELIVERY_RADIUS_DEFAULT_KM

    Returns:
        {
            "within_radius": bool,
            "distance_km":   float
        }

    Never raises — returns safe default on failure.
    Safe default: within_radius=False — deny on failure is safer than allow.
    """
    try:
        # Validate delivery_radius_km — invalid type or value falls back to default
        if (
            delivery_radius_km is None
            or not isinstance(delivery_radius_km, (int, float))
            or delivery_radius_km <= 0
        ):
            delivery_radius_km = getattr(
                config, "DELIVERY_RADIUS_DEFAULT_KM", 5.0
            )

        distance_km = haversine_distance(
            shop_lat, shop_lng,
            user_lat, user_lng,
        )

        # Floating-point tolerance — boundary cases within 1e-6 km considered within radius
        within_radius = distance_km <= (delivery_radius_km + 1e-6)

        return {
            "within_radius": within_radius,
            "distance_km": distance_km,
        }

    except Exception as e:
        logger.warning(
            "radius_checker: check failed shop=(%s,%s) user=(%s,%s): %s",
            shop_lat, shop_lng, user_lat, user_lng, str(e)
        )
        return {
            "within_radius": False,
            "distance_km": 0,
        }
