"""
PHASE 2 — Context Purity Invariants

Guard against non-primitive data in context.
Enforce serialization guarantees.

Tests ensure:
- Context stores only primitives
- ProductCandidate objects never in context
- Suggestions never persisted
"""

import pytest
import json

from app.bootstrap import create_orchestrator
from app.core.identity.user_identity import UserIdentity
from app.core.context.context_provider import context_repository
from app.core.catalog.models import ProductCandidate


class TestContextPrimitives:
    """Context must store only primitives."""
    
    @pytest.fixture
    def setup(self):
        """Setup orchestrator and identity with clean context."""
        orchestrator = create_orchestrator()
        identity = UserIdentity(tenant_id="arch_test", user_id="test_001")
        
        # ✅ Clear context once at fixture setup (no leakage between tests)
        context_repository.clear_context(identity)
        
        return {
            "orchestrator": orchestrator,
            "identity": identity
        }
    
    def test_001_context_after_slot_data_primitives_only(self, setup):
        """After slot_data, context contains only primitives."""
        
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
        
        # Get context
        context = context_repository.get_context(identity)
        
        # Recursively check for ProductCandidate objects
        self._assert_no_product_candidates(context)
        self._assert_serializable(context)
        
        print("✅ TEST 001: Context after slot_data contains only primitives")
    
    def test_002_context_after_confirm_primitives_only(self, setup):
        """After confirm, context contains only primitives."""
        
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
        
        # Get context
        context = context_repository.get_context(identity)
        
        # Check for ProductCandidate objects
        self._assert_no_product_candidates(context)
        self._assert_serializable(context)
        
        print("✅ TEST 002: Context after confirm contains only primitives")
    
    def test_003_suggestions_never_in_context(self, setup):
        """Suggestions must never be persisted in context."""
        
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        # Flow to WAITING_CONFIRMATION (where suggestions are generated)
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
                "items": [{"name": "pizza", "quantity": 2}],
                "delivery_type": "delivery"
            }
        )
        
        # Suggestions in response are OK (ephemeral)
        assert "suggestions" in result, \
            f"Expected suggestions in result, got: {result}"
        
        # But NOT in context
        context = context_repository.get_context(identity)
        assert "suggestions" not in context, \
            "❌ Suggestions must NOT be persisted in context"
        
        print("✅ TEST 003: Suggestions ephemeral (not in context)")
    
    def _assert_no_product_candidates(self, obj, path=""):
        """Recursively assert no ProductCandidate objects in structure."""
        
        if isinstance(obj, ProductCandidate):
            raise AssertionError(
                f"❌ ProductCandidate found at {path}: {obj}"
            )
        
        if isinstance(obj, dict):
            for key, value in obj.items():
                self._assert_no_product_candidates(value, f"{path}.{key}")
        
        elif isinstance(obj, (list, tuple)):
            for idx, item in enumerate(obj):
                self._assert_no_product_candidates(item, f"{path}[{idx}]")
    
    def _assert_serializable(self, obj):
        """Assert object is JSON serializable (only primitives)."""
        
        try:
            json.dumps(obj)
        except (TypeError, ValueError) as e:
            raise AssertionError(
                f"❌ Context not JSON serializable: {e}\n"
                f"Object: {obj}"
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])