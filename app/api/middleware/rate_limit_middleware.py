"""
app/api/middleware/rate_limit_middleware.py

Phase 22B — System Hardening

Per-user rate limiting middleware.
100 requests/minute per user_id.
Identity-driven — not IP-based.

🔒 RULES:
- Never raises — passes request through on any error
- user_id extracted from request headers (X-User-ID)
- Falls back to IP if user_id not present
- In-memory — resets on restart (Phase 23 debt: Redis)
"""

import time
import logging
from collections import defaultdict
from threading import Lock
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger("rate_limit_middleware")

# ── Constants ──────────────────────────────────────────────────────────────────
RATE_LIMIT_REQUESTS = 100   # requests
RATE_LIMIT_WINDOW   = 60    # seconds


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Per-user rate limiting middleware.

    Tracks request counts per user_id in a sliding window.
    Returns HTTP 429 when limit exceeded.
    Never raises — passes through on any internal error.
    """

    def __init__(self, app, requests_per_window: int = RATE_LIMIT_REQUESTS,
                 window_seconds: int = RATE_LIMIT_WINDOW) -> None:
        super().__init__(app)
        self._requests_per_window = requests_per_window
        self._window_seconds      = window_seconds
        self._counters: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    async def dispatch(self, request: Request, call_next):
        try:
            # ── Extract user key ──────────────────────────────────────────────
            user_key = request.headers.get("X-User-ID") \
                or request.headers.get("x-user-id")

            if not user_key:
                user_key = request.client.host if request.client else "unknown"

            now = time.monotonic()

            with self._lock:
                # ── Evict expired timestamps ──────────────────────────────────
                window_start = now - self._window_seconds
                self._counters[user_key] = [
                    t for t in self._counters[user_key]
                    if t > window_start
                ]

                # ── Check limit ───────────────────────────────────────────────
                if len(self._counters[user_key]) >= self._requests_per_window:
                    logger.warning(
                        "rate_limit_middleware: limit exceeded user=%s "
                        "count=%d window=%ds",
                        user_key,
                        len(self._counters[user_key]),
                        self._window_seconds,
                    )
                    return JSONResponse(
                        status_code=429,
                        content={
                            "error":   "rate_limit_exceeded",
                            "message": "Too many requests. Please slow down.",
                            "limit":   self._requests_per_window,
                            "window":  self._window_seconds,
                        }
                    )

                # ── Record request ────────────────────────────────────────────
                self._counters[user_key].append(now)

            return await call_next(request)

        except Exception as e:
            logger.warning(
                "rate_limit_middleware: dispatch failed: %s — passing through",
                str(e)
            )
            return await call_next(request)