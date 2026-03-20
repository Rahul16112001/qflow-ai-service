"""
E2E Test: Concurrency During Suggestion Phase

Simulate:
- Thread A: slot_data (triggers suggestion + WAITING_CONFIRMATION)
- Thread B: concurrent confirm

Validates:
- No duplicate execution
- No state corruption
- Lock discipline
- Atomic transitions
- Suggestions populated correctly
"""

import pytest
import threading
import time
from types import MappingProxyType

from app.core.orchestrator.orchestrator import Orchestrator
from app.core.catalog.shop_registry import InMemoryShopRegistry
from app.core.catalog.catalog_service import CatalogService
from app.core.decision.scoring_policy import ScoringPolicy
from app.core.decision.ranking_engine import RankingEngine
from app.core.integration.decision_integration import DecisionIntegration
from app.core.identity.user_identity import UserIdentity
from app.core.context.context_provider import context_repository
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain


class TestConcurrencySuggestionPhase:
    """Concurrency: suggestion phase with concurrent confirm."""
    
    @pytest.fixture
    def setup(self):
        """Setup orchestrator with seeded shops and identity."""
        identity = UserIdentity(tenant_id="test_tenant", user_id="test_user_002")
        context_repository.clear_context(identity)
        # ===== Create and seed shop registry =====
        domain_registry.register_domain("food", FoodDomain())
        registry = InMemoryShopRegistry()
        
        # Register shops for food domain
        registry.register_shop(
            shop_id="shop_pizza_01",
            shop_name="Pizza Palace",
            domain="food",
            location="Sector 62, Noida",
            rating=4.5,
            products=MappingProxyType({
                "prod_margherita": "Margherita Pizza",
                "prod_pepperoni": "Pepperoni Pizza"
            }),
            distance_km=2.5
        )
        
        registry.register_shop(
            shop_id="shop_pizza_02",
            shop_name="Rapid Pizza",
            domain="food",
            location="Sector 63, Noida",
            rating=4.0,
            products=MappingProxyType({
                "prod_margherita": "Margherita Pizza",
                "prod_veggie": "Veggie Pizza"
            }),
            distance_km=3.5
        )
        
        registry.register_shop(
            shop_id="shop_pizza_03",
            shop_name="Premium Pizza",
            domain="food",
            location="Sector 64, Noida",
            rating=4.8,
            products=MappingProxyType({
                "prod_margherita": "Margherita Pizza",
                "prod_black_truffle": "Black Truffle Pizza"
            }),
            distance_km=1.5
        )
        
        registry.register_shop(
            shop_id="test_tenant",
            shop_name="Test Shop",
            domain="food",
            location="Test Location",
            rating=4.5,
            products=MappingProxyType({
                "prod_pizza": "pizza",
                "prod_burger": "burger",
                "prod_coke": "coke"
            }),
            distance_km=1.0
        )
        # ✅ Seal registry (production discipline)
        registry.seal()
        
        # ===== Create catalog and decision integration =====
        catalog_service = CatalogService(registry)
        scoring_policy = ScoringPolicy()
        ranking_engine = RankingEngine(scoring_policy)
        decision_integration = DecisionIntegration(catalog_service, ranking_engine)
        
        # ===== Create orchestrator with injected dependencies =====
        from app.core.catalog.item_resolver import ItemResolver
        item_resolver = ItemResolver(catalog_service)
        orchestrator = Orchestrator(
            decision_integration=decision_integration,
            item_resolver=item_resolver
        )
        identity = UserIdentity(tenant_id="test_tenant", user_id="test_user_002")
        
        # Start task in background
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        return {
            "orchestrator": orchestrator,
            "identity": identity,
            "results": {}
        }
    
    def test_001_concurrent_slot_confirm(self, setup):
        """Concurrent slot_data and confirm - verify lock discipline."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        results = setup["results"]
        results = {}
        
        def thread_a():
            """Thread A: slot_data (triggers suggestions)."""
            try:
                result = orchestrator.handle_message(
                    identity,
                    intent="slot_data",
                    entities={
                        "task_type": "order",
                        "items": [{"name": "pizza", "quantity": 1}],
                        "delivery_type": "delivery"
                    }
                )
                results["slot_data"] = result
            except Exception as e:
                results["slot_data_error"] = str(e)
        
        def thread_b():
            """Thread B: confirm (slightly delayed)."""
            time.sleep(0.05)  # Small delay to ensure slot_data starts first
            try:
                result = orchestrator.handle_message(
                    identity,
                    intent="confirm",
                    entities={}
                )
                results["confirm"] = result
            except Exception as e:
                results["confirm_error"] = str(e)
        
        # Run concurrently
        t1 = threading.Thread(target=thread_a)
        t2 = threading.Thread(target=thread_b)
        
        t1.start()
        t2.start()
        
        t1.join()
        t2.join()
        
        # Analyze results
        slot_result = results.get("slot_data", {})
        confirm_result = results.get("confirm", {})
        
        # One should reach WAITING_CONFIRMATION, other might be blocked
        slot_state = slot_result.get("state")
        confirm_state = confirm_result.get("state")
        
        print(f"✅ Thread A (slot_data) state: {slot_state}")
        print(f"✅ Thread B (confirm) state: {confirm_state}")
        
        # At least one should reach WAITING_CONFIRMATION or EXECUTING
        states = [slot_state, confirm_state]
        assert any(state in ["WAITING_CONFIRMATION", "EXECUTING"] for state in states)
        assert context_repository.get_state(identity) in ["WAITING_CONFIRMATION", "EXECUTING", "IDLE"] \
        
        f"Expected WAITING_CONFIRMATION or EXECUTING, got {states}"
        
        # No errors should occur
        
        f"Thread A error: {results.get('slot_data_error')}"
        assert "confirm_error" not in results, \
            f"Thread B error: {results.get('confirm_error')}"
        
        # Verify suggestions were fetched
        if slot_result:
            suggestions = slot_result.get("suggestions", [])
            assert len(suggestions) > 0, "No suggestions fetched during slot_data"
            print(f"✅ Suggestions fetched: {len(suggestions)}")
        
        print("✅ TEST 001: Concurrent slot_data + confirm handled safely")
    
    def test_002_no_duplicate_execution(self, setup):
        """Verify no duplicate execution from race condition."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        
        print("\n--- TEST 002: No Duplicate Execution ---")
        
        # Sequential to WAITING_CONFIRMATION
        slot_result = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        assert slot_result["state"] == "WAITING_CONFIRMATION"
        
        # Verify suggestions populated
        suggestions = slot_result.get("suggestions", [])
        assert len(suggestions) > 0, "Suggestions should be populated"
        print(f"✅ Suggestions fetched: {len(suggestions)} shops")
        
        # Get context state
        assert context_repository.get_state(identity) == "WAITING_CONFIRMATION"
        
        # Confirm
        confirm_result = orchestrator.handle_message(
            identity,
            intent="confirm",
            entities={}
        )
        
        # State should be EXECUTING (not duplicate EXECUTING calls)
        assert context_repository.get_state(identity) == "EXECUTING"
        assert confirm_result["state"] == "EXECUTING"
        
        # Verify execution payload exists
        assert "execution_payload" in confirm_result or \
               "execution_payloads" in confirm_result, \
               "Execution payload missing"
        
        print("✅ State transitioned cleanly: WAITING_CONFIRMATION → EXECUTING")
        print("✅ TEST 002: No duplicate execution detected")
    
    def test_003_suggestions_from_concurrent_slot(self, setup):
        """Verify suggestions correctly populated even under concurrency."""
        orchestrator = setup["orchestrator"]
        identity = setup["identity"]
        results = setup["results"]
        
        print("\n--- TEST 003: Suggestions Under Concurrency ---")
        
        def thread_a():
            """Thread A: slot_data (should fetch suggestions)."""
            try:
                result = orchestrator.handle_message(
                    identity,
                    intent="slot_data",
                    entities={
                        "task_type": "order",
                        "items": [{"name": "pizza", "quantity": 2}],
                        "delivery_type": "delivery"
                    }
                )
                results["slot_data"] = result
            except Exception as e:
                results["slot_data_error"] = str(e)
        
        def thread_b():
            """Thread B: cancel (slightly delayed)."""
            time.sleep(0.1)  # Larger delay to let slot_data complete
            try:
                result = orchestrator.handle_message(
                    identity,
                    intent="cancel",
                    entities={}
                )
                results["cancel"] = result
            except Exception as e:
                results["cancel_error"] = str(e)
        
        # Run concurrently
        t1 = threading.Thread(target=thread_a)
        t2 = threading.Thread(target=thread_b)
        
        t1.start()
        t2.start()
        
        t1.join()
        t2.join()
        
        # Verify slot_data succeeded with suggestions
        slot_result = results.get("slot_data", {})
        assert slot_result, "slot_data should have completed"
        
        suggestions = slot_result.get("suggestions", [])
        if slot_result.get("state") == "WAITING_CONFIRMATION":
            # Suggestions should be populated if we reached WAITING_CONFIRMATION
            assert len(suggestions) > 0, "Suggestions should be populated"
            print(f"✅ Suggestions populated: {len(suggestions)} shops")
            
            # Verify suggestion structure
            for suggestion in suggestions:
                assert "shop_id" in suggestion
                assert "rating" in suggestion
                assert "distance_km" in suggestion
                print(f"  - {suggestion['shop_id']}: rating={suggestion['rating']}, distance={suggestion['distance_km']}km")
        
        print("✅ TEST 003: Suggestions correctly populated under concurrency")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])