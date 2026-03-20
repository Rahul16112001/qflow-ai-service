"""
Phase 7D — SQLite Durability Test.

Proves context survives repository instance destruction and recreation.
"""
import pytest
from app.core.context.sqlite_context_repository import SQLiteContextRepository
from app.core.identity.user_identity import UserIdentity
from app.core.execution.execution_models import ExecutionLifecycleStatus



def test_context_survives_repository_restart():
    """
    Core durability invariant:
    State written by repo instance A must be readable by repo instance B
    opened against the same file — simulating process restart.
    """
    identity = UserIdentity(tenant_id="durability_tenant", user_id="durability_user")

    # ===== INSTANCE A — Write state =====
    repo_a = SQLiteContextRepository()

    repo_a.update_state(identity, "ACTIVE_TASK", "COLLECTING_SLOT")
    repo_a.initialize_slots(identity)
    repo_a.update_slot(identity, "domain", "food")
    repo_a.update_slot(identity, "task_type", "order")
    repo_a.update_slot(identity, "items", {"name": "pizza", "quantity": 2})
    repo_a.update_slot(identity, "delivery_type", "delivery")
    repo_a.update_state(identity, "WAITING_CONFIRMATION", None)
    repo_a.set_execution_mode(identity, "SINGLE_DOMAIN")
    repo_a.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)

    # Verify state in instance A
    assert repo_a.get_state(identity) == "WAITING_CONFIRMATION"
    assert repo_a.get_attempt(identity) == 1

    # ===== DESTROY INSTANCE A — simulate process restart =====
    del repo_a

    # ===== INSTANCE B — Read state from same file =====
    repo_b = SQLiteContextRepository()

    assert repo_b.get_state(identity) == "WAITING_CONFIRMATION"
    assert repo_b.get_phase(identity) is None
    assert repo_b.get_execution_mode(identity) == "SINGLE_DOMAIN"
    assert repo_b.get_attempt(identity) == 1

    slots = repo_b.get_slots(identity)
    assert slots is not None
    assert slots["domain"] == "food"
    assert slots["task_type"] == "order"
    assert slots["delivery_type"] == "delivery"
    assert any(i["name"] == "pizza" and i["quantity"] == 2 for i in slots["items"])

    lifecycle = repo_b.get_lifecycle_status(identity)
    assert lifecycle == ExecutionLifecycleStatus.INITIATED

    print("✅ All state preserved across repository restart")


def test_multiple_users_survive_restart():
    """
    Multi-tenant durability: all users' state preserved across restart.
    """
    users = [
        UserIdentity(tenant_id="tenant_a", user_id="user_1"),
        UserIdentity(tenant_id="tenant_a", user_id="user_2"),
        UserIdentity(tenant_id="tenant_b", user_id="user_1"),
    ]

    repo_a = SQLiteContextRepository()

    for i, identity in enumerate(users):
        repo_a.update_state(identity, "ACTIVE_TASK", f"phase_{i}")

    del repo_a

    repo_b = SQLiteContextRepository()

    for i, identity in enumerate(users):
        assert repo_b.get_state(identity) == "ACTIVE_TASK"
        assert repo_b.get_phase(identity) == f"phase_{i}"

    # Confirm tenant isolation — tenant_a/user_1 != tenant_b/user_1
    ctx_a = repo_b.get_context(UserIdentity(tenant_id="tenant_a", user_id="user_1"))
    ctx_b = repo_b.get_context(UserIdentity(tenant_id="tenant_b", user_id="user_1"))
    assert ctx_a["tenant_id"] == "tenant_a"
    assert ctx_b["tenant_id"] == "tenant_b"

    print("✅ Multi-tenant durability confirmed across restart")