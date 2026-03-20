"""
app/core/scheduling/eta_service.py

Phase 8.3 — ETAService

Pure function. No I/O. No HTTP. No DB.
Input:  expected_finish (unix timestamp) + optional now (unix timestamp)
Output: human readable range string — always a range, never exact

🔒 RULES:
- Never raises
- Always returns a range string — never exact time
- Never returns negative or zero range
- Uses time_service.now().timestamp() if now not passed
- Failures return "15-20 min" as safe default
"""

import logging
import math
from app.core.time.time_service import time_service

logger = logging.getLogger("eta_service")

DEFAULT_ETA = "15-20 min"


def compute_eta(
    expected_finish: float,
    now: float = None,
) -> str:
    """
    Compute human readable ETA range from expected_finish timestamp.

    Args:
        expected_finish: Unix timestamp when order expected to be ready
        now:             Unix timestamp for current time (optional)
                         Defaults to time_service.now().timestamp()

    Returns:
        ETA range string e.g. "15-20 min"
        Always a range. Never exact. Never negative.

    Never raises — failures return "15-20 min".
    """
    try:
        # ── 1. Resolve now ────────────────────────────────────────────────────

        if now is None:
            now = time_service.now().timestamp()

        # ── 2. Guard expected_finish ──────────────────────────────────────────

        if not isinstance(expected_finish, (int, float)):
            return DEFAULT_ETA

        # ── 3. Compute minutes remaining ─────────────────────────────────────

        minutes_remaining = (expected_finish - now) / 60

        if not math.isfinite(minutes_remaining):
            return DEFAULT_ETA

        # ── 4. Round to nearest 5 minutes ────────────────────────────────────

        lower = math.floor(minutes_remaining / 5) * 5
        upper = lower + 5

        # ── 5. Apply minimum floor ────────────────────────────────────────────

        lower = max(5, lower)
        upper = max(10, upper)

        # ── 6. Return range string ────────────────────────────────────────────

        return f"{lower}-{upper} min"

    except Exception as e:
        logger.warning(
            "eta_service: compute_eta failed expected_finish=%s: %s",
            expected_finish, str(e)
        )
        return DEFAULT_ETA
