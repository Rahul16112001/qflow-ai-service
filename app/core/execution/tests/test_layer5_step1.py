import pytest
from app.core.orchestrator.slot_manager import slot_manager
from app.core.orchestrator.orchestrator import orchestrator
from app.core.context.context_provider import context_repository
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain
from app.core.domains.shoes_domain import ShoesDomain


class TestLayer5Step1Setup:
    """Setup: Register domains."""
    
    @staticmethod
    def setup_all():
        """Initialize domains."""
        domain_registry.register_domain("food", FoodDomain())
        domain_registry.register_domain("shoes", ShoesDomain())
    
    def test_domains_ready(self):
        """Verify domains registered."""
        TestLayer5Step1Setup.setup_all()
        assert "food" in domain_registry.list_domains()


class TestLayer5Step1DuplicateDetection:
    """Test duplicate item detection."""
    
    def test_001_no_duplicates_single_item(self):
        """Test: Single item (no duplicates possible)."""
        print("\n--- TEST 001: Single Item ---")
        
        items = [{"name": "pizza", "quantity": 2}]
        
        is_valid, error = slot_manager.validate_items_structure(items)
        
        assert is_valid == True
        assert error is None
        print("✅ Single item valid")
    
    def test_002_no_duplicates_multiple_items(self):
        """Test: Multiple items, no duplicates."""
        print("\n--- TEST 002: Multiple Items, No Duplicates ---")
        
        items = [
            {"name": "pizza", "quantity": 2},
            {"name": "coke", "quantity": 1},
            {"name": "salad", "quantity": 1}
        ]
        
        is_valid, error = slot_manager.validate_items_structure(items)
        
        assert is_valid == True
        assert error is None
        print("✅ Three unique items valid")
    
    def test_003_case_insensitive_duplicate(self):
        """Test: Duplicate detection is case-insensitive."""
        print("\n--- TEST 003: Case-Insensitive Duplicate ---")
        
        items = [
            {"name": "Pizza", "quantity": 1},
            {"name": "pizza", "quantity": 1}
        ]
        
        is_valid, error = slot_manager.validate_items_structure(items)
        
        assert is_valid == False
        assert "duplicate" in error.lower()
        print(f"✅ Duplicate detected: {error}")
    
    def test_004_exact_duplicate_different_quantity(self):
        """Test: Same item name with different quantity = still duplicate."""
        print("\n--- TEST 004: Exact Duplicate (Different Quantity) ---")
        
        items = [
            {"name": "pizza", "quantity": 2},
            {"name": "pizza", "quantity": 3}
        ]
        
        is_valid, error = slot_manager.validate_items_structure(items)
        
        assert is_valid == False
        assert "duplicate" in error.lower()
        print(f"✅ Duplicate rejected: {error}")
    
    def test_005_multiple_duplicates(self):
        """Test: Multiple different duplicate items."""
        print("\n--- TEST 005: Multiple Different Duplicates ---")
        
        items = [
            {"name": "pizza", "quantity": 1},
            {"name": "pizza", "quantity": 1},
            {"name": "coke", "quantity": 1},
            {"name": "coke", "quantity": 1}
        ]
        
        is_valid, error = slot_manager.validate_items_structure(items)
        
        assert is_valid == False
        assert "duplicate" in error.lower()
        print(f"✅ Duplicates detected: {error}")


class TestLayer5Step1MaxItems:
    """Test max items limit (20)."""
    
    def test_006_exactly_20_items(self):
        """Test: Exactly 20 items (at limit)."""
        print("\n--- TEST 006: Exactly 20 Items ---")
        
        items = [
            {"name": f"item_{i}", "quantity": 1}
            for i in range(20)
        ]
        
        is_valid, error = slot_manager.validate_items_structure(items)
        
        assert is_valid == True
        assert error is None
        print("✅ 20 items accepted (at limit)")
    
    def test_007_21_items_exceeds_limit(self):
        """Test: 21 items exceeds limit."""
        print("\n--- TEST 007: 21 Items (Exceeds Limit) ---")
        
        items = [
            {"name": f"item_{i}", "quantity": 1}
            for i in range(21)
        ]
        
        is_valid, error = slot_manager.validate_items_structure(items)
        
        assert is_valid == False
        assert "maximum 20" in error.lower()
        print(f"✅ 21 items rejected: {error}")
    
    def test_008_50_items_far_over_limit(self):
        """Test: 50 items far over limit."""
        print("\n--- TEST 008: 50 Items (Far Over) ---")
        
        items = [
            {"name": f"item_{i}", "quantity": 1}
            for i in range(50)
        ]
        
        is_valid, error = slot_manager.validate_items_structure(items)
        
        assert is_valid == False
        assert "maximum 20" in error.lower()
        print(f"✅ 50 items rejected: {error}")


class TestLayer5Step1QuantityValidation:
    """Test quantity validation (still per-item)."""
    
    def test_009_zero_quantity_invalid(self):
        """Test: Zero quantity invalid."""
        print("\n--- TEST 009: Zero Quantity ---")
        
        items = [{"name": "pizza", "quantity": 0}]
        
        is_valid, error = slot_manager.validate_items_structure(items)
        
        assert is_valid == False
        assert "quantity" in error.lower() and "> 0" in error
        print(f"✅ Zero quantity rejected: {error}")
    
    def test_010_negative_quantity_invalid(self):
        """Test: Negative quantity invalid."""
        print("\n--- TEST 010: Negative Quantity ---")
        
        items = [{"name": "pizza", "quantity": -5}]
        
        is_valid, error = slot_manager.validate_items_structure(items)
        
        assert is_valid == False
        assert "quantity" in error.lower()
        print(f"✅ Negative quantity rejected: {error}")
    
    def test_011_missing_quantity(self):
        """Test: Missing quantity."""
        print("\n--- TEST 011: Missing Quantity ---")
        
        items = [{"name": "pizza"}]
        
        is_valid, error = slot_manager.validate_items_structure(items)
        
        assert is_valid == False
        assert "quantity" in error.lower()
        print(f"✅ Missing quantity rejected: {error}")
    
    def test_012_float_quantity_invalid(self):
        """Test: Float quantity must be integer."""
        print("\n--- TEST 012: Float Quantity ---")
        
        items = [{"name": "pizza", "quantity": 2.5}]
        
        is_valid, error = slot_manager.validate_items_structure(items)
        
        assert is_valid == False
        assert "integer" in error.lower()
        print(f"✅ Float quantity rejected: {error}")


class TestLayer5Step1FullSlotValidation:
    """Test full slot validation with multi-item support."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step1Setup.setup_all()
        yield
    
    def test_013_multi_item_slots_complete(self):
        """Test: Multi-item slots complete validation."""
        print("\n--- TEST 013: Multi-Item Slots Complete ---")
        
        slots = {
            "domain": "food",
            "task_type": "order",
            "items": [
                {"name": "pizza", "quantity": 2},
                {"name": "coke", "quantity": 1},
                {"name": "salad", "quantity": 2}
            ],
            "delivery_type": "delivery"
        }
        
        domain = domain_registry.get_domain("food")
        is_complete, error = slot_manager.is_slots_complete(slots, domain)
        
        assert is_complete == True
        assert error is None
        print("✅ 3-item order slots complete")
    
    def test_014_multi_item_with_duplicate_incomplete(self):
        """Test: Multi-item with duplicate fails completeness."""
        print("\n--- TEST 014: Multi-Item With Duplicate ---")
        
        slots = {
            "domain": "food",
            "task_type": "order",
            "items": [
                {"name": "pizza", "quantity": 2},
                {"name": "pizza", "quantity": 1}
            ],
            "delivery_type": "delivery"
        }
        
        domain = domain_registry.get_domain("food")
        is_complete, error = slot_manager.is_slots_complete(slots, domain)
        
        assert is_complete == False
        assert "duplicate" in error.lower()
        print(f"✅ Duplicate items rejected: {error}")
    
    def test_015_orchestrator_rejects_duplicates(self):
        """Test: Orchestrator rejects duplicate items in flow."""
        print("\n--- TEST 015: Orchestrator Rejects Duplicates ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_015_user")
        
        # Start task
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        
        # Try to add duplicate items
        result = orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [
                    {"name": "pizza", "quantity": 2},
                    {"name": "pizza", "quantity": 1}
                ],
                "delivery_type": "delivery"
            }
        )
        
        # Should fail validation → FAILURE
        assert result["state"] == "FAILURE"
        assert result["phase"] == "VALIDATION_FAILURE"
        print("✅ Orchestrator rejected duplicate items")
        
        # Verify error message
        assert "duplicate" in result.get("error", "").lower()
        print(f"✅ Error message clear: {result.get('error')}")
    
    def test_016_orchestrator_rejects_too_many_items(self):
        """Test: Orchestrator rejects > 20 items."""
        print("\n--- TEST 016: Orchestrator Rejects 21+ Items ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_016_user")
        
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        
        # Try to add 25 items
        items = [{"name": f"item_{i}", "quantity": 1} for i in range(25)]
        
        result = orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": items,
                "delivery_type": "delivery"
            }
        )
        
        # Should fail validation
        assert result["state"] == "FAILURE"
        assert result["phase"] == "VALIDATION_FAILURE"
        assert "maximum 20" in result.get("error", "").lower()
        print("✅ Orchestrator rejected 25 items")


class TestLayer5Step1NoSchemaChange:
    """Verify no schema mutation occurred."""
    
    def test_017_slots_schema_unchanged(self):
        """Test: Slots schema still has same base structure."""
        print("\n--- TEST 017: Schema Integrity ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_017_user")
        
        context_repository.initialize_slots(identity)
        slots = context_repository.get_context(identity)["slots"]
        
        # Verify schema unchanged
        assert "domain" in slots
        assert "task_type" in slots
        assert "items" in slots
        assert "delivery_type" in slots
        
        # Verify no new fields added
        expected_keys = {"domain", "task_type", "items", "delivery_type"}
        actual_keys = set(slots.keys())
        
        assert actual_keys == expected_keys
        print(f"✅ Schema intact: {expected_keys}")
    
    def test_018_execution_layer_unaffected(self):
        """Test: Execution layer still works with multi-item orders."""
        print("\n--- TEST 018: Execution Layer Still Works ---")
        
        # This is an integration check
        # Multi-item orders should execute normally (sequentially in Layer 5 later)
        # For now, verify single-domain execution still works
        
        from app.tests.utils import make_identity
        identity = make_identity("test_001_user")
        
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        
        result = orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [
                    {"name": "pizza", "quantity": 2},
                    {"name": "coke", "quantity": 1}
                ],
                "delivery_type": "delivery"
            }
        )
        
        # Should move to WAITING_CONFIRMATION (multi-item still allowed in single domain)
        assert result["state"] == "WAITING_CONFIRMATION"
        print("✅ Execution layer accepts multi-item orders")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])