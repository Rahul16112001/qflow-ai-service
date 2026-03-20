"""
app/e2e/tests/test_happy_path_food.py
E2E Test: Happy Path (Food Single Domain)

Flow:
1. start_task (food)
2. slot_data (pizza + quantity)
3. confirm
4. execute
5. execution result
6. back to IDLE

Validates:
- State transitions
- Suggestion generation
- No context pollution
- Execution flow
- Final cleanup
"""

import pytest

from unittest.mock import MagicMock
from app.bootstrap import create_orchestrator
from app.core.identity.user_identity import UserIdentity
from app.core.context.context_provider import context_repository
from app.core.integration.response_formatter import format_suggestions
from app.bootstrap import create_orchestrator
from app.core.identity.user_identity import UserIdentity
from app.core.context.context_provider import context_repository


class TestHappyPathFood:
    """Happy path: single domain food order."""

    @pytest.fixture
    def setup(self, orchestrator):
        """Setup orchestrator and identity."""

        orchestrator = create_orchestrator()

        # Mock DecisionIntegration.suggest + item_resolver — Node not available in test env
        # Real orchestration and slot logic — only external dependencies mocked
        if orchestrator.decision_integration is not None:
            mock_candidate = MagicMock()
            mock_candidate.shop_id = "test_shop_001"
            mock_candidate.price = 250.0
            mock_candidate.availability = True
            mock_candidate.rating = 4.5
            mock_candidate.estimated_delivery_time = 30
            orchestrator.decision_integration.suggest = MagicMock(
                return_value=[mock_candidate]
            )

        # Mock item resolver — happy path tests validate order flow, not resolution
        mock_resolver = MagicMock()
        mock_resolver.resolve.side_effect = lambda shop_id, raw_items: (
            raw_items,
            [],
            True,
        )
        orchestrator.item_resolver = mock_resolver    

        identity = UserIdentity(tenant_id="test_tenant", user_id="test_user_001")

        # Clear any leftover context (global singleton safety)
        context_repository.clear_context(identity)

        return {
            "orchestrator": orchestrator,
            "identity": identity
        }

    def test_001_start_task_food(self, setup):
        """STEP 1: Start food task."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]

        result = orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )

        assert result["state"] == "ACTIVE_TASK"
        assert result["phase"] == "COLLECTING_SLOT"
        assert result["action"] == "STATE_CHANGED"

        context = context_repository.get_context(identity)
        assert context["slots"]["domain"] == "food"
        assert context["slots"]["items"] == []

        print("✅ TEST 001: start_task food → COLLECTING_SLOT")

    def test_002_slot_data_pizza(self, setup):
        """STEP 2: Add pizza item."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]

        # Start task first
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )

        # Add slot data
        result = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 2}],
                "delivery_type": "delivery"
            }
        )

        assert result["state"] == "WAITING_CONFIRMATION"
        assert result["action"] == "CONFIRMATION_REQUIRED"

        # Suggestions must exist
        assert "suggestions" in result
        assert isinstance(result["suggestions"], list)
        assert len(result["suggestions"]) > 0
        assert len(result["suggestions"]) <= 3

        # Validate each suggestion structure
        for suggestion in result["suggestions"]:
            assert "shop_id" in suggestion
            assert "price" in suggestion
            assert "availability" in suggestion
            assert "rating" in suggestion
            assert "delivery_time" in suggestion

            assert suggestion["shop_id"]        # Not empty
            assert suggestion["price"] > 0
            assert suggestion["rating"] >= 0
            assert suggestion["delivery_time"] > 0
            assert isinstance(suggestion["availability"], bool)

        print(f"✅ TEST 002: slot_data → WAITING_CONFIRMATION "
              f"with {len(result['suggestions'])} suggestions")

    def test_003_suggestions_not_in_context(self, setup):
        """STEP 2B: Verify suggestions NOT persisted in context."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]

        # Flow to WAITING_CONFIRMATION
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
                "items": [{"name": "pizza", "quantity": 2}],
                "delivery_type": "delivery"
            }
        )

        # Critical assertion
        context = context_repository.get_context(identity)

        # Suggestions must NOT be stored in context
        assert "suggestions" not in context

        # Slots must contain only primitives (no ProductCandidate objects)
        slots = context.get("slots", {})
        for key, value in slots.items():
            assert not hasattr(value, "shop_id"), \
                f"Slot '{key}' contains ProductCandidate object (must be primitive)"

        print("✅ TEST 003: Suggestions ephemeral (not in context)")

    def test_004_confirm_triggers_execution(self, setup):
        """STEP 3: Confirm order transitions to EXECUTING."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]

        # Flow to WAITING_CONFIRMATION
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
                "items": [{"name": "pizza", "quantity": 2}],
                "delivery_type": "delivery"
            }
        )

        # Assert legal state before confirm
        assert context_repository.get_state(identity) == "WAITING_CONFIRMATION", \
            f"Expected WAITING_CONFIRMATION before confirm, got {context_repository.get_state(identity)}"

        # Confirm
        result = orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )

        assert result["state"] == "EXECUTING"
        assert "execution_payload" in result or "execution_payloads" in result

        print("✅ TEST 004: confirm → EXECUTING")

    def test_005_execution_result_success(self, setup):
        """STEP 4: Handle execution success → IDLE."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]

        # Flow to EXECUTING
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
                "items": [{"name": "pizza", "quantity": 2}],
                "delivery_type": "delivery"
            }
        )

        orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )

        # Simulate execution result
        mock_result = {
            "overall_success": True,
            "partial_success": False,
            "results": [
                {
                    "domain": "food",
                    "success": True,
                    "order_id": "ORDER_123",
                    "eta": 30,
                    "delivery_mode": "delivery"
                }
            ]
        }

        # Assert legal state before execution result
        assert context_repository.get_state(identity) == "EXECUTING", \
            f"Expected EXECUTING before execution result, got {context_repository.get_state(identity)}"

        result = orchestrator.handle_execution_result(identity, mock_result)
        assert result["state"] == "IDLE"
        assert result["action"] == "EXECUTION_SUCCESS"

        print("✅ TEST 005: execution_result → IDLE")

    def test_006_final_cleanup(self, setup):
        """STEP 5: Verify full context cleanup after successful execution."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]

        # Full flow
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
                "items": [{"name": "pizza", "quantity": 2}],
                "delivery_type": "delivery"
            }
        )

        orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )

        mock_result = {
            "overall_success": True,
            "partial_success": False,
            "results": [{
                "domain": "food",
                "success": True,
                "order_id": "ORDER_123",
                "eta": 30,
                "delivery_mode": "delivery"
            }]
        }

        # Assert legal state before execution result
        assert context_repository.get_state(identity) == "EXECUTING", \
            f"Expected EXECUTING before execution result, got {context_repository.get_state(identity)}"

        orchestrator.handle_execution_result(identity, mock_result)

        # Verify cleanup
        context = context_repository.get_context(identity)

        assert context_repository.get_state(identity) == "IDLE"
        assert context_repository.get_phase(identity) is None
        assert context["slots"] is None           # clear_slots() sets None
        assert context["execution_status"] is None # cleared after execution
        assert "suggestions" not in context        # never stored

        print("✅ TEST 006: Final state cleanup verified")

    def test_007_no_double_execution(self, setup):
        """STEP 6: Verify second confirm rejected after execution starts."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]

        # Flow to EXECUTING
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
                "items": [{"name": "pizza", "quantity": 2}],
                "delivery_type": "delivery"
            }
        )

        orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )

        # Second confirm while EXECUTING must be rejected
        result = orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )

        assert result["action"] == "EXECUTION_IN_PROGRESS"
        assert result["state"] == "EXECUTING"

        print("✅ TEST 007: Double execution prevented")

    def test_008_slot_data_rejected_during_execution(self, setup):
        """STEP 7: Verify slot_data rejected while EXECUTING."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]

        # Flow to EXECUTING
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
                "items": [{"name": "pizza", "quantity": 2}],
                "delivery_type": "delivery"
            }
        )

        orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )

        # slot_data during EXECUTING must be rejected
        result = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "items": [{"name": "burger", "quantity": 1}]
            }
        )

        assert result["state"] == "EXECUTING"
        assert result["action"] in ["EXECUTION_IN_PROGRESS", "NO_TRANSITION"]

        print("✅ TEST 008: slot_data rejected during EXECUTING")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])