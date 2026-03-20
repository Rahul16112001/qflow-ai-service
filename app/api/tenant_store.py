"""
app/api/tenant_store.py
Tenant Store — Phase 11B.

Single responsibility — tenant registry.
SQLAlchemy engine, same DB as context repository.

🔒 DESIGN:
    - SQLAlchemy engine, same DB
    - 60s in-memory cache — avoids DB hit on every request
    - Cache invalidated on provision
"""

import json
import time
from typing import Optional
from sqlalchemy import text
from app.db.engine import get_engine

_CACHE_TTL = 60  # seconds

_cache: dict = {}  # {tenant_id: (tenant_dict, cached_at)}


def get_tenant(tenant_id: str) -> Optional[dict]:
    """
    Return tenant config dict or None if not found.
    Uses 60s in-memory cache to avoid DB hit on every request.
    """
    cached = _cache.get(tenant_id)
    if cached and time.time() - cached[1] < _CACHE_TTL:
        return cached[0]

    with get_engine().connect() as conn:
        row = conn.execute(
            text(
                "SELECT is_active, max_requests_per_minute, allowed_domains "
                "FROM tenants WHERE tenant_id = :tenant_id"
            ),
            {"tenant_id": tenant_id}
        ).fetchone()

    if row is None:
        return None

    tenant = {
        "is_active": bool(row[0]),
        "max_requests_per_minute": row[1],
        "allowed_domains": json.loads(row[2]),
    }
    _cache[tenant_id] = (tenant, time.time())
    return tenant


def provision_tenant(
    tenant_id: str,
    max_requests_per_minute: int,
    allowed_domains: list,
) -> None:
    """
    Provision or update a tenant.
    INSERT OR REPLACE — idempotent.
    Invalidates cache entry.
    # TODO: Replace INSERT OR REPLACE with INSERT ... ON CONFLICT DO UPDATE for Postgres
    """
    with get_engine().begin() as conn:
        conn.execute(
            text(
                "INSERT OR REPLACE INTO tenants "
                "(tenant_id, is_active, max_requests_per_minute, allowed_domains, created_at) "
                "VALUES (:tenant_id, 1, :max_requests_per_minute, :allowed_domains, :created_at)"
            ),
            {
                "tenant_id": tenant_id,
                "max_requests_per_minute": max_requests_per_minute,
                "allowed_domains": json.dumps(allowed_domains),
                "created_at": time.time(),
            }
        )
    _cache.pop(tenant_id, None)


def reset_tenants() -> None:
    """Clear all tenant records. Used for test isolation only."""
    with get_engine().begin() as conn:
        conn.execute(text("DELETE FROM tenants"))
    _cache.clear()