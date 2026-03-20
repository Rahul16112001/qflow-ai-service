"""
app/core/delivery/dispatch_calculator.py

Phase 9.8 — DispatchCalculator

Pure function. No I/O. No HTTP. No DB.
Input:  ready_time, travel_time_minutes
Output: dispatch_time, buffered_travel

Formula:
  buffered_travel = travel_time_minutes + DELIVERY_DISPATCH_BUFFER_MINUTES
  dispatch_time   = ready_time - (buffered_travel * 60)

Safety window:
  if dispatch_time < now + DISPATCH_SAFETY_WINDOW_SECONDS:
      dispatch_time = now + DISPATCH_SAFETY_WINDOW_SECONDS

🔒 RULES:
- Never raises — returns safe default on failure
- Safe default: dispatch_time = now + DISPATCH_SAFETY_WINDOW_SECONDS
- Returns dict always
"""

import logging
import math
from app.core.time.time_service import time_service
from app.config import config

logger = logging.getLogger("dispatch_calculator")


def calculate_dispatch(
    ready_time: float,
    travel_time_minutes: float,
) -> dict:
    """
    Calculate when to dispatch rider so they arrive just before food is ready.

    Args:
        ready_time:           Unix timestamp — when food will be ready
        travel_time_minutes:  Estimated travel time in minutes

    Returns:
        {
            "dispatch_time":    float,  # unix timestamp
            "buffered_travel":  float   # buffered travel time in minutes
        }

    Never raises — returns safe default on failure.
    Safe default: dispatch_time = now + DISPATCH_SAFETY_WINDOW_SECONDS
    """
    try:
        now = time_service.now().timestamp()

        # ── 1. Validate inputs ────────────────────────────────────────────────
        if not isinstance(ready_time, (int, float)) or not math.isfinite(ready_time):
            raise ValueError(f"ready_time is invalid: {ready_time}")

        if not isinstance(travel_time_minutes, (int, float)) or not math.isfinite(travel_time_minutes):
            raise ValueError(f"travel_time_minutes is invalid: {travel_time_minutes}")

        travel_time_minutes = max(0, travel_time_minutes)

        # ── 2. Compute buffered travel ────────────────────────────────────────
        buffer = max(0, getattr(config, "DELIVERY_DISPATCH_BUFFER_MINUTES", 2))
        buffered_travel = max(1, travel_time_minutes + buffer)
        
        # ── 3. Compute dispatch_time ──────────────────────────────────────────
        dispatch_time = ready_time - (buffered_travel * 60)
        if not math.isfinite(dispatch_time):
         raise ValueError(f"dispatch_time is not finite: {dispatch_time}")

        # ── 4. Safety window — never dispatch in the past or too soon ─────────
        safety_window = getattr(config, "DISPATCH_SAFETY_WINDOW_SECONDS", 120)
        min_dispatch = now + safety_window
        if dispatch_time < min_dispatch:
            dispatch_time = min_dispatch

        return {
            "dispatch_time": dispatch_time,
            "buffered_travel": buffered_travel,
        }

    except Exception as e:
        logger.warning(
            "dispatch_calculator: calculate failed ready_time=%s travel=%s: %s",
            ready_time, travel_time_minutes, str(e)
        )
        now = time_service.now().timestamp()
        safety_window = getattr(config, "DISPATCH_SAFETY_WINDOW_SECONDS", 120)
        return {
            "dispatch_time": now + safety_window,
            "buffered_travel": 0,
        }