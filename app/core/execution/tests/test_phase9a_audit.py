"""
Phase 9A — Lifecycle Audit Tests.

Tests audit correctness for SQLiteContextRepository.
InMemory returns empty list by design — tested separately.
"""

import pytest
import time

from app.core.context.sqlite_context_repository import SQLiteContextRepository
from app.core.context.in_memory_context_repository import InMemoryContextRepository
from app.core.execution.execution_models import ExecutionLifecycleStatus
from app.core.identity.user_identity import UserIdentity


def make_identity(user_id: str) -> UserIdentity:
    return UserIdentity(tenant_id="test", user_id=user_id)


def lifecycle_entries(log):
    """Filter audit log to LIFECYCLE_TRANSITION entries only."""
    return [e for e in log if e["event_type"] == "LIFECYCLE_TRANSITION"]


# ===== TEST 1 — Lifecycle transition writes audit row =====

def test_9a_1_transition_writes_audit_row():
    """
    A lifecycle transition must produce exactly one audit row.
    """
    repo = SQLiteContextRepository()
    identity = make_identity("audit_user")

    repo.update_state(identity, "EXECUTING", None)
    repo.set_execution_id(identity, "exec_001")
    repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)

    log = lifecycle_entries(repo.get_audit_log(identity))

    assert len(log) == 1, f"Expected 1 audit entry, got {len(log)}"
    assert log[0]["event_type"] == "LIFECYCLE_TRANSITION"
    assert log[0]["from_value"] is None
    assert log[0]["to_value"] == "INITIATED"
    assert log[0]["execution_id"] == "exec_001"
    assert log[0]["timestamp"] > 0

    print("✅ Lifecycle transition writes audit row")


# ===== TEST 2 — from_value and to_value are correct =====

def test_9a_2_from_and_to_values_correct():
    """
    from_value and to_value must reflect actual transition values.
    None -> INITIATED, then INITIATED -> FAILED.
    """
    repo = SQLiteContextRepository()
    identity = make_identity("transition_user")

    repo.update_state(identity, "EXECUTING", None)
    repo.set_execution_id(identity, "exec_002")
    repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)
    repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.FAILED)

    log = lifecycle_entries(repo.get_audit_log(identity))

    assert len(log) == 2, f"Expected 2 audit entries, got {len(log)}"

    # Newest first
    assert log[0]["from_value"] == "INITIATED"
    assert log[0]["to_value"] == "FAILED"
    assert log[1]["from_value"] is None
    assert log[1]["to_value"] == "INITIATED"

    print("✅ from_value and to_value correct across multiple transitions")


# ===== TEST 3 — Failed transition writes no audit row =====

def test_9a_3_failed_transition_no_audit_row():
    """
    If lifecycle transition is invalid (raises), no audit row must be written.
    """
    repo = SQLiteContextRepository()
    identity = make_identity("invalid_user")

    repo.update_state(identity, "EXECUTING", None)
    repo.set_execution_id(identity, "exec_003")
    repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)

    # Attempt invalid transition INITIATED -> INITIATED (invalid self-transition)
    with pytest.raises((ValueError, Exception)):
        repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)

    log = lifecycle_entries(repo.get_audit_log(identity))

    # Only the first valid transition should be logged
    assert len(log) == 1, f"Expected 1 audit entry, got {len(log)}"
    assert log[0]["to_value"] == "INITIATED"

    print("✅ Invalid transition writes no audit row")


# ===== TEST 4 — InMemory returns empty list =====

def test_9a_4_inmemory_returns_empty_list():
    """
    InMemory get_audit_log must always return empty list.
    Audit is a persistence concern.
    """
    repo = InMemoryContextRepository()
    identity = make_identity("inmemory_user")

    repo.update_state(identity, "EXECUTING", None)
    repo.set_execution_id(identity, "exec_004")
    repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)

    log = repo.get_audit_log(identity)

    assert log == [], f"Expected empty list, got {log}"

    print("✅ InMemory get_audit_log returns empty list")


# ===== TEST 5 — Multi-transition history ordered newest first =====

def test_9a_5_multi_transition_history_ordered():
    """
    Multiple transitions must appear in audit log newest first.
    """
    repo = SQLiteContextRepository()
    identity = make_identity("history_user")

    repo.update_state(identity, "EXECUTING", None)
    repo.set_execution_id(identity, "exec_005")
    repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)
    time.sleep(0.01)
    repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.SUCCESS)

    log = lifecycle_entries(repo.get_audit_log(identity))

    assert len(log) == 2
    assert log[0]["to_value"] == "SUCCESS"
    assert log[1]["to_value"] == "INITIATED"
    assert log[0]["timestamp"] >= log[1]["timestamp"]

    print("✅ Multi-transition history ordered newest first")


# ===== TEST 6 — Recovery-triggered FAILED appears in audit =====

def test_9a_6_recovery_transition_audited():
    """
    Recovery-triggered FAILED must appear in audit log.
    A FAILED with no preceding user confirm is the crash signal.
    """
    from app.core.execution.execution_recovery_service import ExecutionRecoveryService

    repo = SQLiteContextRepository()
    identity = make_identity("recovery_audit_user")

    repo.update_state(identity, "EXECUTING", None)
    repo.set_execution_id(identity, "exec_006")
    repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)
    repo.set_execution_started_at(identity, time.time() - 100)

    service = ExecutionRecoveryService(repo)
    recovered = service.scan_and_recover(timeout_seconds=10)

    assert recovered == 1
    assert repo.get_lifecycle_status(identity) == ExecutionLifecycleStatus.FAILED

    log = lifecycle_entries(repo.get_audit_log(identity))

    assert len(log) == 2, f"Expected 2 entries (INITIATED + FAILED), got {len(log)}"
    assert log[0]["to_value"] == "FAILED"
    assert log[0]["from_value"] == "INITIATED"

    print("✅ Recovery-triggered FAILED appears in audit log")