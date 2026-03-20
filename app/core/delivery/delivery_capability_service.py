"""
app/core/delivery/delivery_capability_service.py

Phase 9.6 — DeliveryCapabilityService

Pre-order check — answers: can this order be delivered?
Checks radius and travel time only — NOT real-time rider availability.
Rider availability checked at dispatch time only.

Input:  shop_id, shop_lat, shop_lng, user_lat, user_lng
Output: deliverable bool, delivery_options list, reason string

🔒 RULES:
- Never raises — returns deliverable: False on failure
- Does NOT check rider availability — prevents false negatives
- Uses RadiusChecker and TravelTimeService
- Returns sorted options by score (lowest wins)
"""

import logging
from app.core.delivery.radius_checker import check_radius
from app.core.delivery.travel_time_service import estimate_travel_time
from app.config import config

logger = logging.getLogger("delivery_capability_service")


def check_delivery_capability(
    shop_id: str,
    shop_lat: float,
    shop_lng: float,
    user_lat: float,
    user_lng: float,
    service_zone: str = None,        # ✅ ADD THIS
    shop_capabilities: dict = None,
) -> dict:
    """
    Check if delivery is possible for a given shop and user location.

    Args:
        shop_id:            Shop identifier
        shop_lat:           Shop latitude
        shop_lng:           Shop longitude
        user_lat:           User latitude
        user_lng:           User longitude
        shop_capabilities:  Shop capability dict from CapabilityAdapter
        service_zone:       Service zone identifier (optional)

    Returns:
        {
            "deliverable":      bool,
            "delivery_options": list of option dicts,
            "reason":           str  (only present if not deliverable)
        }

    Never raises — returns deliverable: False on failure.
    """
    try:
        # ── 1. Guard coordinates ──────────────────────────────────────────────
        if None in (shop_lat, shop_lng, user_lat, user_lng):
            return {
                "deliverable": False,
                "delivery_options": [],
                "reason": "Missing coordinates — cannot calculate delivery",
            }

        # ── 2. Safe capabilities access ───────────────────────────────────────
        caps = shop_capabilities or {}
        delivery_radius_km = caps.get("delivery_radius_km")

        # ── 3. Clamp scoring weights — negative weights break scoring ─────────
        cost_weight = max(0.0, config.DELIVERY_COST_WEIGHT)
        eta_weight = max(0.0, config.DELIVERY_ETA_WEIGHT)

        # ── 4. Travel time + distance — always available after this ───────────
        travel = estimate_travel_time(shop_lat, shop_lng, user_lat, user_lng)
        travel_time_minutes = travel["travel_time_minutes"]
        distance_km = travel["distance_km"]

        # ── 5. Build delivery options ─────────────────────────────────────────
        delivery_options = []

        # SHOP_RIDER — only if within shop delivery radius
        radius_result = check_radius(
            shop_lat, shop_lng,
            user_lat, user_lng,
            delivery_radius_km,
        )

        if radius_result["within_radius"]:
            shop_rider_price = caps.get(
                "shop_rider_price",
                getattr(config, "SHOP_RIDER_DEFAULT_PRICE", 30)
            )
            score = (
                shop_rider_price * cost_weight
                + travel_time_minutes * eta_weight
            )
            delivery_options.append({
                "type": "SHOP_RIDER",
                "estimated_price": shop_rider_price,
                "estimated_eta_minutes": travel_time_minutes,
                "distance_km": radius_result["distance_km"],
                "score": score,
                "service_zone": service_zone,    # ✅ ADD
                "shop_lat": shop_lat,            # ✅ ADD
                "shop_lng": shop_lng,            # ✅ ADD
            })

        # QFLOW_RIDER — platform-wide radius
        qflow_radius_km = getattr(config, "DELIVERY_RADIUS_DEFAULT_KM", 5.0)
        qflow_radius_result = check_radius(
            shop_lat, shop_lng,
            user_lat, user_lng,
            qflow_radius_km,
        )

        if qflow_radius_result["within_radius"]:
            qflow_price = caps.get(
                "qflow_rider_price",
                getattr(config, "QFLOW_RIDER_DEFAULT_PRICE", 50)
            )
            score = (
                qflow_price * cost_weight
                + travel_time_minutes * eta_weight
            )
            delivery_options.append({
                "type": "QFLOW_RIDER",
                "estimated_price": qflow_price,
                "estimated_eta_minutes": travel_time_minutes,
                "distance_km": qflow_radius_result["distance_km"],
                "score": score,
                "service_zone": service_zone,    # ✅ ADD
                "shop_lat": shop_lat,            # ✅ ADD
                "shop_lng": shop_lng,            # ✅ ADD
            })

        # ── 6. Sort by score — lowest wins ────────────────────────────────────
        delivery_options.sort(key=lambda o: o["score"])

        # ── 7. Return result ──────────────────────────────────────────────────
        if not delivery_options:
            # distance_km always available — initialized from travel estimate
            return {
                "deliverable": False,
                "delivery_options": [],
                "reason": f"Location is outside delivery radius ({distance_km:.1f} km)",
            }

        # No reason key on success — callers only read reason when deliverable=False
        return {
            "deliverable": True,
            "delivery_options": delivery_options,
        }

    except Exception as e:
        logger.warning(
            "delivery_capability_service: check failed shop_id=%s: %s",
            shop_id, str(e)
        )
        return {
            "deliverable": False,
            "delivery_options": [],
            "reason": "Delivery check failed",
        }