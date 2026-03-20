# app/api/routes/internal_tenants.py

import logging
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional
from app.api.dependencies.internal_auth import require_internal_key

logger = logging.getLogger("internal_tenants")

router = APIRouter()


class TenantProvisionRequest(BaseModel):
    tenant_id: str
    domain: Optional[str] = None
    max_requests_per_minute: Optional[int] = 60
    allowed_domains: Optional[list] = None


@router.post(
    "/tenants/provision",
    dependencies=[Depends(require_internal_key)],
)
def provision_tenant_endpoint(body: TenantProvisionRequest):
    try:
        from app.api.tenant_store import provision_tenant

        # Default domain safety — prevents bad payload crashes
        domain = body.domain or "food"

        # Build allowed_domains — use provided list or default to domain
        allowed_domains = body.allowed_domains or [domain]

        provision_tenant(
            tenant_id=body.tenant_id,
            max_requests_per_minute=body.max_requests_per_minute or 60,
            allowed_domains=allowed_domains,
        )

        logger.info(
            "internal_tenants: provisioned tenant_id=%s domains=%s",
            body.tenant_id, allowed_domains,
        )

        return {"ok": True, "tenant_id": body.tenant_id}

    except Exception as e:
        logger.error("internal_tenants: provision failed tenant_id=%s error=%s",
                     body.tenant_id, str(e))
        return {"ok": False, "error": str(e)}