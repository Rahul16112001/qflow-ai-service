import pytest
from app.core.orchestrator.orchestrator import orchestrator
from app.core.context.context_provider import context_repository
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain
from app.core.domains.shoes_domain import ShoesDomain


class TestLayer5Step3Setup:
    """Setup: Register domains."""
    
    @staticmethod
    def setup_all():
        """Initialize domains."""
        domain_registry.register_domain("food", FoodDomain())
        domain_registry.register_domain("shoes", ShoesDomain())
    
    def test_domains_ready(self):
        """Verify domains registered."""
        TestLayer5Step3Setup.setup_all()
        assert "food" in domain_registry.list_domains()
        assert "shoes" in domain_registry.list_domains()


# GLOBAL FIXTURE - outside all classes, zero indentation
@pytest.fixture(autouse=True)
def auto_setup_environment():
    """Setup before each test."""
    TestLayer5Step3Setup.setup_all()
    yield


class TestLayer5Step3SingleDomainConfirm:
    """Test single-domain confirm flow (Layer 4 backward compat)."""

    def test_001_single_domain_confirm_execution_ready(self):
        """Test: Single domain confirm → EXECUTION_READY (unchanged)."""
        print("\n--- TEST 001: Single Domain Confirm ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_001_user")
        
        # Setup to WAITING_CONFIRMATION
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 2}],
                "delivery_type": "delivery"
            }
        )
        
        # Confirm
        result = orchestrator.handle_message(identity, "confirm")
        
        # Verify Layer 4 behavior unchanged
        assert result["state"] == "EXECUTING"
        assert result["action"] == "CONFIRM"
        assert result["message_context"] == "EXECUTION_READY"
        assert "execution_payload" in result
        assert "hybrid_payload" not in result
        print("✅ Single-domain returns EXECUTION_READY (Layer 4 unchanged)")
        
        # Verify payload structure unchanged
        payload = result["execution_payload"]
        assert payload.domain == "food"
        assert hasattr(payload, "payload")
        print("✅ Execution payload structure identical to Layer 4")
    
    def test_002_single_domain_execution_mode_stored(self):
        """Test: Execution mode stored in context."""
        print("\n--- TEST 002: Execution Mode Stored ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_002_user")
        
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        orchestrator.handle_message(identity, "confirm")
        
        # Verify execution_mode in context
        mode = context_repository.get_execution_mode(identity)
        assert mode == "SINGLE_DOMAIN"
        print("✅ Execution mode 'SINGLE_DOMAIN' stored in context")
    
    def test_003_single_domain_not_in_slots(self):
        """Test: Execution mode NOT stored in slots (context only)."""
        print("\n--- TEST 003: Mode in Context, Not Slots ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_003_user")
        
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        orchestrator.handle_message(identity, "confirm")
        
        # Verify slots unchanged (no execution_mode field)
        context = context_repository.get_context(identity)
        slots = context["slots"]
        
        assert "execution_mode" not in slots
        print("✅ Execution mode NOT in slots (context-only, as designed)")


class TestLayer5Step3MultiDomainConfirm:
    """Test multi-domain confirm flow (new routing)."""

    def test_004_multi_domain_confirm_hybrid_ready(self):
        """Test: Multi-domain confirm → HYBRID_EXECUTION_READY."""
        print("\n--- TEST 004: Multi-Domain Confirm ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_004_user")
        
        # Setup to WAITING_CONFIRMATION
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [
                    {"name": "pizza", "quantity": 2},
                    {"name": "nike shoes", "quantity": 1}
                ],
                "delivery_type": "delivery"
            }
        )
        
        # Confirm
        result = orchestrator.handle_message(identity, "confirm")
        
        # Verify hybrid routing
        assert result["state"] == "EXECUTING"
        assert result["action"] == "CONFIRM_HYBRID"
        assert result["message_context"] == "HYBRID_EXECUTION_READY"
        assert result["execution_mode"] == "MULTI_DOMAIN"
        assert "hybrid_payload" in result
        assert "execution_payload" not in result
        print("✅ Multi-domain returns HYBRID_EXECUTION_READY")
    
    def test_005_multi_domain_hybrid_payload_structure(self):
        """Test: hybrid_payload contains split_result."""
        print("\n--- TEST 005: Hybrid Payload Structure ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_005_user")
        
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [
                    {"name": "pizza", "quantity": 1},
                    {"name": "running shoes", "quantity": 1}
                ],
                "delivery_type": "delivery"
            }
        )
        
        result = orchestrator.handle_message(identity, "confirm")
        
        # Verify hybrid_payload structure
        hybrid = result["hybrid_payload"]
        assert hybrid["mode"] == "MULTI_DOMAIN"
        assert hybrid["domain_count"] == 2
        assert "items_by_domain" in hybrid
        assert "food" in hybrid["items_by_domain"]
        assert "shoes" in hybrid["items_by_domain"]
        print("✅ Hybrid payload contains split_result")
    
    def test_006_multi_domain_execution_mode_stored(self):
        """Test: MULTI_DOMAIN execution mode stored."""
        print("\n--- TEST 006: Multi-Domain Mode Stored ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_006_user")
        
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [
                    {"name": "pizza", "quantity": 1},
                    {"name": "shoes", "quantity": 1}
                ],
                "delivery_type": "delivery"
            }
        )
        
        orchestrator.handle_message(identity, "confirm")
        
        # Verify execution_mode in context
        mode = context_repository.get_execution_mode(identity)
        assert mode == "MULTI_DOMAIN"
        print("✅ Execution mode 'MULTI_DOMAIN' stored in context")


class TestLayer5Step3ContextIntegrity:
    """Test context field initialization and behavior."""
    
    def test_007_execution_mode_default(self):
        """Test: execution_mode defaults to SINGLE_DOMAIN."""
        print("\n--- TEST 007: Default Execution Mode ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_007_user")
        
        # Check default
        context = context_repository.get_context(identity)
        assert context["execution_mode"] == "SINGLE_DOMAIN"
        print("✅ Execution mode defaults to SINGLE_DOMAIN")
    
    def test_008_execution_mode_persists(self):
        """Test: execution_mode persists across calls."""
        print("\n--- TEST 008: Mode Persistence ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_008_user")
        
        # Set mode
        context_repository.set_execution_mode(identity, "MULTI_DOMAIN")
        
        # Verify persists
        mode1 = context_repository.get_execution_mode(identity)
        mode2 = context_repository.get_execution_mode(identity)
        
        assert mode1 == "MULTI_DOMAIN"
        assert mode2 == "MULTI_DOMAIN"
        print("✅ Execution mode persists across calls")


class TestLayer5Step3NoRegression:
    """Verify Layer 4 behavior completely unchanged."""

    def test_009_layer4_single_execution_payload_identical(self):
        """Test: Layer 4 single-domain payload identical to before."""
        print("\n--- TEST 009: Layer 4 Payload Identical ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_009_user")
        
        # Single food item
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 2}],
                "delivery_type": "delivery"
            }
        )
        
        result = orchestrator.handle_message(identity, "confirm")
        
        # Expected Layer 4 structure
        assert result["state"] == "EXECUTING"
        assert result["action"] == "CONFIRM"
        assert result["message_context"] == "EXECUTION_READY"
        
        payload = result["execution_payload"]
        assert payload.domain == "food"
        assert payload.payload is not None
        
        # No Step 3 additions
        assert not hasattr(payload, "execution_mode")
        assert not hasattr(payload, "split_result")
        assert "hybrid_payload" not in result
        
        print("✅ Layer 4 single-domain structure preserved exactly")
    
    def test_010_layer4_test_compatibility(self):
        """Test: Layer 4 tests would still pass (simulation)."""
        print("\n--- TEST 010: Layer 4 Compatibility ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_010_user")
        
        # Simulate Layer 4 test
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        result = orchestrator.handle_message(identity, "confirm")
        
        # Layer 4 test would check these
        assert result["state"] == "EXECUTING"
        assert "execution_payload" in result
        assert result["execution_payload"].domain == "food"
        
        # Layer 4 test would NOT check execution_mode
        # (backward compatible - new field doesn't break old tests)
        
        print("✅ Layer 4 tests would still pass")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])