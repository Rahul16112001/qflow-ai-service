"""
Audit Middleware — Phase 15D.

Logs structured audit record for every rejected request.
Captures tenant_id, user_id, route, reason, status_code.
Never raises — audit failure must never affect request path.
"""

import logging
import json
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger("audit")

AUDIT_ON_STATUS = {400, 401, 403, 404, 422, 429, 500, 503}


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        try:
            if response.status_code in AUDIT_ON_STATUS:
                record = {
                        "audit": True,
                        "status_code": response.status_code,
                        "method": request.method,
                        "path": request.url.path,
                        "tenant_id": request.headers.get("X-Tenant-ID", "_unknown"),
                        "user_id": request.headers.get("X-User-ID", "_unknown"),
                        "correlation_id": getattr(request.state, "correlation_id", "_unknown"),
                        "internal_key_present": bool(request.headers.get("X-Internal-Key")),
                        "authorization_present": bool(request.headers.get("Authorization")),
                    }
                logger.warning(json.dumps(record))
        except Exception:
            pass  # Audit failure never kills request

        return response