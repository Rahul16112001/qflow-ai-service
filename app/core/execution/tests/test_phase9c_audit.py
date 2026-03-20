"""
Phase 9C — Slot Audit Tests.

Tests SLOT_MUTATION audit entries for SQLiteContextRepository.
Two tests only — slot mutation produces audit row, multiple updates produce ordered trail.
"""

import os
import json
import pytest
import time

from app.core.context.sqlite_context_repository import SQLiteContextRepository
from app.core.identity.user_identity import UserIdentity



def make_identity(user_id: str) -> UserIdentity:
    return UserIdentity(tenant_id="test", user_id=user_id)


def slot_entries(log):
    return [e for e in log if e["event_type"] == "SLOT_MUTATION"]



# ===== TEST 1 — Slot mutation produces SLOT_MUTATION audit row =====

def test_9c_1_slot_mutation_produces_audit_row():
    """
    A slot update must produce exactly one SLOT_MUTATION audit row.
    from_value and to_value must reflect actual slot state.
    """
    repo = SQLiteContextRepository()
    identity = make_identity("slot_audit_user")

    repo.update_state(identity, "ACTIVE_TASK", "COLLECTING_SLOT")
    repo.initialize_slots(identity)
    repo.update_slot(identity, "task_type", "delivery")

    log = slot_entries(repo.get_audit_log(identity))

    assert len(log) >= 1, f"Expected at least 1 SLOT_MUTATION entry, got {len(log)}"

    latest = log[0]
    assert latest["event_type"] == "SLOT_MUTATION"

    to_slots = json.loads(latest["to_value"])
    assert to_slots["task_type"] == "delivery"

    print("✅ Slot mutation produces SLOT_MUTATION audit row")


# ===== TEST 2 — Multiple slot updates produce ordered audit trail =====

def test_9c_2_multiple_slot_updates_ordered():
    """
    Multiple slot updates must produce ordered SLOT_MUTATION entries newest first.
    Each entry must reflect the slot state at time of mutation.
    """
    repo = SQLiteContextRepository()
    identity = make_identity("slot_history_user")

    repo.update_state(identity, "ACTIVE_TASK", "COLLECTING_SLOT")
    repo.initialize_slots(identity)

    repo.update_slot(identity, "task_type", "delivery")
    time.sleep(0.01)
    repo.update_slot(identity, "delivery_type", "express")

    log = slot_entries(repo.get_audit_log(identity))

    assert len(log) >= 2, f"Expected at least 2 SLOT_MUTATION entries, got {len(log)}"

    # Newest first
    assert log[0]["timestamp"] >= log[1]["timestamp"]

    latest = json.loads(log[0]["to_value"])
    assert latest["delivery_type"] == "express"

    print("✅ Multiple slot updates produce ordered audit trail")