"""
Rate Limit Layer — Phase 10C.

API-level concern. No repository involvement. No orchestrator involvement.

🔒 DESIGN:
    - SQLAlchemy engine, same DB as context repository
    - Fixed window bucketing via integer division — no float drift
    - Single atomic transaction — no race window

🔒 CONTRACT:
    - Window: 60 seconds
    - Max requests per window: 30
    - check_and_increment returns True if rate limited, False if allowed
    - Cache hits never reach rate limiter — replays do not consume quota
"""

import time
from sqlalchemy import text
from app.db.engine import get_engine

WINDOW_SECONDS = 60
MAX_REQUESTS = 30


def check_and_increment(tenant_id: str, user_id: str, max_requests: int = MAX_REQUESTS) -> bool:
    """
    Atomically check and increment rate limit counter.

    Returns:
        True  — rate limited, request must be rejected
        False — allowed, counter incremented
    """
    current_window = int(time.time() // WINDOW_SECONDS)

    with get_engine().begin() as conn:
        # INSERT OR IGNORE — if another thread beat us to it, silently skip
        conn.execute(
            text(
                "INSERT OR IGNORE INTO rate_limits "
                "(tenant_id, user_id, window_start, request_count) "
                "VALUES (:tenant_id, :user_id, :window, 0)"
            ),
            {"tenant_id": tenant_id, "user_id": user_id, "window": current_window}
        )

        row = conn.execute(
            text(
                "SELECT request_count FROM rate_limits "
                "WHERE tenant_id = :tenant_id AND user_id = :user_id AND window_start = :window"
            ),
            {"tenant_id": tenant_id, "user_id": user_id, "window": current_window}
        ).fetchone()

        count = row[0]
        if count >= max_requests:
            return True

        conn.execute(
            text(
                "UPDATE rate_limits SET request_count = request_count + 1 "
                "WHERE tenant_id = :tenant_id AND user_id = :user_id AND window_start = :window"
            ),
            {"tenant_id": tenant_id, "user_id": user_id, "window": current_window}
        )
        return False


def reset_rate_limits() -> None:
    """Clear all rate limit records. Used for test isolation only."""
    with get_engine().begin() as conn:
        conn.execute(text("DELETE FROM rate_limits"))