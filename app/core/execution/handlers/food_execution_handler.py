from app.core.execution.execution_models import ExecutionResult, FailureReason, FailureCode
from typing import Dict, Any


class FoodExecutionHandler:
    """
    Execution handler for Food domain.
    
    🔒 LAYER 4 RULES:
    - Returns ExecutionResult for ALL operations
    - Interprets business logic
    - Assigns appropriate FailureReason codes
    - No orchestrator access
    - No slot mutations
    - No state transitions
    
    Responsibilities:
    - Check item availability
    - Check delivery feasibility + fallback logic
    - Execute order placement
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Initialize handler with configuration.
        
        Args:
            config: Configuration dict
                - shop_api_url: API endpoint for shop
                - delivery_service: Delivery service instance
                - timeout: Default timeout
        """
        self.config = config or {}
        self.shop_api_url = self.config.get("shop_api_url", "http://localhost:8000")
        self.delivery_service = self.config.get("delivery_service")
        self.default_timeout = self.config.get("timeout", 30)
    
    def check_availability(self, payload: Dict[str, Any], timeout: int = None) -> ExecutionResult:
        """
        Check if items are available in shop.
        
        Business logic:
        - Validate each item exists
        - Check quantity is in stock
        - Return availability status
        
        Returns:
            ExecutionResult.success = True if all items available
            ExecutionResult.success = False with FailureReason if any item unavailable
        """
        
        timeout = timeout or self.default_timeout
        
        try:
            # Extract items from payload
            items = payload.get("items", [])
            
            if not items:
                return ExecutionResult(
                    success=False,
                    failure_reason=FailureReason(
                        code=FailureCode.INVALID_PAYLOAD,
                        message="No items in order",
                        retry_possible=False
                    )
                )
            
            # 🔒 SIMULATED: In production, call shop API
            # For now: deterministic check based on item names
            
            for item in items:
                item_name = item.get("name", "").lower()
                quantity = item.get("quantity", 0)
                
                # Simulate availability check
                # (In production: call shop_api_url with timeout)
                available = self._check_item_available(item_name, quantity)
                
                if not available:
                    return ExecutionResult(
                        success=False,
                        failure_reason=FailureReason(
                            code=FailureCode.OUT_OF_STOCK,
                            message=f"Item '{item_name}' not available in requested quantity",
                            retry_possible=True
                        )
                    )
            
            # All items available
            return ExecutionResult(success=True)
        
        except Exception as e:
            return ExecutionResult(
                success=False,
                failure_reason=FailureReason(
                    code=FailureCode.SYSTEM_ERROR,
                    message=f"Availability check failed: {str(e)}",
                    retry_possible=False
                )
            )
    
    def check_delivery(self, payload: Dict[str, Any], timeout: int = None) -> ExecutionResult:
        """
        Check delivery feasibility and select best delivery mode.
        
        Business logic:
        - Try shop's own delivery first
        - Fallback to Qflow delivery
        - Fallback to alternate vendor
        - Final fallback to pickup
        
        🔒 AUTOMATIC FALLBACK:
        If requested delivery_type not available, try alternatives silently.
        Return selected mode in ExecutionResult.delivery_mode.
        
        🔒 IMPORTANT:
        Router will extract delivery_mode and pass it to execute().
        execute() uses this SELECTED mode, not original payload delivery_type.
        
        Returns:
            ExecutionResult.success = True if any delivery mode available
            ExecutionResult.delivery_mode = selected mode ("delivery", "pickup", "alternate")
            ExecutionResult.success = False with FailureReason if no mode available
        """
        
        timeout = timeout or self.default_timeout
        
        try:
            # Extract delivery preference (for logging only)
            requested_delivery_type = payload.get("delivery_type", "delivery")
            
            # Priority order for delivery fallback
            delivery_priority = [
                ("delivery", "shop_delivery"),
                ("delivery", "qflow_delivery"),
                ("delivery", "alternate_vendor"),
                ("pickup", "pickup")
            ]
            
            # Try each delivery mode in priority order
            for mode, service in delivery_priority:
                is_available = self._check_delivery_available(mode, service, payload)
                
                if is_available:
                    # 🔒 Return selected mode
                    # Router will pass this to execute()
                    return ExecutionResult(
                        success=True,
                        delivery_mode=mode
                    )
            
            # No delivery mode available
            return ExecutionResult(
                success=False,
                failure_reason=FailureReason(
                    code=FailureCode.DELIVERY_UNAVAILABLE,
                    message="No delivery mode available for this area",
                    retry_possible=True
                )
            )
        
        except Exception as e:
            return ExecutionResult(
                success=False,
                failure_reason=FailureReason(
                    code=FailureCode.SYSTEM_ERROR,
                    message=f"Delivery check failed: {str(e)}",
                    retry_possible=False
                )
            )
    
    def execute(self, payload: Dict[str, Any], selected_delivery_mode: str = None, timeout: int = None) -> ExecutionResult:
        """
        Execute order placement.
        
        Business logic:
        - Create order in system
        - Generate order ID
        - Calculate ETA
        - Confirm with shop
        
        🔒 IMPORTANT:
        selected_delivery_mode comes from check_delivery() result.
        This is the ACTUAL mode to use, not payload.delivery_type.
        
        Args:
            payload: Order payload
            selected_delivery_mode: Delivery mode selected by check_delivery()
            timeout: Execution timeout
        
        Returns:
            ExecutionResult.success = True with order_id, eta
            ExecutionResult.success = False with FailureReason if execution fails
        """
        
        timeout = timeout or self.default_timeout
        
        try:
            # Extract order details
            items = payload.get("items", [])
            
            # 🔒 Use selected mode from check_delivery(), not original
            delivery_mode = selected_delivery_mode or payload.get("delivery_type", "delivery")
            
            if not items:
                return ExecutionResult(
                    success=False,
                    failure_reason=FailureReason(
                        code=FailureCode.INVALID_PAYLOAD,
                        message="Cannot execute order without items",
                        retry_possible=False
                    )
                )
            
            # 🔒 Call _place_order with structured failure codes
            # (no string parsing)
            order_result = self._place_order(items, delivery_mode)
            
            if order_result["success"]:
                return ExecutionResult(
                    success=True,
                    order_id=order_result.get("order_id"),
                    eta=order_result.get("eta")  # e.g., "30 minutes"
                )
            
            else:
                # 🔒 Extract structured failure code from result
                # NO string inspection
                failure_code = order_result.get("failure_code", FailureCode.SYSTEM_ERROR)
                message = order_result.get("message", "Order execution failed")
                retry_possible = order_result.get("retry_possible", True)
                
                return ExecutionResult(
                    success=False,
                    failure_reason=FailureReason(
                        code=failure_code,
                        message=message,
                        retry_possible=retry_possible
                    )
                )
        
        except Exception as e:
            return ExecutionResult(
                success=False,
                failure_reason=FailureReason(
                    code=FailureCode.SYSTEM_ERROR,
                    message=f"Order execution failed: {str(e)}",
                    retry_possible=False
                )
            )
    
    # ==================== PRIVATE HELPER METHODS ====================
    # (Simulated for testing without external APIs)
    
    def _check_item_available(self, item_name: str, quantity: int) -> bool:
        """
        Simulated availability check.
        
        In production: Call shop API with timeout.
        """
        # Simulate: Most items available, "unavailable_item" is not
        if item_name == "unavailable_item":
            return False
        
        # Simulate: Max quantity per item is 100
        if quantity > 100:
            return False
        
        return True
    
    def _check_delivery_available(self, mode: str, service: str, payload: Dict[str, Any]) -> bool:
        """
        Simulated delivery availability check.
        
        In production: Call delivery service API with timeout.
        """
        # Simulate: shop_delivery always available (primary mode)
        if service == "shop_delivery":
            return True
        
        # Simulate: qflow_delivery available
        if service == "qflow_delivery":
            return True
        
        # Simulate: alternate_vendor available
        if service == "alternate_vendor":
            return True
        
        # Simulate: pickup always available (final fallback)
        if service == "pickup":
            return True
        
        return False
    
    def _place_order(self, items: list, delivery_mode: str) -> Dict[str, Any]:
        """
        Simulated order placement.
        
        🔒 STRUCTURED FAILURE CODES:
        Returns failure_code as FailureCode enum, not inferred from strings.
        
        In production: Call order placement API with timeout.
        
        Returns:
            {
                "success": True/False,
                "order_id": str (if success),
                "eta": str (if success),
                "failure_code": FailureCode (if failed),
                "message": str,
                "retry_possible": bool
            }
        """
        # Simulate order creation
        order_id = f"FOOD-{hash(str(items)) % 100000}"
        
        # Simulate: "fail_order" item triggers availability failure
        if any(item.get("name", "").startswith("fail_") for item in items):
            return {
                "success": False,
                "failure_code": FailureCode.OUT_OF_STOCK,
                "message": "Item no longer in stock",
                "retry_possible": True
            }
        
        # Simulate: "closed_shop" item triggers shop closed
        if any(item.get("name") == "closed_shop" for item in items):
            return {
                "success": False,
                "failure_code": FailureCode.SHOP_CLOSED,
                "message": "Shop is currently closed",
                "retry_possible": True
            }
        
        # Simulate: "area_blocked" item triggers area block
        if any(item.get("name") == "area_blocked" for item in items):
            return {
                "success": False,
                "failure_code": FailureCode.AREA_BLOCKED,
                "message": "Delivery not available in your area",
                "retry_possible": True
            }
        
        # Success
        return {
            "success": True,
            "order_id": order_id,
            "eta": "30 minutes"
        }