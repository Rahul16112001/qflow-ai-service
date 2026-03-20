"""
Phase 9D — Invariant, Audit Regression, and Concurrency Tests.

Check 1: Boundary invariants
Check 2: Confirmed clean (context_manager.py is dead code — no active imports)
Check 3: Audit regression across all three event types
Check 4: Concurrency stress with audit
"""

import os
import json
import time
import pytest
import threading

from app.core.context.sqlite_context_repository import SQLiteContextRepository
from app.core.execution.execution_models import ExecutionLifecycleStatus
from app.core.execution.execution_recovery_service import ExecutionRecoveryService
from app.core.identity.user_identity import UserIdentity



def make_identity(user_id: str) -> UserIdentity:
    return UserIdentity(tenant_id="test", user_id=user_id)



# ===== CHECK 1 — Boundary Invariant Tests =====

def test_9d_1a_initiated_boundary_invariant():
    """
    After set_lifecycle_status(INITIATED):
    execution_id and execution_started_at must both be set.
    """
    repo = SQLiteContextRepository()
    identity = make_identity("invariant_user")

    repo.update_state(identity, "EXECUTING", None)
    repo.set_execution_id(identity, "exec_inv_001")
    repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)
    repo.set_execution_started_at(identity, time.time())

    assert repo.get_execution_id(identity) is not None, \
        "execution_id must be set when INITIATED"
    assert repo.get_execution_started_at(identity) is not None, \
        "execution_started_at must be set when INITIATED"

    print("✅ INITIATED boundary invariant holds")


def test_9d_1b_recovery_clears_started_at():
    """
    After recovery marks FAILED:
    execution_started_at must be None.
    lifecycle_status must be FAILED.
    """
    repo = SQLiteContextRepository()
    identity = make_identity("recovery_invariant_user")

    repo.update_state(identity, "EXECUTING", None)
    repo.set_execution_id(identity, "exec_inv_002")
    repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)
    repo.set_execution_started_at(identity, time.time() - 100)

    service = ExecutionRecoveryService(repo)
    service.scan_and_recover(timeout_seconds=10)

    assert repo.get_lifecycle_status(identity) == ExecutionLifecycleStatus.FAILED
    assert repo.get_execution_started_at(identity) is None, \
        "execution_started_at must be cleared after recovery"

    print("✅ Recovery clears started_at invariant holds")


def test_9d_1c_fresh_context_no_initiated():
    """
    Fresh context must never have lifecycle_status == INITIATED.
    No invariant applies — execution never crossed the boundary.
    """
    repo = SQLiteContextRepository()
    identity = make_identity("fresh_invariant_user")

    status = repo.get_lifecycle_status(identity)

    assert status != ExecutionLifecycleStatus.INITIATED, \
        "Fresh context must not have INITIATED lifecycle status"

    print("✅ Fresh context invariant holds")


# ===== CHECK 3 — Audit Regression Test =====

@pytest.mark.parametrize("event_type,setup_fn", [
    (
        "LIFECYCLE_TRANSITION",
        lambda repo, identity: (
            repo.update_state(identity, "EXECUTING", None),
            repo.set_execution_id(identity, "exec_reg_001"),
            repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)
        )
    ),
    (
        "STATE_TRANSITION",
        lambda repo, identity: (
            repo.update_state(identity, "ACTIVE_TASK", "COLLECTING_SLOT"),
        )
    ),
    (
        "SLOT_MUTATION",
        lambda repo, identity: (
            repo.update_state(identity, "ACTIVE_TASK", "COLLECTING_SLOT"),
            repo.initialize_slots(identity),
            repo.replace_slots(identity, {"domain": "food", "task_type": "delivery", "items": [], "delivery_type": None})
        )
    ),
])
def test_9d_3_audit_regression(event_type, setup_fn):
    """
    Each mutation type must produce at least one audit row of the correct event_type.
    """
    repo = SQLiteContextRepository()
    identity = make_identity(f"regression_{event_type}_user")

    before = len([
        e for e in repo.get_audit_log(identity)
        if e["event_type"] == event_type
    ])

    setup_fn(repo, identity)

    after = len([
        e for e in repo.get_audit_log(identity)
        if e["event_type"] == event_type
    ])

    assert after > before, \
        f"Expected {event_type} audit row after mutation, count unchanged at {before}"

    print(f"✅ Audit regression: {event_type} row written correctly")


# ===== CHECK 4 — Concurrency Stress With Audit =====

def test_9d_4_concurrency_stress_with_audit():
    """
    10 threads, same tenant, different users.
    Each thread performs 4 mutations.
    After join — assert total audit rows correct and all JSON clean.
    """
    repo = SQLiteContextRepository()
    num_threads = 10
    errors = []

    def worker(user_id: str):
        try:
            identity = UserIdentity(tenant_id="stress_tenant", user_id=user_id)
            repo.update_state(identity, "EXECUTING", None)
            repo.set_execution_id(identity, f"exec_{user_id}")
            repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)
            repo.set_execution_started_at(identity, time.time())
            repo.initialize_slots(identity)
            repo.replace_slots(identity, {
                "domain": "food",
                "task_type": "delivery",
                "items": [],
                "delivery_type": None
            })
            repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.SUCCESS)
        except Exception as e:
            errors.append(f"{user_id}: {e}")

    threads = [
        threading.Thread(target=worker, args=(f"stress_user_{i}",))
        for i in range(num_threads)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, f"Errors during stress run: {errors}"

    # Verify each user's audit log
    total_rows = 0
    for i in range(num_threads):
        identity = UserIdentity(tenant_id="stress_tenant", user_id=f"stress_user_{i}")
        log = repo.get_audit_log(identity)
        total_rows += len(log)

        for entry in log:
            assert entry["event_type"] in (
                "LIFECYCLE_TRANSITION", "STATE_TRANSITION", "SLOT_MUTATION"
            ), f"Unexpected event_type: {entry['event_type']}"
            assert entry["timestamp"] > 0

            # JSON-based event types must have valid JSON in from_value and to_value
            if entry["event_type"] in ("STATE_TRANSITION", "SLOT_MUTATION"):
                if entry["from_value"] is not None:
                    try:
                        json.loads(entry["from_value"])
                    except (json.JSONDecodeError, ValueError):
                        raise AssertionError(
                            f"Corrupted from_value JSON in {entry['event_type']}: {entry['from_value']}"
                        )
                try:
                    json.loads(entry["to_value"])
                except (json.JSONDecodeError, ValueError):
                    raise AssertionError(
                        f"Corrupted to_value JSON in {entry['event_type']}: {entry['to_value']}"
                    )

    # Each user produces at minimum: 1 STATE + 2 LIFECYCLE + 1 SLOT = 4 rows
    assert total_rows >= num_threads * 4, \
        f"Expected at least {num_threads * 4} audit rows, got {total_rows}"

    print(f"✅ Concurrency stress passed — {total_rows} audit rows across {num_threads} users")