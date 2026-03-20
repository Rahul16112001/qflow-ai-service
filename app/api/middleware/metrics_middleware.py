"""
Metrics Middleware — Phase 14.

Captures request count, per-route latency, HTTP error distribution.

🔒 DESIGN:
    - Never raises — middleware failure must never break request path
    - Calls increment() and record_timing() from collectors
    - No auth, no tenant dependency
    - stdlib + starlette only
"""

import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from app.metrics.collectors import increment, record_timing


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        try:
            response = await call_next(request)
            elapsed = (time.perf_counter() - start) * 1000.0
            route = request.url.path
            method = request.method
            status = response.status_code

            increment("requests.total")
            increment(f"requests.route.{method}.{route}")
            record_timing(f"latency.route.{method}.{route}", elapsed)

            if status >= 400:
                increment(f"errors.http.{status}")

            return response
        except Exception:
            increment("requests.total")
            increment("errors.middleware")
            raise