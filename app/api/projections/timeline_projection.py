"""
Timeline Projection — Phase 10B.

Pure read function. No mutation. No side effects.
Projects audit log into public v1 timeline schema.

Limit: default 50, max 100.
"""

from app.core.context.context_provider import context_repository
from app.core.identity.user_identity import UserIdentity

MAX_LIMIT = 100
DEFAULT_LIMIT = 50


def project_timeline(identity: UserIdentity, limit: int = DEFAULT_LIMIT) -> dict:
    """
    Project audit log into v1 public timeline schema.

    Args:
        identity: UserIdentity
        limit: Number of events to return. Capped at MAX_LIMIT.

    Returns:
        dict with events list
    """
    limit = min(limit, MAX_LIMIT)
    raw = context_repository.get_audit_log(identity, limit=limit)

    events = [
        {
            "event_type": entry["event_type"],
            "from": entry["from_value"],
            "to": entry["to_value"],
            "execution_id": entry["execution_id"],
            "timestamp": entry["timestamp"],
        }
        for entry in raw
    ]

    return {"events": events}