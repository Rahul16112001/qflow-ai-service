"""
app/e2e/tests/test_hybrid_flow.py
E2E Test: Hybrid Multi-Domain Flow

Simulate:
- User orders from multiple domains
- Suggestions generated
- Execution split
- Results aggregated
- Partial success handling
- Cleanup discipline
"""

import pytest

from app.bootstrap import create_orchestrator
from app.core.identity.user_identity import UserIdentity
from app.core.context.context_provider import context_repository


class TestHybridFlow:
    """Hybrid multi-domain flow."""
    
    @pytest.fixture
    def setup(self):
        """Setup orchestrator and identity."""
        from unittest.mock import MagicMock
        orchestrator = create_orchestrator()

        # Mock item resolver — hybrid tests validate orchestration, not resolution
        mock_resolver = MagicMock()
        mock_resolver.resolve.side_effect = lambda shop_id, raw_items: (
            raw_items,
            [],
            True,
        )
        orchestrator.item_resolver = mock_resolver
        identity = UserIdentity(tenant_id="test_tenant", user_id="test_user_004")
        
        # ✅ Clear context at start
        context_repository.clear_context(identity)
        
        return {
            "orchestrator": orchestrator,
            "identity": identity
        }
    
    def test_001_multiple_items_single_domain(self, setup):
        """Multiple items, single domain (food)."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        # Start food domain
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        # Multiple food items
        result = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [
                    {"name": "pizza", "quantity": 2},
                    {"name": "burger", "quantity": 1}
                ],
                "delivery_type": "delivery"
            }
        )
        
        assert result["state"] == "WAITING_CONFIRMATION"
        suggestions = result.get("suggestions", [])
        assert len(suggestions) > 0, "Should have suggestions for food items"
        print(f"✅ Multiple items: got {len(suggestions)} suggestions")
        
        print("✅ TEST 001: Multiple items, single domain → suggestions")
    
    def test_002_sequential_domains(self, setup):
        """Sequential orders from different domains."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        print("\n--- Order 1: Food Domain ---")
        
        # Order 1: Food
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        result1 = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        assert result1["state"] == "WAITING_CONFIRMATION"
        print("✅ Food order ready for confirmation")
        
        # Confirm Order 1
        confirm1 = orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )
        assert confirm1["state"] == "EXECUTING"
        print("✅ Food order in EXECUTING")
        
        # Simulate execution result
        mock_result1 = {
            "overall_success": True,
            "partial_success": False,
            "results": [{
                "domain": "food",
                "success": True,
                "order_id": "ORDER_FOOD_1"
            }]
        }
        
        result = orchestrator.handle_execution_result(identity, mock_result1)
        
        # Verify back to IDLE
        context = context_repository.get_context(identity)
        assert context_repository.get_state(identity) == "IDLE"
        assert context["slots"] is None
        print("✅ Food order complete → IDLE (slots cleared)")
        
        print("\n--- Order 2: Shoes Domain ---")
        
        # Order 2: Shoes
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "shoes"}
        )
        
        result2 = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [{"name": "nike", "quantity": 1}],
                "delivery_type": "delivery",
                "size": "M"
            }
        )
        
        assert result2["state"] == "WAITING_CONFIRMATION"
        print("✅ Shoes order ready for confirmation")
        
        # Confirm Order 2
        confirm2 = orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )
        assert confirm2["state"] == "EXECUTING"
        print("✅ Shoes order in EXECUTING")
        
        # Simulate execution result for shoes
        mock_result2 = {
            "overall_success": True,
            "partial_success": False,
            "results": [{
                "domain": "shoes",
                "success": True,
                "order_id": "ORDER_SHOES_1"
            }]
        }
        
        orchestrator.handle_execution_result(identity, mock_result2)
        
        # Verify back to IDLE
        assert context_repository.get_state(identity) == "IDLE"
        print("✅ Shoes order complete → IDLE")
        
        print("✅ TEST 002: Sequential domain orders work")
    
    def test_003_shoes_domain_with_size(self, setup):
        """Shoes domain requires size parameter."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        # Start shoes task
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "shoes"}
        )
        
        # First attempt without size (incomplete)
        result = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [{"name": "shoes", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        # Should stay in COLLECTING_SLOT (size required)
        assert result["state"] == "ACTIVE_TASK"
        assert result["phase"] == "COLLECTING_SLOT"
        print("✅ Shoes without size: incomplete (COLLECTING_SLOT)")
        
        # Add size
        result = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "size": "L"
            }
        )
        
        # Now should transition
        assert result["state"] == "WAITING_CONFIRMATION"
        print("✅ Shoes with size: complete (WAITING_CONFIRMATION)")
        
        print("✅ TEST 003: Shoes domain size requirement enforced")
    
    def test_004_mixed_domains_same_order(self, setup):
        """HYBRID: Mixed domains (food + shoes) in single order."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        print("\n--- TEST 004: Mixed Domains (Food + Shoes) ---")
        
        # Start food task
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        # Add food items
        result = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [
                    {"name": "pizza", "quantity": 1},
                    {"name": "coke", "quantity": 2}
                ],
                "delivery_type": "delivery"
            }
        )
        
        assert result["state"] == "WAITING_CONFIRMATION"
        print("✅ Food items added")
        
        # NOTE: In true hybrid, user would add shoes to same order
        # For Phase 1, this tests the foundation is ready
        suggestions = result.get("suggestions", [])
        assert len(suggestions) > 0
        print(f"✅ Food suggestions: {len(suggestions)} shops")
        
        print("✅ TEST 004: Mixed domain foundation ready")
    
    def test_005_multi_domain_execution_payloads(self, setup):
        """HYBRID: Multiple execution payloads for different domains."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        print("\n--- TEST 005: Multi-Domain Execution Payloads ---")
        
        # Start food
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        # Confirm (should generate execution payload)
        result = orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )
        
        assert result["state"] == "EXECUTING"
        
        # For single domain, payload is singular
        payload = result.get("execution_payload")
        assert payload is not None
        assert payload.domain == "food"
        print(f"✅ Single-domain payload: {payload.domain}")
        
        # In true hybrid with multiple domains, would be:
        # payloads = result.get("execution_payloads", [])
        # assert len(payloads) == 2  # food + shoes
        
        print("✅ TEST 005: Execution payload structure ready for hybrid")
    
    def test_006_partial_success_metadata(self, setup):
        """HYBRID: Partial success (one domain succeeds, one fails)."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        print("\n--- TEST 006: Partial Success Metadata ---")
        
        # Start food
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )
        
        # Simulate multi-domain result with partial success
        # (food succeeds, shoes fails)
        partial_result = {
            "overall_success": False,  # At least one failed
            "partial_success": True,   # But at least one succeeded
            "results": [
                {
                    "domain": "food",
                    "success": True,
                    "order_id": "FOOD_001"
                },
                {
                    "domain": "shoes",
                    "success": False,
                    "failure_reason": {
                        "code": "out_of_stock",
                        "message": "Size L not available",
                        "retry_possible": True
                    }
                }
            ]
        }
        
        result = orchestrator.handle_execution_result(identity, partial_result)
        
        # On partial failure, should go to FAILURE state but preserve slots
        assert result["state"] == "FAILURE"
        assert result["phase"] == "REAL_WORLD_FAILURE"
        print("✅ Partial success → FAILURE state")
        
        context = context_repository.get_context(identity)
        assert context["slots"] is not None  # Preserved for retry
        print("✅ Slots preserved for retry after partial failure")
        
        print("✅ TEST 006: Partial success metadata handled correctly")
    
    def test_007_hybrid_cleanup_success_clears_slots(self, setup):
        """HYBRID: Full success clears slots, returns to IDLE."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        print("\n--- TEST 007: Hybrid Success Cleanup ---")
        
        # Start food
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )
        
        # Simulate successful multi-domain execution
        success_result = {
            "overall_success": True,
            "partial_success": False,
            "results": [
                {
                    "domain": "food",
                    "success": True,
                    "order_id": "FOOD_001"
                },
                {
                    "domain": "shoes",
                    "success": True,
                    "order_id": "SHOES_001"
                }
            ]
        }
        
        result = orchestrator.handle_execution_result(identity, success_result)
        
        # On full success, should go to IDLE
        assert result["state"] == "IDLE"
        assert result["phase"] is None
        print("✅ Full success → IDLE")
        
        context = context_repository.get_context(identity)
        assert context["slots"] is None  # Cleared after full success
        print("✅ Slots cleared after successful hybrid execution")
        
        print("✅ TEST 007: Hybrid cleanup discipline enforced")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])