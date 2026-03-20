"""
GET /v1/context — Phase 10B.

Public versioned context read endpoint.
"""

from fastapi import APIRouter, Depends

from app.api.dependencies import get_identity
from app.api.models.responses import ContextV1Response
from app.api.projections.context_projection import project_context
from app.core.identity.user_identity import UserIdentity

router = APIRouter()


@router.get("/v1/context", response_model=ContextV1Response)
def get_v1_context(identity: UserIdentity = Depends(get_identity)):
    return project_context(identity)