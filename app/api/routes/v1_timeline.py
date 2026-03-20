"""
GET /v1/timeline — Phase 10B.

Public versioned audit timeline endpoint.
Limit default 50, max 100.
"""

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_identity
from app.api.models.responses import TimelineResponse
from app.api.projections.timeline_projection import project_timeline, DEFAULT_LIMIT, MAX_LIMIT
from app.core.identity.user_identity import UserIdentity

router = APIRouter()


@router.get("/v1/timeline", response_model=TimelineResponse)
def get_v1_timeline(
    identity: UserIdentity = Depends(get_identity),
    limit: int = Query(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
):
    return project_timeline(identity, limit=limit)