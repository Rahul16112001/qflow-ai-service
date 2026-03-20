"""
Phase 8 — Crash Resilience Tests.

Tests 8.6.1 through 8.6.5 as specified.

All tests use InMemoryContextRepository for speed.
Test 5 uses file-backed SQLiteContextRepository for durability proof.
"""

import os
import time
import pytest
import threading

from app.core.context.in_memory_context_repository import InMemoryContextRepository
from app.core.context.sqlite_context_repository import SQLiteContextRepository
from app.core.execution.execution_recovery_service import ExecutionRecoveryService
from app.core.execution.execution_models import ExecutionLifecycleStatus
from app.core.identity.user_identity import UserIdentity

TIMEOUT = 10  # seconds — used across all tests


def make_identity(user_id: str) -> UserIdentity:
    return UserIdentity(tenant_id="test", user_id=user_id)


def seed_stale_execution(repo, identity, age_seconds):
    """Helper — seed an INITIATED execution that is `age_seconds` old."""
    repo.update_state(identity, "EXECUTING", None)
    repo.set_execution_id(identity, f"exec_{identity.user_id}")
    repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)
    repo.set_execution_started_at(identity, time.time() - age_seconds)


def seed_fresh_execution(repo, identity, age_seconds):
    """Helper — seed an INITIATED execution that is `age_seconds` old (not yet stale)."""
    repo.update_state(identity, "EXECUTING", None)
    repo.set_execution_id(identity, f"exec_{identity.user_id}")
    repo.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)
    repo.set_execution_started_at(identity, time.time() - age_seconds)


# ===== TEST 1 — Stale Execution Detection =====

def test_8_6_1_stale_execution_detected():
    """
    Stale execution (age > timeout) must appear in get_stale_executions.
    """
    repo = InMemoryContextRepository()
    identity = make_identity("stale_user")

    seed_stale_execution(repo, identity, age_seconds=100)

    stale = repo.get_stale_executions(timeout_seconds=TIMEOUT)

    assert identity in stale, \
        f"Expected {identity} in stale list, got {stale}"
    print("✅ Stale execution detected")


# ===== TEST 2 — Recovery Marks FAILED =====

def test_8_6_2_recovery_marks_failed():
    """
    Recovery must:
    - Set lifecycle to FAILED
    - Clear execution_started_at
    - Preserve attempt, state, phase, slots
    """
    repo = InMemoryContextRepository()
    identity = make_identity("recovery_user")

    repo.update_state(identity, "ACTIVE_TASK", "COLLECTING_SLOT")
    repo.initialize_slots(identity)
    repo.update_slot(identity, "domain", "food")
    repo.update_slot(identity, "task_type", "order")

    seed_stale_execution(repo, identity, age_seconds=100)

    attempt_before = repo.get_attempt(identity)
    state_before = repo.get_state(identity)

    service = ExecutionRecoveryService(repo)
    recovered = service.scan_and_recover(timeout_seconds=TIMEOUT)

    assert recovered == 1, f"Expected 1 recovered, got {recovered}"
    assert repo.get_lifecycle_status(identity) == ExecutionLifecycleStatus.FAILED
    assert repo.get_execution_started_at(identity) is None, \
        "execution_started_at should be cleared"
    assert repo.get_attempt(identity) == attempt_before, \
        "attempt must not be incremented by recovery"
    assert repo.get_state(identity) == state_before, \
        "state must not be modified by recovery"

    slots = repo.get_slots(identity)
    assert slots is not None
    assert slots.get("domain") == "food"
    assert slots.get("task_type") == "order"

    print("✅ Recovery marks FAILED, preserves attempt/state/slots")


# ===== TEST 3 — Non-Stale Execution Not Touched =====

def test_8_6_3_fresh_execution_not_touched():
    """
    Execution within timeout must not be recovered.
    """
    repo = InMemoryContextRepository()
    identity = make_identity("fresh_user")

    seed_fresh_execution(repo, identity, age_seconds=5)  # 5s old, timeout=10

    service = ExecutionRecoveryService(repo)
    recovered = service.scan_and_recover(timeout_seconds=TIMEOUT)

    assert recovered == 0, f"Expected 0 recovered, got {recovered}"
    assert repo.get_lifecycle_status(identity) == ExecutionLifecycleStatus.INITIATED, \
        "Fresh execution must remain INITIATED"
    assert repo.get_execution_started_at(identity) is not None, \
        "started_at must not be cleared for fresh execution"

    print("✅ Fresh execution not touched by recovery")


# ===== TEST 4 — Multi-Tenant Recovery =====

def test_8_6_4_multi_tenant_recovery():
    """
    Recovery must only affect stale executions.
    Fresh executions and other tenants must not be touched.
    """
    repo = InMemoryContextRepository()

    stale_1 = UserIdentity(tenant_id="tenant_a", user_id="stale_1")
    stale_2 = UserIdentity(tenant_id="tenant_b", user_id="stale_2")
    fresh_1 = UserIdentity(tenant_id="tenant_a", user_id="fresh_1")
    fresh_2 = UserIdentity(tenant_id="tenant_c", user_id="fresh_2")

    seed_stale_execution(repo, stale_1, age_seconds=100)
    seed_stale_execution(repo, stale_2, age_seconds=200)
    seed_fresh_execution(repo, fresh_1, age_seconds=3)
    seed_fresh_execution(repo, fresh_2, age_seconds=5)

    service = ExecutionRecoveryService(repo)
    recovered = service.scan_and_recover(timeout_seconds=TIMEOUT)

    # Stale ones recovered
    assert recovered == 2, f"Expected 2 recovered, got {recovered}"
    assert repo.get_lifecycle_status(stale_1) == ExecutionLifecycleStatus.FAILED
    assert repo.get_lifecycle_status(stale_2) == ExecutionLifecycleStatus.FAILED

    # Fresh ones untouched
    assert repo.get_lifecycle_status(fresh_1) == ExecutionLifecycleStatus.INITIATED
    assert repo.get_lifecycle_status(fresh_2) == ExecutionLifecycleStatus.INITIATED

    # No cross-tenant contamination
    assert repo.get_execution_started_at(fresh_1) is not None
    assert repo.get_execution_started_at(fresh_2) is not None

    print("✅ Multi-tenant recovery: stale affected, fresh untouched, no cross-tenant contamination")


# ===== TEST 5 — Persistence + Recovery (File-Backed) =====


def test_8_6_5_persistence_and_recovery():
    """
    Crash resilience across repository restart:
    1. Start execution (repo A)
    2. Simulate crash (destroy repo A)
    3. Restart repo (repo B, same file)
    4. Run recovery
    5. Assert FAILED state persisted
    """
    identity = make_identity("crash_user")

    # ===== INSTANCE A — start execution, then "crash" =====
    repo_a = SQLiteContextRepository()
    repo_a.update_state(identity, "ACTIVE_TASK", "COLLECTING_SLOT")
    repo_a.initialize_slots(identity)
    repo_a.update_slot(identity, "domain", "food")
    repo_a.update_slot(identity, "task_type", "order")
    seed_stale_execution(repo_a, identity, age_seconds=100)

    slots_before = repo_a.get_slots(identity)
    state_before = repo_a.get_state(identity)
    attempt_before = repo_a.get_attempt(identity)

    # Simulate crash
    del repo_a

    # ===== INSTANCE B — restart, run recovery =====
    repo_b = SQLiteContextRepository()
    service = ExecutionRecoveryService(repo_b)
    recovered = service.scan_and_recover(timeout_seconds=TIMEOUT)

    assert recovered == 1, f"Expected 1 recovered, got {recovered}"
    assert repo_b.get_lifecycle_status(identity) == ExecutionLifecycleStatus.FAILED
    assert repo_b.get_execution_started_at(identity) is None
    assert repo_b.get_attempt(identity) == attempt_before
    assert repo_b.get_state(identity) == state_before

    slots_after = repo_b.get_slots(identity)
    assert slots_after is not None
    assert slots_after.get("domain") == slots_before.get("domain")
    assert slots_after.get("task_type") == slots_before.get("task_type")

    # Teardown — clear seeded state from shared DB
    repo_b.clear_context(identity)

    print("✅ Crash + restart + recovery: FAILED persisted, slots/state/attempt preserved")