import pytest
from app.core.orchestrator.orchestrator import orchestrator
from app.core.context.context_provider import context_repository
from app.core.execution.multi_execution_controller import multi_execution_controller
from app.core.execution.execution_models import FailureCode
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain
from app.core.domains.shoes_domain import ShoesDomain
from app.core.execution.handlers.food_execution_handler import FoodExecutionHandler
from app.core.execution.handlers.shoes_execution_handler import ShoesExecutionHandler
from app.core.execution.execution_router import execution_router


class TestLayer5Step5Setup:
    """Setup: Register domains and handlers."""
    
    @staticmethod
    def setup_all():
        """Initialize."""
        domain_registry.register_domain("food", FoodDomain())
        domain_registry.register_domain("shoes", ShoesDomain())
        
        execution_router.register_handler("food", FoodExecutionHandler())
        execution_router.register_handler("shoes", ShoesExecutionHandler())
    
    def test_domains_ready(self):
        """Verify setup."""
        TestLayer5Step5Setup.setup_all()
        assert "food" in domain_registry.list_domains()


# GLOBAL FIXTURE - outside all classes, zero indentation
@pytest.fixture(autouse=True)
def auto_setup_environment():
    """Setup before each test."""
    TestLayer5Step5Setup.setup_all()
    yield


class TestLayer5Step5PartialSuccess:
    """Test partial success metadata injection."""

    def test_001_partial_success_metadata_structure(self):
        """Test: Partial success includes correct metadata."""
        print("\n--- TEST 001: Partial Success Metadata ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_001_user")
        
        # Start multi-domain order (one succeeds, one fails)
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [
                    {"name": "pizza", "quantity": 1},
                    {"name": "fail_shoes", "quantity": 1}
                ],
                "delivery_type": "delivery",
                "size": "M"
            }
        )
        
        result = orchestrator.handle_message(identity, "confirm")
        assert result["state"] == "EXECUTING"
        assert result["message_context"] == "HYBRID_EXECUTION_READY"
        
        # Get execution payloads
        payloads = result.get("execution_payloads", [])
        
        # Execute multi
        multi_result = multi_execution_controller.execute_all(payloads)
        
        # Handle execution
        result = orchestrator.handle_execution(identity, multi_result)
        
        # Verify failure state with metadata
        assert result["state"] == "FAILURE"
        assert result["phase"] == "REAL_WORLD_FAILURE"
        assert result["partial_success"] == True
        print("✅ Transitioned to FAILURE with partial_success flag")
        
        # Verify metadata structure
        failure_reason = result["failure_reason"]
        assert "metadata" in failure_reason
        
        metadata = failure_reason["metadata"]
        assert metadata["partial_success"] == True
        assert "successful_domains" in metadata
        assert "failed_domains" in metadata
        print("✅ Metadata contains partial_success, successful_domains, failed_domains")
    
    def test_002_successful_domains_list(self):
        """Test: successful_domains list is correct."""
        print("\n--- TEST 002: Successful Domains List ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_002_user")
        
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [
                    {"name": "pizza", "quantity": 1},
                    {"name": "fail_shoes", "quantity": 1}
                ],
                "delivery_type": "delivery",
                "size": "M"
            }
        )
        
        result = orchestrator.handle_message(identity, "confirm")
        payloads = result.get("execution_payloads", [])
        
        multi_result = multi_execution_controller.execute_all(payloads)
        result = orchestrator.handle_execution(identity, multi_result)
        
        metadata = result["failure_reason"]["metadata"]
        successful = metadata["successful_domains"]
        
        assert "food" in successful
        print(f"✅ Successful domains: {successful}")
    
    def test_003_failed_domains_list(self):
        """Test: failed_domains list is correct."""
        print("\n--- TEST 003: Failed Domains List ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_003_user")
        
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [
                    {"name": "pizza", "quantity": 1},
                    {"name": "fail_shoes", "quantity": 1}
                ],
                "delivery_type": "delivery",
                "size": "M"
            }
        )
        
        result = orchestrator.handle_message(identity, "confirm")
        payloads = result.get("execution_payloads", [])
        
        multi_result = multi_execution_controller.execute_all(payloads)
        result = orchestrator.handle_execution(identity, multi_result)
        
        metadata = result["failure_reason"]["metadata"]
        failed = metadata["failed_domains"]
        
        assert "shoes" in failed
        print(f"✅ Failed domains: {failed}")


class TestLayer5Step5AllSuccess:
    """Test multi-domain all success."""

    def test_004_all_success_no_metadata(self):
        """Test: All success returns to IDLE, no failure metadata."""
        print("\n--- TEST 004: All Success ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_004_user")
        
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
                "delivery_type": "delivery",
                "size": "M"
            }
        )
        
        result = orchestrator.handle_message(identity, "confirm")
        payloads = result.get("execution_payloads", [])
        
        multi_result = multi_execution_controller.execute_all(payloads)
        result = orchestrator.handle_execution(identity, multi_result)
        
        # Should be IDLE
        assert result["state"] == "IDLE"
        assert result["action"] == "EXECUTION_SUCCESS_MULTI"
        assert "failure_reason" not in result
        print("✅ All success → IDLE, no failure metadata")
        
        # Verify slots cleared
        slots = context_repository.get_slots(identity)
        assert slots is None
        print("✅ Slots cleared after multi success")


class TestLayer5Step5AllFail:
    """Test multi-domain all fail."""

    def test_005_all_fail_metadata(self):
        """Test: All fail includes metadata with no successful domains."""
        print("\n--- TEST 005: All Fail Metadata ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_005_user")
        
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [
                    {"name": "fail_order", "quantity": 1},
                    {"name": "fail_shoes", "quantity": 1}
                ],
                "delivery_type": "delivery",
                "size": "M"
            }
        )
        
        result = orchestrator.handle_message(identity, "confirm")
        payloads = result.get("execution_payloads", [])
        
        multi_result = multi_execution_controller.execute_all(payloads)
        result = orchestrator.handle_execution(identity, multi_result)
        
        # Should be FAILURE
        assert result["state"] == "FAILURE"
        assert result["phase"] == "REAL_WORLD_FAILURE"
        assert result["partial_success"] == False
        print("✅ All fail → FAILURE with partial_success=False")
        
        # Verify metadata
        metadata = result["failure_reason"]["metadata"]
        assert metadata["partial_success"] == False
        assert len(metadata["successful_domains"]) == 0
        assert len(metadata["failed_domains"]) == 2
        print("✅ Metadata shows 0 successful, 2 failed")


class TestLayer5Step5SlotPreservation:
    """Test slots preserved on hybrid failure."""

    def test_006_slots_preserved_on_partial_failure(self):
        """Test: Slots preserved after partial failure."""
        print("\n--- TEST 006: Slots Preserved ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_006_user")
        
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [
                    {"name": "pizza", "quantity": 2},
                    {"name": "fail_shoes", "quantity": 1}
                ],
                "delivery_type": "delivery",
                "size": "L"
            }
        )
        
        result = orchestrator.handle_message(identity, "confirm")
        payloads = result.get("execution_payloads", [])
        
        multi_result = multi_execution_controller.execute_all(payloads)
        result = orchestrator.handle_execution(identity, multi_result)
        
        # Should be FAILURE
        assert result["state"] == "FAILURE"
        
        # Verify slots preserved
        context = context_repository.get_context(identity)
        slots = context["slots"]
        assert slots is not None
        assert slots["domain"] == "food"
        assert len(slots["items"]) == 2
        print("✅ Slots preserved with 2 items")


class TestLayer5Step5RetryAfterHybrid:
    """Test retry after hybrid failure."""

    def test_007_retry_after_hybrid_failure(self):
        """Test: Can retry after hybrid failure."""
        print("\n--- TEST 007: Retry After Hybrid Failure ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_007_user")
        
        # First attempt: partial failure
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [
                    {"name": "pizza", "quantity": 1},
                    {"name": "fail_shoes", "quantity": 1}
                ],
                "delivery_type": "delivery",
                "size": "M"
            }
        )
        
        result = orchestrator.handle_message(identity, "confirm")
        payloads = result.get("execution_payloads", [])
        
        multi_result = multi_execution_controller.execute_all(payloads)
        result = orchestrator.handle_execution(identity, multi_result)
        
        assert result["state"] == "FAILURE"
        print("✅ First attempt: FAILURE (partial)")
        
        # Modify shoes item to valid one
        context = context_repository.get_context(identity)
        slots = context["slots"]
        updated_slots = context_repository.get_slots(identity)
        updated_slots["items"][1] = {"name": "running shoes", "quantity": 1}
        context_repository.replace_slots(identity, updated_slots)
        print("✅ Modified shoes item")
        
        # Manually transition back to WAITING_CONFIRMATION
        orchestrator._apply_transition(
            identity, "FAILURE", "REAL_WORLD_FAILURE",
            "WAITING_CONFIRMATION", None, "RETRY_REQUESTED"
        )
        
        # Confirm again
        result = orchestrator.handle_message(identity, "confirm")
        assert result["state"] == "EXECUTING"
        print("✅ Re-confirmed, back to EXECUTING")
        
        # Execute again
        payloads = result.get("execution_payloads", [])
        multi_result = multi_execution_controller.execute_all(payloads)
        result = orchestrator.handle_execution(identity, multi_result)
        
        # Should succeed this time
        assert result["state"] == "IDLE"
        print("✅ Retry successful → IDLE")


class TestLayer5Step5BackwardCompat:
    """Test backward compatibility."""

    def test_008_single_domain_no_metadata(self):
        """Test: Single-domain failures don't include metadata."""
        print("\n--- TEST 008: Single-Domain No Metadata ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_008_user")
        
        # Single food item that fails
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [{"name": "fail_order", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        result = orchestrator.handle_message(identity, "confirm")
        assert result["message_context"] == "EXECUTION_READY"
        
        execution_payload = result["execution_payload"]
        
        # Execute single
        from app.core.execution.execution_router import execution_router
        execution_result = execution_router.route_execution(execution_payload)
        
        # Handle
        result = orchestrator.handle_execution(identity, execution_result)
        
        # Should be FAILURE
        assert result["state"] == "FAILURE"
        
        # Verify no metadata in single-domain failure
        failure_reason = result["failure_reason"]
        assert "metadata" not in failure_reason or failure_reason.get("metadata") is None
        print("✅ Single-domain failure has no metadata")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])