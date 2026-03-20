"""
app/core/delivery/delivery_eta_service.py

Phase 9.13 — DeliveryEtaService

Pure function. No I/O. No HTTP. No DB.
Input:  ready_time, travel_time_minutes
Output: eta_range string, eta_min_timestamp, eta_max_timestamp

Formula:
  eta_center = ready_time + (travel_time_minutes * 60)
  eta_min    = eta_center - 2.5 min
  eta_max    = eta_center + 2.5 min

Always range — never exact.
Reuses ETAService formatting pattern from Phase 8.3.

🔒 RULES:
- Never raises — returns safe default on failure
- Returns dict always
- Range is always 5 minutes wide
"""

import logging
import math
from datetime import datetime, timezone

logger = logging.getLogger("delivery_eta_service")

_RANGE_HALF_SECONDS = 2.5 * 60  # 2.5 minutes each side = 5 min window


def compute_delivery_eta(
    ready_time: float,
    travel_time_minutes: float,
) -> dict:
    """
    Compute delivery ETA range from ready_time and travel_time.

    Args:
        ready_time:           Unix timestamp — when food will be ready
        travel_time_minutes:  Estimated travel time in minutes

    Returns:
        {
            "eta_range":           str,    # e.g. "12:25 - 12:30"
            "eta_min_timestamp":   float,  # unix timestamp
            "eta_max_timestamp":   float   # unix timestamp
        }

    Never raises — returns safe default on failure.
    """
    try:
        # ── 1. Validate inputs ────────────────────────────────────────────────
        if not isinstance(ready_time, (int, float)) or not math.isfinite(ready_time):
            raise ValueError(f"ready_time is invalid: {ready_time}")

        if not isinstance(travel_time_minutes, (int, float)) or not math.isfinite(travel_time_minutes):
            raise ValueError(f"travel_time_minutes is invalid: {travel_time_minutes}")

        if travel_time_minutes < 0:
            travel_time_minutes = 0

        # ── 2. Compute ETA center ─────────────────────────────────────────────
        eta_center = ready_time + (travel_time_minutes * 60)
        if not math.isfinite(eta_center):
          raise ValueError(f"eta_center invalid: {eta_center}")
        
        # ── 3. Compute range ──────────────────────────────────────────────────
        eta_min = max(ready_time, eta_center - _RANGE_HALF_SECONDS)
        eta_max = eta_center + _RANGE_HALF_SECONDS


        # ── 4. Format as time range string ────────────────────────────────────
        eta_min_dt = datetime.fromtimestamp(eta_min, tz=timezone.utc).astimezone()
        eta_max_dt = datetime.fromtimestamp(eta_max, tz=timezone.utc).astimezone()
        eta_range = f"{eta_min_dt.strftime('%H:%M')} - {eta_max_dt.strftime('%H:%M')}"

        return {
            "eta_range": eta_range,
            "eta_min_timestamp": eta_min,
            "eta_max_timestamp": eta_max,
        }

    except Exception as e:
        logger.warning(
            "delivery_eta_service: compute failed ready_time=%s travel=%s: %s",
            ready_time, travel_time_minutes, str(e)
        )
        # Safe default — return empty range
        from app.core.time.time_service import time_service
        now = time_service.now().timestamp()
        return {
        "eta_range": "ETA unavailable",
        "eta_min_timestamp": now,
        "eta_max_timestamp": now + (_RANGE_HALF_SECONDS * 2),
        }
