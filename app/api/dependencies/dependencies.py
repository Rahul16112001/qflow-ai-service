"""
app/api/dependencies/dependencies.py
API Dependencies — Phase 11.

Identity resolution via JWT (primary) or headers (fallback for internal/test use).
"""
from fastapi import Depends, Header, HTTPException
from typing import Optional

import hmac
from app.api.auth import decode_token
from app.core.context.context_provider import context_repository
from app.core.execution.execution_recovery_service import ExecutionRecoveryService
from app.core.identity.user_identity import UserIdentity
from app.config import config

# Fail fast in production if JWT_SECRET missing
if config.ENV == "production" and not config.JWT_SECRET:
    raise RuntimeError("JWT_SECRET must be set in production")

# Run crash recovery before serving requests — Phase 8 design
_recovery = ExecutionRecoveryService(context_repository)
CRASH_TIMEOUT_SECONDS = config.CRASH_TIMEOUT_SECONDS

def run_crash_recovery() -> None:
    """Run crash recovery. Called at app startup — not at import time."""
    _recovery.scan_and_recover(timeout_seconds=CRASH_TIMEOUT_SECONDS)


def get_orchestrator():
    from app.bootstrap import get_orchestrator as _get
    return _get()


def get_identity(
    authorization: Optional[str] = Header(None),
    x_tenant_id: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
    x_internal_key: Optional[str] = Header(None, alias="X-Internal-Key"),
) -> UserIdentity:
    if authorization:
        if not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Invalid authorization format")
        token = authorization[7:]
        claims = decode_token(token)
        jwt_tenant = claims["tenant_id"]
        jwt_user = claims["user_id"]

        # Header/JWT mismatch → 401
        if x_tenant_id and x_tenant_id != jwt_tenant:
            raise HTTPException(status_code=401, detail="Identity mismatch")
        if x_user_id and x_user_id != jwt_user:
            raise HTTPException(status_code=401, detail="Identity mismatch")

        return UserIdentity(tenant_id=jwt_tenant, user_id=jwt_user)

    # Internal path — Node backend callers
    if x_tenant_id and x_user_id:
        expected = config.INTERNAL_API_KEY or ""
        # Skip key validation in non-production environments
        # Production always has INTERNAL_API_KEY set
        if expected and config.ENV == "production":
            provided = x_internal_key or ""
            if not hmac.compare_digest(
                expected.encode(), provided.encode()
            ):
                raise HTTPException(status_code=401, detail="Invalid internal key")
        elif expected and config.ENV != "production":
            # Dev/staging: validate if key is provided, skip if not
            provided = x_internal_key or ""
            if provided and not hmac.compare_digest(
                expected.encode(), provided.encode()
            ):
                raise HTTPException(status_code=401, detail="Invalid internal key")
        return UserIdentity(tenant_id=x_tenant_id, user_id=x_user_id)


def get_tenant_config(identity: UserIdentity = Depends(get_identity)) -> dict:
    from app.api.tenant_store import get_tenant
    tenant = get_tenant(identity.tenant_id)
    if tenant is None:
        raise HTTPException(status_code=403, detail="Tenant not provisioned")
    if not tenant["is_active"]:
        raise HTTPException(status_code=403, detail="Tenant suspended")
    return tenant