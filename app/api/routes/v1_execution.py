"""
GET /v1/execution — Phase 10B.

Public versioned execution state read endpoint.
"""

from fastapi import APIRouter, Depends

from app.api.dependencies import get_identity
from app.api.models.responses import ExecutionV1Response
from app.api.projections.execution_projection import project_execution
from app.core.identity.user_identity import UserIdentity

router = APIRouter()


@router.get("/v1/execution", response_model=ExecutionV1Response)
def get_v1_execution(identity: UserIdentity = Depends(get_identity)):
    return project_execution(identity)