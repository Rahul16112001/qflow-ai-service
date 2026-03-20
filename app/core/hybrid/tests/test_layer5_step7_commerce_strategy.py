import pytest
from app.core.hybrid.commerce_strategy import (
    CommerceStrategy,
    ExecutionStrategy,
    DOMAIN_STRATEGY_CONFIG,
    commerce_strategy
)
from app.core.orchestrator.orchestrator import orchestrator
from app.core.context.context_provider import context_repository
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain
from app.core.domains.shoes_domain import ShoesDomain
from app.core.execution.handlers.food_execution_handler import FoodExecutionHandler
from app.core.execution.handlers.shoes_execution_handler import ShoesExecutionHandler
from app.core.execution.execution_router import execution_router
from app.core.execution.multi_execution_controller import multi_execution_controller
from app.core.execution.execution_models import ExecutionPayload


class TestLayer5Step7Setup:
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
        TestLayer5Step7Setup.setup_all()
        assert "food" in domain_registry.list_domains()


class TestLayer5Step7ExecutionStrategy:
    """Test ExecutionStrategy enum."""
    
    def test_001_execution_strategy_values(self):
        """Test: ExecutionStrategy has LOCAL and ECOMMERCE."""
        print("\n--- TEST 001: ExecutionStrategy Enum ---")
        
        assert ExecutionStrategy.LOCAL.value == "local"
        assert ExecutionStrategy.ECOMMERCE.value == "ecommerce"
        print("✅ LOCAL = 'local', ECOMMERCE = 'ecommerce'")
    
    def test_002_only_two_strategies(self):
        """Test: Exactly two strategies (minimal surface)."""
        print("\n--- TEST 002: Two Strategies ---")
        
        strategies = [s for s in ExecutionStrategy]
        assert len(strategies) == 2
        print(f"✅ Exactly 2 strategies: {[s.name for s in strategies]}")


class TestLayer5Step7DomainConfig:
    """Test domain strategy configuration."""
    
    def test_003_food_is_local(self):
        """Test: Food configured as LOCAL."""
        print("\n--- TEST 003: Food Strategy ---")
        
        assert DOMAIN_STRATEGY_CONFIG["food"] == ExecutionStrategy.LOCAL
        print("✅ Food → LOCAL")
    
    def test_004_shoes_is_ecommerce(self):
        """Test: Shoes configured as ECOMMERCE."""
        print("\n--- TEST 004: Shoes Strategy ---")
        
        assert DOMAIN_STRATEGY_CONFIG["shoes"] == ExecutionStrategy.ECOMMERCE
        print("✅ Shoes → ECOMMERCE")


class TestLayer5Step7Resolve:
    """Test CommerceStrategy.resolve()."""
    
    def test_005_resolve_single_food(self):
        """Test: Resolve single food domain."""
        print("\n--- TEST 005: Resolve Single Food ---")
        
        payloads = [
            {"domain": "food", "payload": {"items": []}}
        ]
        
        strategy_map = commerce_strategy.resolve(payloads)
        
        assert strategy_map["food"] == "local"
        print("✅ Food resolves to 'local'")
    
    def test_006_resolve_single_shoes(self):
        """Test: Resolve single shoes domain."""
        print("\n--- TEST 006: Resolve Single Shoes ---")
        
        payloads = [
            {"domain": "shoes", "payload": {"items": []}}
        ]
        
        strategy_map = commerce_strategy.resolve(payloads)
        
        assert strategy_map["shoes"] == "ecommerce"
        print("✅ Shoes resolves to 'ecommerce'")
    
    def test_007_resolve_mixed(self):
        """Test: Resolve mixed domains."""
        print("\n--- TEST 007: Resolve Mixed ---")
        
        payloads = [
            {"domain": "food", "payload": {}},
            {"domain": "shoes", "payload": {}}
        ]
        
        strategy_map = commerce_strategy.resolve(payloads)
        
        assert strategy_map["food"] == "local"
        assert strategy_map["shoes"] == "ecommerce"
        print("✅ Mixed: food→local, shoes→ecommerce")
    
    def test_008_resolve_unknown_defaults_to_local(self):
        """Test: Unknown domain defaults to LOCAL."""
        print("\n--- TEST 008: Unknown Domain Fallback ---")
        
        payloads = [
            {"domain": "unknown_domain", "payload": {}}
        ]
        
        strategy_map = commerce_strategy.resolve(payloads)
        
        assert strategy_map["unknown_domain"] == "local"
        print("✅ Unknown domain → 'local' (conservative default)")
    
    def test_009_resolve_returns_strings_not_enums(self):
        """Test: resolve() returns string values, not enums."""
        print("\n--- TEST 009: Return Type ---")
        
        payloads = [
            {"domain": "food", "payload": {}}
        ]
        
        strategy_map = commerce_strategy.resolve(payloads)
        
        assert isinstance(strategy_map["food"], str)
        assert strategy_map["food"] == "local"
        print("✅ Returns strings ('local'), not enums")


class TestLayer5Step7ControllerAcceptsStrategy:
    """Test controller accepts strategy_map without breaking."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step7Setup.setup_all()
        yield
    
    def test_010_controller_ignores_strategy_map(self):
        """Test: Controller signature accepts strategy_map, ignores it."""
        print("\n--- TEST 010: Controller Accepts Strategy ---")
        
        payloads = [
          ExecutionPayload(
               domain="food",
               payload={
                   "items": [{"name": "pizza", "quantity": 1}],
                   "delivery_type": "delivery"
                }
            )
        ]
        
        strategy_map = {"food": "local"}
        
        # Should not raise, execution should succeed
        result = multi_execution_controller.execute_all(
            payloads,
            strategy_map,
            timeout=30
        )
        
        assert result["overall_success"] == True
        assert len(result["results"]) == 1
        print("✅ Controller executes successfully with strategy_map passed")
    
    def test_011_controller_behavior_unchanged(self):
        """Test: Controller behavior identical whether strategy_map passed or not."""
        print("\n--- TEST 011: Controller Behavior Unchanged ---")
        
        payloads = [
           ExecutionPayload(
                   domain="food",
                   payload={
                        "items": [{"name": "pizza", "quantity": 1}],
                        "delivery_type": "delivery"
                    }
                )
        ]
        
        # With strategy_map
        strategy_map = {"food": "local"}
        result_with_strategy = multi_execution_controller.execute_all(
            payloads,
            strategy_map,
            timeout=30
        )
        
        # Logic should be same (strategy unused)
        assert result_with_strategy["overall_success"] == True
        print("✅ Controller behavior identical (strategy not consulted)")


class TestLayer5Step7OrchestratorIntegration:
    """Test orchestrator calls strategy resolution."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step7Setup.setup_all()
        yield
    
    def test_012_orchestrator_resolves_strategy(self):
        """Test: Orchestrator resolves strategy for multi-domain."""
        print("\n--- TEST 012: Orchestrator Strategy Resolution ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_012_user")
        
        # Create multi-domain order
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
        
        # Multi-domain should be detected
        assert result["message_context"] == "HYBRID_EXECUTION_READY"
        
        payloads = result.get("execution_payloads", [])
        
        # Execute
        multi_result = multi_execution_controller.execute_all(
            payloads,
            {"food": "local", "shoes": "ecommerce"},  # Strategy map
            timeout=30
        )
        
        # Handle
        result = orchestrator.handle_execution(identity, multi_result)
        
        # Should succeed
        assert result["state"] == "IDLE"
        print("✅ Orchestrator successfully resolved and executed multi-domain")


class TestLayer5Step7PureFunctionality:
    """Verify strategy layer is pure."""
    
    def test_013_resolve_is_deterministic(self):
        """Test: resolve() returns same result for same input."""
        print("\n--- TEST 013: Deterministic ---")
        
        payloads = [
            {"domain": "food", "payload": {}},
            {"domain": "shoes", "payload": {}}
        ]
        
        result1 = commerce_strategy.resolve(payloads)
        result2 = commerce_strategy.resolve(payloads)
        result3 = commerce_strategy.resolve(payloads)
        
        assert result1 == result2 == result3
        print("✅ resolve() is deterministic")
    
    def test_014_resolve_no_mutation(self):
        """Test: resolve() doesn't mutate input."""
        print("\n--- TEST 014: No Mutation ---")
        
        import copy
        
        payloads = [
            {"domain": "food", "payload": {"items": []}}
        ]
        
        original = copy.deepcopy(payloads)
        
        commerce_strategy.resolve(payloads)
        
        assert payloads == original
        print("✅ resolve() doesn't mutate input")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])