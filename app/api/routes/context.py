"""
GET /context — Phase 10.

Returns current conversation context for a user identity.
"""

from fastapi import APIRouter, Depends

from app.api.dependencies import get_identity
from app.api.models.responses import ContextResponse
from app.core.context.context_provider import context_repository
from app.core.identity.user_identity import UserIdentity

router = APIRouter()


@router.get("/context", response_model=ContextResponse, include_in_schema=False)
def get_context(
    identity: UserIdentity = Depends(get_identity),
):
    state = context_repository.get_state(identity)
    phase = context_repository.get_phase(identity)
    slots = context_repository.get_slots(identity)
    lifecycle = context_repository.get_lifecycle_status(identity)
    attempt = context_repository.get_attempt(identity)

    return ContextResponse(
        state=state,
        phase=phase,
        slots=slots,
        lifecycle_status=lifecycle.value if lifecycle else None,
        attempt=attempt,
    )