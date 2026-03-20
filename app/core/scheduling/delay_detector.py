"""
app/core/scheduling/delay_detector.py

Phase 8.5 — DelayDetector

Pure function. No I/O. No HTTP. No DB.
Input:  old_expected_finish, new_expected_finish, delay_threshold_seconds
Output: dict with delayed bool and delay_seconds

🔒 RULES:
- Never raises
- Returns dict always
- Negative delay returns delayed: False
- Uses config.ETA_DELAY_THRESHOLD_MINUTES for default threshold
"""

import logging
import math

logger = logging.getLogger("delay_detector")


def detect_delay(
    old_expected_finish: float,
    new_expected_finish: float,
    delay_threshold_seconds: float = None,
) -> dict:
    """
    Detect meaningful delay between old and new expected_finish.

    Args:
        old_expected_finish:      Previous unix timestamp
        new_expected_finish:      Updated unix timestamp
        delay_threshold_seconds:  Threshold in seconds (default from config)

    Returns:
        {
            "delayed":        bool,
            "delay_seconds":  float
        }

    Never raises — failures return delayed: False, delay_seconds: 0.
    """
    try:
        # ── 1. Resolve threshold ──────────────────────────────────────────────

        if delay_threshold_seconds is None:
            from app.config import config
            delay_threshold_seconds = config.ETA_DELAY_THRESHOLD_MINUTES * 60

        # ── 2. Guard inputs ───────────────────────────────────────────────────

        if not isinstance(old_expected_finish, (int, float)):
            return {"delayed": False, "delay_seconds": 0}

        if not isinstance(new_expected_finish, (int, float)):
            return {"delayed": False, "delay_seconds": 0}

        if not math.isfinite(old_expected_finish) or not math.isfinite(new_expected_finish):
            return {"delayed": False, "delay_seconds": 0}

        # ── 3. Compute delay ──────────────────────────────────────────────────

        delay = new_expected_finish - old_expected_finish

        # ── 4. Negative delay — queue moved faster, not a delay ───────────────

        if delay <= 0:
            return {"delayed": False, "delay_seconds": delay}

        # ── 5. Compare against threshold ──────────────────────────────────────

        if delay >= delay_threshold_seconds:
            return {"delayed": True, "delay_seconds": delay}

        return {"delayed": False, "delay_seconds": delay}

    except Exception as e:
        logger.warning(
            "delay_detector: detect_delay failed: %s", str(e)
        )
        return {"delayed": False, "delay_seconds": 0}
