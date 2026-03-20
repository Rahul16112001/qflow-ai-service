"""
Correlation ID Middleware — Phase 16A/16D.

Generates or accepts X-Correlation-ID on every request.
Injects into request.state and contextvars for downstream propagation.
Emits structured request lifecycle log at entry and exit.
"""

import uuid
import time
import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from app.context_vars import correlation_id_var, tenant_id_var, request_id_var, user_id_var

logger = logging.getLogger("request")

CORRELATION_HEADER = "X-Correlation-ID"


class CorrelationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        correlation_id = (
            request.headers.get(CORRELATION_HEADER)
            or str(uuid.uuid4())
        )
        request.state.correlation_id = correlation_id
        correlation_token = correlation_id_var.set(correlation_id)

        tenant_id = request.headers.get("X-Tenant-ID", "_unknown").strip()
        tenant_token = tenant_id_var.set(tenant_id or "_unknown")

        # Phase 7.2 — request_id and user_id trace vars
        request_id = str(uuid.uuid4())
        request_id_token = request_id_var.set(request_id)

        user_id = request.headers.get("X-User-ID", None)
        user_id_token = user_id_var.set(user_id)

        logger.info("request.start", extra={
            "method": request.method,
            "path": request.url.path,
        })

        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.info("request.end", extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": getattr(response, "status_code", 500),
                "duration_ms": duration_ms,
            })
            correlation_id_var.reset(correlation_token)
            tenant_id_var.reset(tenant_token)
            request_id_var.reset(request_id_token)
            user_id_var.reset(user_id_token)

        try:
            response.headers[CORRELATION_HEADER] = correlation_id
        except Exception:
            pass

        return response