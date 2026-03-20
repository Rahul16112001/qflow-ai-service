import pytest
from app.core.execution.multi_execution_controller import multi_execution_controller
from app.core.execution.execution_router import execution_router
from app.core.execution.execution_models import ExecutionStatus, FailureCode, ExecutionPayload
from app.core.execution.handlers.food_execution_handler import FoodExecutionHandler
from app.core.execution.handlers.shoes_execution_handler import ShoesExecutionHandler
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain
from app.core.domains.shoes_domain import ShoesDomain


class TestLayer5Step4Setup:
    """Setup: Register domains and handlers."""
    
    @staticmethod
    def setup_all():
        """Initialize all domains and handlers."""
        domain_registry.register_domain("food", FoodDomain())
        domain_registry.register_domain("shoes", ShoesDomain())
        
        execution_router.register_handler("food", FoodExecutionHandler())
        execution_router.register_handler("shoes", ShoesExecutionHandler())
    
    def test_domains_ready(self):
        """Verify setup."""
        TestLayer5Step4Setup.setup_all()
        assert "food" in domain_registry.list_domains()
        assert "shoes" in domain_registry.list_domains()


class TestLayer5Step4AllSuccess:
    """Test case 1: All domains succeed."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step4Setup.setup_all()
        yield
    
    def test_001_two_domains_both_success(self):
        """Test: Both food and shoes execute successfully."""
        print("\n--- TEST 001: Two Domains Both Success ---")
        
        payloads = [
            ExecutionPayload(
                domain="food",
                payload={
                    "items": [{"name": "pizza", "quantity": 1}],
                    "delivery_type": "delivery"
                }
            ),
            ExecutionPayload(
                domain="shoes",
                payload={
                    "items": [{"name": "running shoes", "quantity": 1}],
                    "delivery_type": "delivery",
                    "size": "M"
                }
            )
        ]
        
        strategy_map = {"food": None, "shoes": None}
        result = multi_execution_controller.execute_all(payloads, strategy_map)
        
        # Case 1: All success
        assert result["overall_success"] == True
        assert result["partial_success"] == False
        assert len(result["results"]) == 2
        print("✅ overall_success = True, partial_success = False")
        
        # Verify both results
        food_result = result["results"][0]
        shoes_result = result["results"][1]
        
        assert food_result["domain"] == "food"
        assert food_result["success"] == True
        assert food_result["order_id"] is not None
        print(f"✅ Food order: {food_result['order_id']}")
        
        assert shoes_result["domain"] == "shoes"
        assert shoes_result["success"] == True
        assert shoes_result["order_id"] is not None
        print(f"✅ Shoes order: {shoes_result['order_id']}")
    
    def test_002_order_preserved(self):
        """Test: Results in same order as payloads."""
        print("\n--- TEST 002: Order Preserved ---")
        
        payloads = [
            ExecutionPayload(
                domain="shoes",
                payload={
                    "items": [{"name": "shoes", "quantity": 1}],
                    "delivery_type": "delivery",
                    "size": "L"
                }
            ),
            ExecutionPayload(
                domain="food",
                payload={
                    "items": [{"name": "pizza", "quantity": 1}],
                    "delivery_type": "delivery"
                }
            )
        ]
        
        strategy_map = {"food": None, "shoes": None}
        result = multi_execution_controller.execute_all(payloads, strategy_map)
        
        # Shoes first, then food
        assert result["results"][0]["domain"] == "shoes"
        assert result["results"][1]["domain"] == "food"
        print("✅ Results preserve payload order")


class TestLayer5Step4MixedSuccess:
    """Test case 2: Some succeed, some fail."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step4Setup.setup_all()
        yield
    
    def test_003_one_success_one_fail(self):
        """Test: One domain succeeds, one fails."""
        print("\n--- TEST 003: One Success, One Fail ---")
        
        payloads = [
            ExecutionPayload(
                domain="food",
                payload={
                    "items": [{"name": "pizza", "quantity": 1}],
                    "delivery_type": "delivery"
                }
            ),
            ExecutionPayload(
                domain="shoes",
                payload={
                    "items": [{"name": "unavailable_item", "quantity": 1}],
                    "delivery_type": "delivery",
                    "size": "M"
                }
            )
        ]
        
        strategy_map = {"food": None, "shoes": None}
        result = multi_execution_controller.execute_all(payloads, strategy_map)
        
        # Case 2: Mixed (partial success)
        assert result["overall_success"] == False
        assert result["partial_success"] == True
        assert len(result["results"]) == 2
        print("✅ overall_success = False, partial_success = True")
        
        # Verify results
        food_result = result["results"][0]
        shoes_result = result["results"][1]
        
        assert food_result["success"] == True
        assert food_result["order_id"] is not None
        print(f"✅ Food succeeded: {food_result['order_id']}")
        
        assert shoes_result["success"] == False
        assert shoes_result["order_id"] is None
        assert shoes_result["failure_reason"] is not None
        print(f"✅ Shoes failed: {shoes_result['failure_reason']['message']}")
    
    def test_004_failure_reason_structure(self):
        """Test: Failure reason properly structured."""
        print("\n--- TEST 004: Failure Reason Structure ---")
        
        payloads = [
            ExecutionPayload(
                domain="shoes",
                payload={
                    "items": [{"name": "unavailable_item", "quantity": 1}],
                    "delivery_type": "delivery",
                    "size": "M"
                }
            )
        ]
        
        strategy_map = {"shoes": None}
        result = multi_execution_controller.execute_all(payloads, strategy_map)
        
        shoes_result = result["results"][0]
        assert shoes_result["success"] == False
        
        failure = shoes_result["failure_reason"]
        assert "code" in failure
        assert "message" in failure
        assert "retry_possible" in failure
        print(f"✅ Failure structure: code={failure['code']}, retry={failure['retry_possible']}")


class TestLayer5Step4AllFail:
    """Test case 3: All domains fail."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step4Setup.setup_all()
        yield
    
    def test_005_both_domains_fail(self):
        """Test: Both domains fail."""
        print("\n--- TEST 005: Both Domains Fail ---")
        
        payloads = [
            ExecutionPayload(
                domain="food",
                payload={
                    "items": [{"name": "fail_order", "quantity": 1}],
                    "delivery_type": "delivery"
                }
            ),
            ExecutionPayload(
                domain="shoes",
                payload={
                    "items": [{"name": "fail_order", "quantity": 1}],
                    "delivery_type": "delivery",
                    "size": "M"
                }
            )
        ]
        
        strategy_map = {"food": None, "shoes": None}
        result = multi_execution_controller.execute_all(payloads, strategy_map)
        
        # Case 3: All fail
        assert result["overall_success"] == False
        assert result["partial_success"] == False
        assert len(result["results"]) == 2
        print("✅ overall_success = False, partial_success = False")
        
        # Both have failures
        assert all(r["success"] == False for r in result["results"])
        assert all(r["failure_reason"] is not None for r in result["results"])
        print("✅ All results marked as failures")


class TestLayer5Step4EdgeCases:
    """Test edge cases."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step4Setup.setup_all()
        yield
    
    def test_006_empty_payloads(self):
        """Test: Empty payload list."""
        print("\n--- TEST 006: Empty Payloads ---")
        
        result = multi_execution_controller.execute_all([], {})
        
        assert result["overall_success"] == False
        assert result["partial_success"] == False
        assert len(result["results"]) == 0
        print("✅ Empty payloads handled correctly")
    
    def test_007_single_payload(self):
        """Test: Single payload (degenerate case)."""
        print("\n--- TEST 007: Single Payload ---")
        
        payloads = [
            ExecutionPayload(
                domain="food",
                payload={
                    "items": [{"name": "pizza", "quantity": 1}],
                    "delivery_type": "delivery"
                }
            )
        ]
        
        strategy_map = {"food": None}
        result = multi_execution_controller.execute_all(payloads, strategy_map)
        
        # Single success = overall success
        assert result["overall_success"] == True
        assert result["partial_success"] == False
        assert len(result["results"]) == 1
        print("✅ Single payload treated as overall success")
    
    def test_008_timeout_handling(self):
        """Test: Timeout parameter passed correctly."""
        print("\n--- TEST 008: Timeout Handling ---")
        
        payloads = [
            ExecutionPayload(
                domain="food",
                payload={
                    "items": [{"name": "pizza", "quantity": 1}],
                    "delivery_type": "delivery"
                }
            )
        ]
        
        # Should complete without error
        result = multi_execution_controller.execute_all(payloads, {"food": None}, timeout=5)
        
        # Execution should succeed (timeout didn't trigger)
        assert result["overall_success"] == True
        print("✅ Timeout parameter handled")


class TestLayer5Step4NoMutation:
    """Verify no side effects."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step4Setup.setup_all()
        yield
    
    def test_009_payloads_not_mutated(self):
        """Test: Payloads not modified."""
        print("\n--- TEST 009: No Payload Mutation ---")
        
        payloads = [
            ExecutionPayload(
                domain="food",
                payload={
                    "items": [{"name": "pizza", "quantity": 1}],
                    "delivery_type": "delivery"
                }
            )
        ]
        
        import copy
        original = copy.deepcopy(payloads)
        
        multi_execution_controller.execute_all(payloads, {"food": None})
        
        # Verify payloads unchanged
        assert payloads == original
        print("✅ Payloads not mutated")
    
    def test_010_stateless_coordinator(self):
        """Test: Multiple calls = same result."""
        print("\n--- TEST 010: Stateless ---")
        
        payloads = [
            ExecutionPayload(
                domain="food",
                payload={
                    "items": [{"name": "pizza", "quantity": 1}],
                    "delivery_type": "delivery"
                }
            )
        ]
        
        strategy_map = {"food": None}
        result1 = multi_execution_controller.execute_all(payloads, strategy_map)
        result2 = multi_execution_controller.execute_all(payloads, strategy_map)
        
        # Same structure (may have different order_ids due to execution time)
        assert result1["overall_success"] == result2["overall_success"]
        assert result1["partial_success"] == result2["partial_success"]
        print("✅ Coordinator is stateless")


class TestLayer5Step4ResultStructure:
    """Verify result contract."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step4Setup.setup_all()
        yield
    
    def test_011_result_contract_success(self):
        """Test: Success result structure."""
        print("\n--- TEST 011: Success Result Contract ---")
        
        payloads = [
            ExecutionPayload(
                domain="food",
                payload={
                    "items": [{"name": "pizza", "quantity": 1}],
                    "delivery_type": "delivery"
                }
            )
        ]
        
        strategy_map = {"food": None}
        result = multi_execution_controller.execute_all(payloads, strategy_map)
        
        # Top-level contract
        assert "overall_success" in result
        assert "partial_success" in result
        assert "results" in result
        
        # Per-domain result contract
        domain_result = result["results"][0]
        assert "domain" in domain_result
        assert "success" in domain_result
        assert "order_id" in domain_result
        assert "eta" in domain_result
        assert "delivery_mode" in domain_result
        assert "failure_reason" in domain_result
        
        # Success state
        assert domain_result["success"] == True
        assert domain_result["failure_reason"] is None
        print("✅ Success result contract satisfied")
    
    def test_012_result_contract_failure(self):
        """Test: Failure result structure."""
        print("\n--- TEST 012: Failure Result Contract ---")
        
        payloads = [
            ExecutionPayload(
                domain="food",
                payload={
                    "items": [{"name": "fail_order", "quantity": 1}],
                    "delivery_type": "delivery"
                }
            )
        ]
        
        strategy_map = {"food": None}
        result = multi_execution_controller.execute_all(payloads, strategy_map)
        
        domain_result = result["results"][0]
        
        # Failure state
        assert domain_result["success"] == False
        assert domain_result["order_id"] is None
        assert domain_result["failure_reason"] is not None
        
        # Failure structure
        failure = domain_result["failure_reason"]
        assert isinstance(failure, dict)
        assert "code" in failure
        assert "message" in failure
        print("✅ Failure result contract satisfied")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])