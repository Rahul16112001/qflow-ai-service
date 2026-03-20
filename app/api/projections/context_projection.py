"""
Context Projection — Phase 10B.

Pure read function. No mutation. No side effects.
Projects repository state into public v1 context schema.
"""

from app.core.context.context_provider import context_repository
from app.core.identity.user_identity import UserIdentity


def project_context(identity: UserIdentity) -> dict:
    """
    Project current context state into v1 public schema.

    Returns:
        dict with state, phase, slots, last_execution_id
    """
    return {
        "state": context_repository.get_state(identity),
        "phase": context_repository.get_phase(identity),
        "slots": context_repository.get_slots(identity),
        "last_execution_id": context_repository.get_last_execution_id(identity),
    }