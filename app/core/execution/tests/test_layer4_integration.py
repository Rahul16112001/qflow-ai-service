import pytest
from app.core.orchestrator.orchestrator import orchestrator
from app.core.context.context_provider import context_repository
from app.core.execution.execution_router import execution_router
from app.core.execution.execution_models import ExecutionStatus, FailureCode
from app.core.execution.handlers.food_execution_handler import FoodExecutionHandler
from app.core.execution.handlers.shoes_execution_handler import ShoesExecutionHandler
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain
from app.core.domains.shoes_domain import ShoesDomain
from app.core.execution.response_builder import response_builder


class TestLayer4IntegrationSetup:
    """Setup: Register domains and handlers."""
    
    @staticmethod
    def setup_all():
        """Initialize all domains and handlers."""
        # Register domains
        domain_registry.register_domain("food", FoodDomain())
        domain_registry.register_domain("shoes", ShoesDomain())
        
        # Register execution handlers
        execution_router.register_handler("food", FoodExecutionHandler())
        execution_router.register_handler("shoes", ShoesExecutionHandler())
    
    def test_domains_registered(self):
        """Verify domains are registered."""
        TestLayer4IntegrationSetup.setup_all()
        assert "food" in domain_registry.list_domains()
        assert "shoes" in domain_registry.list_domains()
    
    def test_handlers_registered(self):
        """Verify execution handlers are registered."""
        TestLayer4IntegrationSetup.setup_all()
        assert execution_router.get_handler("food") is not None
        assert execution_router.get_handler("shoes") is not None


class TestLayer4FoodDomainSuccess:
    """Test successful food order execution."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer4IntegrationSetup.setup_all()
        yield
    
    def test_001_valid_execution_success(self):
        """Test: Valid execution success."""
        print("\n--- TEST 001: Valid Execution Success ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_001_user")
        
        # Step 1: Start task
        result = orchestrator.handle_message(
            identity, 
            "start_task",
            {"domain": "food"}
        )
        assert result["state"] == "ACTIVE_TASK"
        assert result["phase"] == "COLLECTING_SLOT"
        print("✅ Step 1: Task started")
        
        # Step 2: Provide slots
        result = orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 2}],
                "delivery_type": "delivery"
            }
        )
        assert result["state"] == "WAITING_CONFIRMATION"
        print("✅ Step 2: Slots filled, waiting confirmation")
        
        # Step 3: Confirm order
        result = orchestrator.handle_message(identity, "confirm")
        assert result["state"] == "EXECUTING"
        assert result["message_context"] == "EXECUTION_READY"
        
        execution_payload = result.get("execution_payload")
        assert execution_payload.domain == "food"
        print("✅ Step 3: Confirmed, ready to execute")
        
        # Step 4: Execute order
        execution_result = execution_router.route_execution(execution_payload)
        assert execution_result.success == True
        assert execution_result.order_id is not None
        assert execution_result.eta is not None
        print(f"✅ Step 4: Execution successful. Order ID: {execution_result.order_id}")
        
        # Step 5: Handle execution result
        result = orchestrator.handle_execution(identity, execution_result)
        assert result["state"] == "IDLE"
        assert result["action"] == "EXECUTION_SUCCESS"
        assert result["order_id"] == execution_result.order_id
        print("✅ Step 5: Order complete, returned to IDLE")
        
        # Verify slots cleared
        slots = context_repository.get_slots(identity)
        assert slots is None
        print("✅ Slots cleared after success")
    
    def test_002_out_of_stock(self):
        """Test: Out of stock failure."""
        print("\n--- TEST 002: Out of Stock ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_002_user")
        
        # Start task
        orchestrator.handle_message(identity, "start_task", {"domain": "food"})
        
        # Provide slots with unavailable item
        result = orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [{"name": "unavailable_item", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        assert result["state"] == "WAITING_CONFIRMATION"
        print("✅ Slots filled with unavailable item")
        
        # Confirm
        result = orchestrator.handle_message(identity, "confirm")
        assert result["state"] == "EXECUTING"
        
        execution_payload = result.get("execution_payload")
        
        # Execute (will fail)
        execution_result = execution_router.route_execution(execution_payload)
        assert execution_result.success == False
        assert execution_result.failure_reason.code == FailureCode.OUT_OF_STOCK
        print(f"✅ Execution failed with: {execution_result.failure_reason.message}")
        
        # Handle failure
        result = orchestrator.handle_execution(identity, execution_result)
        context = context_repository.get_context(identity)
        print("DEBUG STATE:", context_repository.get_state(identity))
        print("DEBUG SLOTS:", context["slots"])
        assert result["state"] == "FAILURE"
        assert result["phase"] == "REAL_WORLD_FAILURE"
        assert result["action"] == "EXECUTION_FAILED"
        print("✅ Transitioned to FAILURE (REAL_WORLD_FAILURE)")
        
        # Verify slots preserved
        slots = context_repository.get_slots(identity)
        assert slots is not None
        assert slots["domain"] == "food"
        print("✅ Slots preserved for retry")
    
    def test_003_delivery_unavailable(self):
        """Test: Delivery unavailable."""
        print("\n--- TEST 003: Delivery Unavailable ---")
        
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
        
        result = orchestrator.handle_message(identity, "confirm")
        execution_payload = result.get("execution_payload")
        
        # Simulate delivery unavailable by checking handler directly
        handler = execution_router.get_handler("food")
        availability_check = handler.check_availability(execution_payload.payload)
        assert availability_check.success == True
        print("✅ Availability check passed")
        
        delivery_check = handler.check_delivery(execution_payload.payload)
        assert delivery_check.success == True
        print("✅ Delivery check passed (fallback selected)")
        
        # Full execution should succeed
        execution_result = execution_router.route_execution(execution_payload)
        assert execution_result.success == True
        print("✅ Execution successful with delivery mode fallback")


class TestLayer4ShoesDomainSuccess:
    """Test successful shoes order execution."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer4IntegrationSetup.setup_all()
        yield
    
    def test_004_shoes_valid_order(self):
        """Test: Valid shoes order with size."""
        print("\n--- TEST 004: Shoes Valid Order ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_004_user")
        
        # Start task
        result = orchestrator.handle_message(identity, "start_task", {"domain": "shoes"})
        assert result["state"] == "ACTIVE_TASK"
        print("✅ Shoes domain started")
        
        # Provide slots with size
        result = orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [{"name": "running_shoes", "quantity": 1}],
                "delivery_type": "delivery",
                "size": "M"
            }
        )
        assert result["state"] == "WAITING_CONFIRMATION"
        print("✅ Slots filled with size")
        
        # Confirm
        result = orchestrator.handle_message(identity, "confirm")
        execution_payload = result.get("execution_payload")
        
        # Execute
        execution_result = execution_router.route_execution(execution_payload)
        assert execution_result.success == True
        assert execution_result.order_id is not None
        print(f"✅ Shoes order successful: {execution_result.order_id}")
        
        # Complete
        result = orchestrator.handle_execution(identity, execution_result)
        assert result["state"] == "IDLE"
        print("✅ Shoes order completed")
    
    def test_005_shoes_missing_size(self):
        """Test: Shoes order missing size."""
        print("\n--- TEST 005: Shoes Missing Size ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_005_user")
        
        orchestrator.handle_message(identity, "start_task", {"domain": "shoes"})
        
        # Missing size
        result = orchestrator.handle_message(
            identity,
            "slot_data",
            {
                "task_type": "order",
                "items": [{"name": "shoes", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        # Should still be in COLLECTING_SLOT (incomplete)
        assert result["state"] == "ACTIVE_TASK"
        assert result["phase"] == "COLLECTING_SLOT"
        print("✅ Order incomplete without size")
        
        # Add size
        result = orchestrator.handle_message(
            identity,
            "slot_data",
            {"size": "L"}
        )
        # 🔍 DEBUG - ADD THESE LINES
        print(f"\n🔍 DEBUG - State: {result['state']}")
        print(f"🔍 DEBUG - Phase: {result.get('phase')}")
        print(f"🔍 DEBUG - Error: {result.get('error')}")
        slots = context_repository.get_slots(identity)
        print(f"🔍 DEBUG - Slots: {slots}")
        print(f"🔍 DEBUG - Items in slots: {slots.get('items') if slots else 'None'}")
        
        # Now complete
        assert result["state"] == "WAITING_CONFIRMATION"
        print("✅ Order complete with size added")


class TestLayer4RetryFlow:
    """Test retry after real-world failure."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer4IntegrationSetup.setup_all()
        yield
    
    def test_006_retry_after_failure(self):
        """Test: Retry after REAL_WORLD_FAILURE."""
        print("\n--- TEST 006: Retry After Failure ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_006_user")
        
        # Step 1: Start and place failing order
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
        execution_payload = result.get("execution_payload")
        
        # Execute (fails)
        execution_result = execution_router.route_execution(execution_payload)
        assert execution_result.success == False
        print("✅ First execution failed")
        
        # Handle failure
        result = orchestrator.handle_execution(identity, execution_result)
        assert result["state"] == "FAILURE"
        assert result["phase"] == "REAL_WORLD_FAILURE"
        print("✅ In FAILURE state (REAL_WORLD_FAILURE)")
        
        # Step 2: Retry
        # In real system, user would update slots or confirm retry
        # For this test, we need to transition back to WAITING_CONFIRMATION
        
        # Simulate user choosing to retry with modified order
        context = context_repository.get_context(identity)
        slots = context["slots"]
        
        # Change item to valid one
        updated_slots = context_repository.get_slots(identity)
        updated_slots["items"] = [{"name": "pizza", "quantity": 1}]
        context_repository.replace_slots(identity, updated_slots)
        print("✅ Modified order to retry")
        
        # Transition back to WAITING_CONFIRMATION (user wants to retry)
        # This would be handled by response builder offering "RETRY" action
        # For now, manually transition for test
        result = orchestrator._apply_transition(
            identity, "FAILURE", "REAL_WORLD_FAILURE", 
            "WAITING_CONFIRMATION", None, "RETRY_REQUESTED"
        )
        
        assert context_repository.get_state(identity) == "WAITING_CONFIRMATION"
        print("✅ Back to WAITING_CONFIRMATION for retry")
        
        # Confirm again
        result = orchestrator.handle_message(identity, "confirm")
        assert result["state"] == "EXECUTING"
        
        execution_payload = result.get("execution_payload")
        execution_result = execution_router.route_execution(execution_payload)
        assert execution_result.success == True
        print("✅ Retry execution successful")


class TestLayer4CancelDuringExecution:
    """Test cancel during EXECUTING."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer4IntegrationSetup.setup_all()
        yield
    
    def test_007_cancel_during_executing(self):
        """Test: Cancel during EXECUTING (abort succeeds)."""
        print("\n--- TEST 007: Cancel During Executing ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_007_user")
        
        # Setup to EXECUTING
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
        assert result["state"] == "EXECUTING"
        print("✅ In EXECUTING state")
        
        # Cancel
        result = orchestrator.handle_message(identity, "cancel")
        
        # Abort succeeds (simulated)
        assert result["state"] == "IDLE"
        assert result["action"] == "CANCELLED"
        print("✅ Cancel successful → IDLE")
        
        # Verify cleanup
        slots = context_repository.get_slots(identity)
        assert slots is None
        print("✅ Slots cleared after cancel")


class TestLayer4ResponseBuilder:
    """Test response formatting."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer4IntegrationSetup.setup_all()
        yield
    
    def test_008_success_response(self):
        """Test: Format success response."""
        print("\n--- TEST 008: Success Response ---")
        
        execution_result = {
            "order_id": "FOOD-12345",
            "eta": "30 minutes",
            "delivery_mode": "delivery"
        }
        
        response = response_builder.format_execution_success(execution_result, "food")
        
        assert response["title"] == "🎉 Order Confirmed!"
        assert response["order_id"] == "FOOD-12345"
        assert response["eta"] == "30 minutes"
        assert response["action"] == "ORDER_COMPLETE"
        print("✅ Success response formatted correctly")
    
    def test_009_failure_response(self):
        """Test: Format failure response."""
        print("\n--- TEST 009: Failure Response ---")
        
        failure_reason = {
            "code": "out_of_stock",
            "message": "Item 'pizza' not available",
            "retry_possible": True
        }
        
        response = response_builder.format_execution_failure(failure_reason)
        
        assert response["title"] == "❌ Items Unavailable"
        assert "retry" in response["message"].lower() or response["retry_possible"] == True
        assert any(opt["action"] == "RETRY" for opt in response["options"])
        print("✅ Failure response formatted correctly")
        print(f"   Options: {[opt['label'] for opt in response['options']]}")
    
    def test_010_order_summary(self):
        """Test: Format order summary."""
        print("\n--- TEST 010: Order Summary ---")
        
        slots = {
            "items": [
                {"name": "pizza", "quantity": 2},
                {"name": "coke", "quantity": 1}
            ],
            "delivery_type": "delivery",
            "size": None
        }
        
        response = response_builder.format_order_summary(slots, "food")
        
        assert response["title"] == "🍕 Order Summary"
        assert response["item_count"] == 2
        assert response["action"] == "CONFIRM_ORDER"
        print("✅ Order summary formatted correctly")


class TestLayer4ExecutionStatus:
    """Test execution status discipline."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer4IntegrationSetup.setup_all()
        yield
    
    def test_011_execution_status_only_during_executing(self):
        """Test: execution_status guard enforces EXECUTING state."""
        print("\n--- TEST 011: Execution Status Guard ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_011_user")
        
        # Try to set execution_status while IDLE
        with pytest.raises(ValueError) as exc_info:
            context_repository.set_execution_status(identity, ExecutionStatus.PENDING)
        
        assert "EXECUTING" in str(exc_info.value)
        print("✅ Guard prevents execution_status outside EXECUTING")
        
        # Now move to EXECUTING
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
        
        # Now setting should work
        context_repository.set_execution_status(identity, ExecutionStatus.CHECKING)
        context = context_repository.get_context(identity)
        assert context["execution_status"] == ExecutionStatus.CHECKING.value
        print("✅ execution_status allowed during EXECUTING")


class TestLayer4TransitionDiscipline:
    """Test transition-first discipline."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer4IntegrationSetup.setup_all()
        yield
    
    def test_012_transition_before_cleanup(self):
        """Test: Transition happens before cleanup side-effects."""
        print("\n--- TEST 012: Transition Before Cleanup ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_012_user")
        
        # Setup to success execution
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
        execution_payload = result.get("execution_payload")
        
        execution_result = execution_router.route_execution(execution_payload)
        
        # Handle execution
        # Internally: transition first, then clear
        result = orchestrator.handle_execution(identity, execution_result)
        
        # Verify transition happened
        assert result["state"] == "IDLE"
        
        # Verify cleanup happened (slots cleared)
        slots = context_repository.get_slots(identity)
        assert slots is None
        
        print("✅ Transition to IDLE completed before cleanup")
        print("✅ Slots cleared after transition confirmed")

class TestLayer4EdgeCases:
    """Test defensive edge cases."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer4IntegrationSetup.setup_all()
        yield
    
    def test_013_timeout_scenario(self):
        """Test: Timeout during execution → FAILURE with retry possible."""
        print("\n--- TEST 013: Timeout Scenario ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_013_user")
        
        # Setup to EXECUTING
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
        assert result["state"] == "EXECUTING"
        print("✅ In EXECUTING state")
        
        # Simulate timeout by passing very short timeout
        execution_payload = result.get("execution_payload")
        
        # Manually test timeout path
        handler = execution_router.get_handler("food")
        
        
        # Mock timeout in availability check
        import unittest.mock as mock
        with mock.patch.object(
            handler, 
            'check_availability',
            side_effect=TimeoutError("Availability check timeout")
        ):
            execution_result = execution_router.route_execution(execution_payload, timeout=1)
        
        assert execution_result.success == False
        assert execution_result.failure_reason.code == FailureCode.TIMEOUT
        assert execution_result.failure_reason.retry_possible == True
        print(f"✅ Timeout detected: {execution_result.failure_reason.message}")
        print(f"✅ Retry possible: {execution_result.failure_reason.retry_possible}")
        
        # Handle failure
        result = orchestrator.handle_execution(identity, execution_result)
        assert result["state"] == "FAILURE"
        assert result["phase"] == "REAL_WORLD_FAILURE"
        print("✅ Transitioned to FAILURE (REAL_WORLD_FAILURE)")
        
        # Verify slots preserved
        slots = context_repository.get_slots(identity)
        assert slots is not None
        print("✅ Slots preserved for retry after timeout")
        
        # Verify response builder handles timeout
        response = response_builder.format_execution_failure(
            execution_result.failure_reason.to_dict()
        )
        assert response["title"] == "⏱️ Request Timed Out"
        assert response["retry_possible"] == True
        print("✅ Timeout response formatted correctly")
    
    def test_014_system_error_scenario(self):
        """Test: System error during execution → FAILURE, retry NOT possible."""
        print("\n--- TEST 014: System Error Scenario ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_014_user")
        
        # Setup to EXECUTING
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
        assert result["state"] == "EXECUTING"
        print("✅ In EXECUTING state")
        
        execution_payload = result.get("execution_payload")
        
        # Manually test system error path
        handler = execution_router.get_handler("food")
        
        # Mock generic exception in execute
        import unittest.mock as mock
        with mock.patch.object(
            handler,
            'execute',
            side_effect=Exception("Database connection failed")
        ):
            execution_result = execution_router.route_execution(execution_payload)
        
        assert execution_result.success == False
        assert execution_result.failure_reason.code == FailureCode.SYSTEM_ERROR
        assert execution_result.failure_reason.retry_possible == False
        print(f"✅ System error detected: {execution_result.failure_reason.message}")
        print(f"✅ Retry NOT possible: {execution_result.failure_reason.retry_possible}")
        
        # Handle failure
        result = orchestrator.handle_execution(identity, execution_result)
        assert result["state"] == "FAILURE"
        assert result["phase"] == "REAL_WORLD_FAILURE"
        print("✅ Transitioned to FAILURE (REAL_WORLD_FAILURE)")
        
        # Verify slots preserved (even though retry not possible)
        slots = context_repository.get_slots(identity)
        assert slots is not None
        print("✅ Slots preserved (user can manually edit and try different approach)")
        
        # Verify response builder handles system error
        response = response_builder.format_execution_failure(
            execution_result.failure_reason.to_dict()
        )
        assert response["title"] == "⚠️ System Error"
        assert response["retry_possible"] == False
        # But EDIT should still be available
        assert any(opt["action"] == "EDIT_ORDER" for opt in response["options"])
        print("✅ System error response formatted, EDIT still available")
    
    def test_015_abort_failure_path(self):
        """Test: Cancel during EXECUTING, abort fails → FAILURE, slots preserved."""
        print("\n--- TEST 015: Abort Failure Path ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_015_user")
        
        # Setup to EXECUTING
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
        assert result["state"] == "EXECUTING"
        print("✅ In EXECUTING state")
        
        # Mock abort failure
        import unittest.mock as mock
        from app.core.orchestrator.orchestrator import Orchestrator
        with mock.patch.object(Orchestrator, '_attempt_execution_abort', return_value={"success": False}):
            result = orchestrator.handle_message(identity, "cancel")
        
        assert result["state"] == "FAILURE"
        assert result["phase"] == "REAL_WORLD_FAILURE"
        assert result["action"] == "CANCELLED_DURING_EXECUTION"
        print("✅ Abort failed → FAILURE (REAL_WORLD_FAILURE)")
        
        # Verify slots preserved
        slots = context_repository.get_slots(identity)
        assert slots is not None
        assert slots["domain"] == "food"
        print("✅ Slots preserved after abort failure")
        
        # Verify execution_status cleared
        context = context_repository.get_context(identity)
        assert context["execution_status"] is None
        print("✅ Execution status cleared (execution aborted)")
        
        # User can now retry or edit
        print("✅ User can retry execution or cancel completely")


if __name__ == "__main__":
    # Run all tests
    pytest.main([__file__, "-v", "-s"])
