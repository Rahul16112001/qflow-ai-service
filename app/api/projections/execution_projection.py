"""
Execution Projection — Phase 10B.

Pure read function. No mutation. No side effects.
Projects execution state into public v1 execution schema.
"""

from app.core.context.context_provider import context_repository
from app.core.execution.execution_models import ExecutionLifecycleStatus
from app.core.identity.user_identity import UserIdentity


def project_execution(identity: UserIdentity) -> dict:
    """
    Project current execution state into v1 public schema.

    Returns:
        dict with execution_id, lifecycle_status, execution_mode,
        attempt, started_at, in_progress
    """
    execution_id = context_repository.get_execution_id(identity)
    lifecycle = context_repository.get_lifecycle_status(identity)
    execution_mode = context_repository.get_execution_mode(identity)
    attempt = context_repository.get_attempt(identity)
    started_at = context_repository.get_execution_started_at(identity)

    in_progress = lifecycle == ExecutionLifecycleStatus.INITIATED

    return {
        "execution_id": execution_id,
        "lifecycle_status": lifecycle.value if lifecycle else None,
        "execution_mode": execution_mode,
        "attempt": attempt,
        "started_at": started_at,
        "in_progress": in_progress,
    }