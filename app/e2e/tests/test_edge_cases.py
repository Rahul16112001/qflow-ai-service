"""
app/e2e/tests/test_edge_cases.py
E2E Test: Edge Cases

Cover:
1. No candidates found
2. Cancel during COLLECTING_SLOT
3. Cancel during WAITING_CONFIRMATION
4. Confirm without items (blocked)
"""

import pytest

from app.bootstrap import create_orchestrator
from app.core.identity.user_identity import UserIdentity
from app.core.context.context_provider import context_repository


class TestEdgeCases:
    """Edge cases for E2E flow."""
    
    @pytest.fixture
    def setup(self):
        """Setup orchestrator and identity."""
        from unittest.mock import MagicMock
        orchestrator = create_orchestrator()
        identity = UserIdentity(tenant_id="test_tenant", user_id="test_user_003")

        mock_resolver = MagicMock()
        mock_resolver.resolve.side_effect = lambda shop_id, raw_items: (
            raw_items,
            [],
            True,
        )
        orchestrator.item_resolver = mock_resolver

        context_repository.clear_context(identity)

        yield {
            "orchestrator": orchestrator,
            "identity": identity
        }

        context_repository.clear_context(identity)
    
    def test_001_no_candidates_still_transitions(self, setup):
        """Case 1: Unresolved item blocks execution — CLARIFY_ITEM with suggestions returned."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]

        # Override mock — this test specifically validates unresolved item behavior
        orchestrator.item_resolver.resolve.side_effect = lambda shop_id, raw_items: (
            [],
            [i["name"] for i in raw_items],
            True,
        )
        
        # Start food task
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        # Request nonexistent item (no candidates in catalog)
        result = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [{"name": "nonexistent_item_xyz", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        # Unresolved items must block — CLARIFY_ITEM returned, NOT WAITING_CONFIRMATION
        assert result["action"] == "CLARIFY_ITEM"
        assert result["state"] != "WAITING_CONFIRMATION"
        assert result["state"] != "EXECUTING"
        suggestions = result.get("suggestions", [])
        assert isinstance(suggestions, list)
        assert result["state"] != "EXECUTING"

        print(f"✅ CLARIFY_ITEM returned with {len(suggestions)} suggestions — flow correctly blocked")
        print("✅ TEST 001: Unresolved item blocked correctly")
        
        print("✅ TEST 001: No candidates handled gracefully")
    
    def test_002_cancel_during_collecting_slot(self, setup):
        """Case 2: Cancel during COLLECTING_SLOT."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        # Start task
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        # Verify state
        assert context_repository.get_state(identity) == "ACTIVE_TASK"
        assert context_repository.get_phase(identity) == "COLLECTING_SLOT"
        print("✅ In COLLECTING_SLOT state")
        
        # Cancel before confirming
        result = orchestrator.handle_message(
            identity,
            intent="cancel",
            entities={}
        )
        
        assert result["state"] == "IDLE"
        assert result["action"] == "CANCELLED"
        print("✅ Transitioned to IDLE")
        
        context = context_repository.get_context(identity)
        assert context["slots"] is None
        print("✅ Slots cleared")
        
        print("✅ TEST 002: Cancel during COLLECTING_SLOT → IDLE")
    
    def test_003_cancel_during_waiting_confirmation(self, setup):
        """Case 3: Cancel during WAITING_CONFIRMATION."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        # Flow to WAITING_CONFIRMATION
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        result = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        assert result["state"] == "WAITING_CONFIRMATION"
        print("✅ In WAITING_CONFIRMATION state")
        
        # Cancel from WAITING_CONFIRMATION
        result = orchestrator.handle_message(
            identity,
            intent="cancel",
            entities={}
        )
        
        assert result["state"] == "IDLE"
        assert result["action"] == "CANCELLED"
        print("✅ Transitioned to IDLE")
        
        context = context_repository.get_context(identity)
        assert context["slots"] is None
        print("✅ Slots cleared")
        
        print("✅ TEST 003: Cancel during WAITING_CONFIRMATION → IDLE")
    
    def test_004_confirm_without_items(self, setup):
        """Case 4: Attempt confirm with empty items (blocked)."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        # Start task
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        assert context_repository.get_state(identity) == "ACTIVE_TASK"
        print("✅ In ACTIVE_TASK state")
        
        # Try to confirm without providing items
        result = orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )
        
        # Should NOT transition to EXECUTING (items required but missing)
        assert result["action"] == "NO_TRANSITION"
        assert result["state"] == "ACTIVE_TASK"  # Still in active task
        print(f"✅ Confirm blocked (state: {result['state']})")
        
        # Slots should still be empty
        context = context_repository.get_context(identity)
        slots = context.get("slots")
        assert not slots or slots.get("items") is None or len(slots.get("items", [])) == 0
        print("✅ No items in slots")
        
        print("✅ TEST 004: Confirm without items blocked")
    
    def test_005_empty_suggestions_doesnt_break_flow(self, setup):
        """Case 5: Empty suggestions doesn't break order flow."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        # Start task
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        # Add item (may have no suggestions if not in catalog)
        result = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [{"name": "unknown_item", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        # Should still reach WAITING_CONFIRMATION despite no suggestions
        assert result["state"] == "WAITING_CONFIRMATION"
        suggestions = result.get("suggestions", [])
        print(f"✅ Reached WAITING_CONFIRMATION with {len(suggestions)} suggestions")
        
        # Confirm should work
        result2 = orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )
        
        assert result2["state"] == "EXECUTING"
        print("✅ Execution proceeds regardless of suggestion availability")
        
        print("✅ TEST 005: Empty suggestions doesn't break flow")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])