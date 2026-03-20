"""
app/core/scheduling/time_parser.py

Phase 10 — TimeParser

Pure function. No I/O. No HTTP. No DB.
Input:  scheduled_time_text (str), now (datetime)
Output: datetime or None

Supported patterns:
  "30 min baad"         → now + 30 minutes
  "1 ghante baad"       → now + 60 minutes
  "7 baje"              → next occurrence of 7:00
  "8:15 pe"             → next occurrence of 8:15
  "kal subah 9 baje"    → tomorrow 9:00
  "aaj shaam 6 baje"    → today 18:00
  "kal raat 10 baje"    → tomorrow 22:00

🔒 RULES:
- Never raises — returns None on failure
- Returns datetime with tzinfo matching `now`
- All time resolution relative to `now` parameter
- No calls to time.time() or datetime.now() — uses `now` only
- Deterministic — same input always produces same output
"""

import re
import logging
from datetime import datetime, timedelta

logger = logging.getLogger("time_parser")


def parse_time(text: str, now: datetime) -> datetime | None:
    """
    Parse scheduled time from natural language text.

    Args:
        text: Raw text from slot — e.g. "kal subah 9 baje"
        now:  Current datetime — injected for determinism

    Returns:
        datetime of scheduled time, or None if unparseable

    Never raises.
    """
    try:
        if not text or not isinstance(text, str):
            return None

        text = text.lower().strip()

        # ── 1. Relative: "X min baad" ─────────────────────────────────────────
        # Fix 4 — improved regex: handles "minute", "minutes", "min" variants
        match = re.search(r'(\d+)\s*(?:minute?s?|min)\s*baad', text)
        if match:
            minutes = max(0, int(match.group(1)))
            return now + timedelta(minutes=minutes)

        # ── 2. Relative: "X ghante baad" ─────────────────────────────────────
        match = re.search(r'(\d+)\s*ghante?\s*baad', text)
        if match:
            hours = max(0, int(match.group(1)))
            return now + timedelta(hours=hours)

        # ── 3. Detect day context ─────────────────────────────────────────────
        is_tomorrow = 'kal' in text

        # ── 4. Detect time of day modifier ───────────────────────────────────
        # subah = morning — zero offset is intentional, hours are already AM
        hour_offset = 0
        if 'subah' in text:
            hour_offset = 0    # morning — AM hours used as-is
        elif 'dopahar' in text:
            hour_offset = 12   # afternoon
        elif 'shaam' in text:
            hour_offset = 12   # evening
        elif 'raat' in text:
            hour_offset = 12   # night

        # ── 5. Parse HH:MM format — "8:15 pe" ────────────────────────────────
        match = re.search(r'(\d{1,2}):(\d{2})', text)
        if match:
            hour = int(match.group(1))
            minute = int(match.group(2))
            # Fix 2 — clamp invalid values before resolving
            if hour > 23 or minute > 59:
                logger.warning(
                    "time_parser: invalid HH:MM hour=%s minute=%s", hour, minute
                )
                return None
            # Fix 1 — apply hour_offset to HH:MM pattern same as "X baje"
            if hour_offset and hour < 12:
                hour += hour_offset
            return _resolve_datetime(hour, minute, is_tomorrow, now)

        # ── 6. Parse "X baje" ─────────────────────────────────────────────────
        match = re.search(r'(\d{1,2})\s*baje', text)
        if match:
            hour = int(match.group(1))
            # Fix 3 — guard invalid hour before applying offset
            if hour > 23:
                logger.warning("time_parser: invalid hour=%s in baje pattern", hour)
                return None
            # Apply time-of-day shift for ambiguous hours (1-11)
            if hour_offset and hour < 12:
                hour += hour_offset
            return _resolve_datetime(hour, 0, is_tomorrow, now)

        logger.warning("time_parser: no pattern matched text=%s", text)
        return None

    except Exception as e:
        logger.warning("time_parser: parse failed text=%s: %s", text, str(e))
        return None


def _resolve_datetime(
    hour: int,
    minute: int,
    is_tomorrow: bool,
    now: datetime,
) -> datetime | None:
    """
    Resolve hour/minute to next occurrence datetime.

    If is_tomorrow — use tomorrow's date.
    If is_today — use today if time not yet passed, else tomorrow.
    """
    try:
        base_date = now.date()
        if is_tomorrow:
            base_date = base_date + timedelta(days=1)

        candidate = datetime(
            base_date.year,
            base_date.month,
            base_date.day,
            hour,
            minute,
            tzinfo=now.tzinfo,
        )

        # If today and time already passed — shift to tomorrow
        if not is_tomorrow and candidate <= now:
            candidate += timedelta(days=1)

        return candidate

    except Exception as e:
        logger.warning(
            "time_parser: resolve failed hour=%s minute=%s: %s",
            hour, minute, str(e)
        )
        return None