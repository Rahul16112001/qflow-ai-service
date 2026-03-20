"""
TimeService — Phase 7.4

Single source of truth for all time operations.
All datetimes are UTC-aware — never naive.

🔒 RULES:
- Always use datetime.now(timezone.utc) — never utcnow()
- All returned datetimes are timezone-aware
- duration() requires two aware datetimes
- Single shared instance — import time_service singleton

Usage:
    from app.core.time.time_service import time_service

    now = time_service.now()
    utc = time_service.to_utc(some_dt)
    delta = time_service.duration(start, end)
"""

from datetime import datetime, timezone, timedelta


class TimeService:

    def now(self) -> datetime:
        """Current time as UTC aware datetime."""
        return datetime.now(timezone.utc)

    def to_utc(self, dt: datetime) -> datetime:
        """Convert any datetime to UTC aware."""
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    def duration(self, start: datetime, end: datetime) -> timedelta:
        """Duration between two aware datetimes."""
        return end - start


# Single shared instance
time_service = TimeService()

__all__ = ["time_service", "TimeService"]