from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


class TenantMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith("/internal"):
            return await call_next(request)

        # JWT path — identity extracted by get_identity(), skip header validation
        if request.headers.get("Authorization"):
            return await call_next(request)

        tenant_id = request.headers.get("X-Tenant-ID", "").strip()
        user_id = request.headers.get("X-User-ID", "").strip()

        if not tenant_id:
            return JSONResponse(
                status_code=400,
                content={"detail": "Missing required header: X-Tenant-ID"},
            )

        if not user_id:
            return JSONResponse(
                status_code=400,
                content={"detail": "Missing required header: X-User-ID"},
            )

        request.state.tenant_id = tenant_id
        request.state.user_id = user_id

        return await call_next(request)