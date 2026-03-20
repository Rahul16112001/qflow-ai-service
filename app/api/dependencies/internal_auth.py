"""
Internal Auth Dependency — Phase 15A.

Guards all /internal/* routes.
Tenant JWT must never authorize this path.
INTERNAL_API_KEY is read at request time to support runtime configuration
and test isolation via environment mutation.

Returns 503 (not 403) when INTERNAL_API_KEY is unset — the request is
not unauthorized, the service is misconfigured. Callers should alert on 503.
"""
import hmac
import os
from fastapi import Header, HTTPException, status


async def require_internal_key(
    x_internal_key: str = Header(default="", alias="X-Internal-Key"),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> None:
    # Reject mixed authentication — confused-deputy prevention
    if authorization:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant authentication not allowed on internal routes",
        )

    internal_key = os.getenv("INTERNAL_API_KEY", "")

    # Order matters: check key is configured before comparing,
    # otherwise empty-string header would pass against unconfigured key.
    if not internal_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Internal API key not configured",
        )

    # Constant-time comparison prevents timing attacks on the key value.
    if not hmac.compare_digest(x_internal_key, internal_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Internal route access denied",
        )