import pytest
from app.core.execution.response_builder import response_builder
from app.core.orchestrator.orchestrator import orchestrator
from app.core.context.context_provider import context_repository
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain
from app.core.domains.shoes_domain import ShoesDomain
from app.core.execution.handlers.food_execution_handler import FoodExecutionHandler
from app.core.execution.handlers.shoes_execution_handler import ShoesExecutionHandler
from app.core.execution.execution_router import execution_router
from app.core.execution.multi_execution_controller import multi_execution_controller


class TestLayer5Step6Setup:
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
        TestLayer5Step6Setup.setup_all()
        assert "food" in domain_registry.list_domains()


class TestLayer5Step6MultiSuccess:
    """Test multi-domain success formatting."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step6Setup.setup_all()
        yield
    
    def test_001_format_multi_success_structure(self):
        """Test: format_multi_execution_success returns correct structure."""
        print("\n--- TEST 001: Multi Success Format Structure ---")
        
        results = [
            {
                "domain": "food",
                "success": True,
                "order_id": "FOOD-001",
                "eta": "30 minutes",
                "delivery_mode": "🚚 Home Delivery",
                "failure_reason": None
            },
            {
                "domain": "shoes",
                "success": True,
                "order_id": "SHOES-002",
                "eta": "2-3 days",
                "delivery_mode": "📦 Standard Shipping",
                "failure_reason": None
            }
        ]
        
        user_response = response_builder.format_multi_execution_success(results)
        
        # Verify structure
        assert "title" in user_response
        assert "message" in user_response
        assert "orders" in user_response
        assert "order_count" in user_response
        print("✅ Structure contains: title, message, orders, order_count")
        
        # Verify title
        assert "2 Orders" in user_response["title"]
        print(f"✅ Title: {user_response['title']}")
        
        # Verify orders list
        assert len(user_response["orders"]) == 2
        assert user_response["orders"][0]["domain"] == "food"
        assert user_response["orders"][1]["domain"] == "shoes"
        print("✅ Orders list has 2 items in correct order")
        
        # Verify order details
        food_order = user_response["orders"][0]
        assert food_order["order_id"] == "FOOD-001"
        assert food_order["eta"] == "30 minutes"
        print(f"✅ Food order: {food_order['order_id']}, ETA: {food_order['eta']}")
    
    def test_002_single_order_title(self):
        """Test: Single order shows singular title."""
        print("\n--- TEST 002: Single Order Title ---")
        
        results = [
            {
                "domain": "food",
                "success": True,
                "order_id": "FOOD-001",
                "eta": "30 minutes",
                "delivery_mode": "delivery",
                "failure_reason": None
            }
        ]
        
        user_response = response_builder.format_multi_execution_success(results)
        
        assert "Order Confirmed" in user_response["title"]
        assert "Orders" not in user_response["title"]
        print(f"✅ Single order title: {user_response['title']}")


class TestLayer5Step6MultiFailure:
    """Test multi-domain failure formatting."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step6Setup.setup_all()
        yield
    
    def test_003_format_partial_failure_structure(self):
        """Test: format_multi_execution_failure for partial success."""
        print("\n--- TEST 003: Partial Failure Format ---")
        
        failure_reason = {
            "code": "system_error",
            "message": "Partial execution: 1 succeeded, 1 failed",
            "retry_possible": True,
            "metadata": {
                "partial_success": True,
                "successful_domains": ["food"],
                "failed_domains": ["shoes"],
                "results": [
                    {
                        "domain": "food",
                        "success": True,
                        "order_id": "FOOD-001",
                        "failure_reason": None
                    },
                    {
                        "domain": "shoes",
                        "success": False,
                        "order_id": None,
                        "failure_reason": {
                            "code": "out_of_stock",
                            "message": "Shoes not in stock"
                        }
                    }
                ]
            }
        }
        
        user_response = response_builder.format_multi_execution_failure(failure_reason)
        
        # Verify structure
        assert "title" in user_response
        assert "message" in user_response
        assert "summary" in user_response
        assert "domains" in user_response
        assert "retry_possible" in user_response
        print("✅ Structure correct: title, message, summary, domains, retry_possible")
        
        # Verify partial success indicator
        assert "Partial Execution" in user_response["title"]
        print(f"✅ Title indicates partial: {user_response['title']}")
        
        # Verify summary
        summary = user_response["summary"]
        assert summary["partial_success"] == True
        assert summary["successful_count"] == 1
        assert summary["failed_count"] == 1
        assert "food" in summary["succeeded"]
        assert "shoes" in summary["failed"]
        print("✅ Summary shows: 1 succeeded (food), 1 failed (shoes)")
        
        # Verify domain details
        assert len(user_response["domains"]) == 2
        food_domain = user_response["domains"][0]
        shoes_domain = user_response["domains"][1]
        
        assert food_domain["success"] == True
        assert food_domain["order_id"] == "FOOD-001"
        print(f"✅ Food domain: success, order_id={food_domain['order_id']}")
        
        assert shoes_domain["success"] == False
        assert "error" in shoes_domain
        print(f"✅ Shoes domain: failure, error={shoes_domain['error']}")
    
    def test_004_format_all_failure_structure(self):
        """Test: format_multi_execution_failure for all failure."""
        print("\n--- TEST 004: All Failure Format ---")
        
        failure_reason = {
            "code": "system_error",
            "message": "All domains failed: food, shoes",
            "retry_possible": True,
            "metadata": {
                "partial_success": False,
                "successful_domains": [],
                "failed_domains": ["food", "shoes"],
                "results": [
                    {
                        "domain": "food",
                        "success": False,
                        "failure_reason": {"message": "Shop closed"}
                    },
                    {
                        "domain": "shoes",
                        "success": False,
                        "failure_reason": {"message": "Delivery unavailable"}
                    }
                ]
            }
        }
        
        user_response = response_builder.format_multi_execution_failure(failure_reason)
        
        # Verify title indicates all failure
        assert "Failed" in user_response["title"] and "Partial" not in user_response["title"]
        print(f"✅ Title indicates all failure: {user_response['title']}")
        
        # Verify summary
        summary = user_response["summary"]
        assert summary["partial_success"] == False
        assert summary["successful_count"] == 0
        assert summary["failed_count"] == 2
        print("✅ Summary shows: 0 succeeded, 2 failed")


class TestLayer5Step6OrchestratorIntegration:
    """Test orchestrator calls formatters correctly."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step6Setup.setup_all()
        yield
    
    def test_005_multi_success_has_user_response(self):
        """Test: Multi success returns user_response field."""
        print("\n--- TEST 005: Multi Success User Response ---")
        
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
                "delivery_type": "delivery",
                "size": "M"
            }
        )
        
        result = orchestrator.handle_message(identity, "confirm")
        payloads = result.get("execution_payloads", [])
        
        multi_result = multi_execution_controller.execute_all(payloads)
        result = orchestrator.handle_execution(identity, multi_result)
        
        # Verify user_response field
        assert "user_response" in result
        user_response = result["user_response"]
        
        assert "title" in user_response
        assert "message" in user_response
        assert "orders" in user_response
        print("✅ Multi success has user_response field with title/message/orders")
        
        # Verify state/action still present
        assert result["state"] == "IDLE"
        assert result["action"] == "EXECUTION_SUCCESS_MULTI"
        print("✅ State and action at top level (separate from user_response)")
    
    def test_006_multi_failure_has_user_response(self):
        """Test: Multi failure returns user_response field."""
        print("\n--- TEST 006: Multi Failure User Response ---")
        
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
        
        # Verify user_response field
        assert "user_response" in result
        user_response = result["user_response"]
        
        assert "title" in user_response
        assert "message" in user_response
        assert "summary" in user_response
        assert "domains" in user_response
        print("✅ Multi failure has user_response field with title/message/summary/domains")
        
        # Verify state/action still present
        assert result["state"] == "FAILURE"
        assert result["action"] == "EXECUTION_FAILED_MULTI"
        print("✅ State and action at top level (separate from user_response)")


class TestLayer5Step6SingleDomainUnchanged:
    """Verify single-domain path is unchanged."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step6Setup.setup_all()
        yield
    
    def test_007_single_domain_no_user_response(self):
        """Test: Single-domain success does NOT have user_response."""
        print("\n--- TEST 007: Single-Domain No User Response ---")
        
        from app.tests.utils import make_identity
        identity = make_identity("test_007_user")
        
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
        
        execution_payload = result["execution_payload"]
        execution_result = execution_router.route_execution(execution_payload)
        
        result = orchestrator.handle_execution(identity, execution_result)
        
        # Verify NO user_response field (Layer 4 unchanged)
        assert "user_response" not in result
        print("✅ Single-domain success: NO user_response field (unchanged)")
        
        # Verify Layer 4 structure still present
        assert "state" in result
        assert "order_id" in result
        assert "eta" in result
        print("✅ Layer 4 structure preserved")


class TestLayer5Step6Neutrality:
    """Verify neutral, non-advisory messaging."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step6Setup.setup_all()
        yield
    
    def test_008_failure_no_suggestions(self):
        """Test: Failure response has no suggestions."""
        print("\n--- TEST 008: No Suggestions in Failure ---")
        
        failure_reason = {
            "code": "out_of_stock",
            "message": "Item not available",
            "retry_possible": True,
            "metadata": {
                "partial_success": False,
                "successful_domains": [],
                "failed_domains": ["shoes"],
                "results": [
                    {
                        "domain": "shoes",
                        "success": False,
                        "failure_reason": {"message": "Out of stock"}
                    }
                ]
            }
        }
        
        user_response = response_builder.format_multi_execution_failure(failure_reason)
        
        # Check for advisory words
        response_text = str(user_response).lower()
        
        assert "try" not in response_text
        assert "suggest" not in response_text
        assert "please" not in response_text
        print("✅ No advisory language (try/suggest/please)")
        
        # Only facts reported
        assert "failed" in response_text or "failure" in response_text
        print("✅ Only facts reported")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])