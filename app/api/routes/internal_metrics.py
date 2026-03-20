"""
Internal Metrics Endpoint — Phase 14.

GET /internal/metrics — returns collectors snapshot as JSON.
Requires X-Internal-Key header. Hidden from public docs.
"""

from fastapi import APIRouter, Depends
from app.api.dependencies.internal_auth import require_internal_key
from app.metrics.collectors import get_snapshot

router = APIRouter()


@router.get(
    "/internal/metrics",
    include_in_schema=False,
    dependencies=[Depends(require_internal_key)],
)
def get_metrics():
    return get_snapshot()