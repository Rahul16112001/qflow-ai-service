from app.core.execution.execution_models import ExecutionResult, FailureReason, FailureCode
from typing import Dict, Any


class ShoesExecutionHandler:
    """
    Execution handler for Shoes domain.
    
    🔒 LAYER 4 RULES:
    - Returns ExecutionResult for ALL operations
    - Interprets business logic
    - Assigns appropriate FailureReason codes
    - No orchestrator access
    - No slot mutations
    - No state transitions
    
    Domain-specific logic:
    - Validate shoe size availability
    - Check size-specific inventory
    - Handle size-based delivery constraints
    
    Responsibilities:
    - Check item + size availability
    - Check delivery feasibility + fallback logic
    - Execute order placement
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Initialize handler with configuration.
        
        Args:
            config: Configuration dict
                - inventory_api_url: API endpoint for inventory
                - delivery_service: Delivery service instance
                - timeout: Default timeout
        """
        self.config = config or {}
        self.inventory_api_url = self.config.get("inventory_api_url", "http://localhost:8000")
        self.delivery_service = self.config.get("delivery_service")
        self.default_timeout = self.config.get("timeout", 30)
        
        # Valid shoe sizes
        self.valid_sizes = ["XS", "S", "M", "L", "XL", "XXL"]
    
    def check_availability(self, payload: Dict[str, Any], timeout: int = None) -> ExecutionResult:
        """
        Check if items are available in requested size.
        
        Business logic:
        - Validate each item exists
        - Check size is valid
        - Check quantity in stock for that size
        - Return availability status
        
        Domain-specific: Size must be present and valid
        
        Returns:
            ExecutionResult.success = True if all items available in size
            ExecutionResult.success = False with FailureReason if any item/size unavailable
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
            
            # Extract size (domain-specific)
            size = payload.get("size")
            
            if not size:
                return ExecutionResult(
                    success=False,
                    failure_reason=FailureReason(
                        code=FailureCode.INVALID_PAYLOAD,
                        message="Size not specified",
                        retry_possible=False
                    )
                )
            
            # Validate size
            if size not in self.valid_sizes:
                return ExecutionResult(
                    success=False,
                    failure_reason=FailureReason(
                        code=FailureCode.INVALID_PAYLOAD,
                        message=f"Invalid size '{size}'. Must be one of {self.valid_sizes}",
                        retry_possible=False
                    )
                )
            
            # 🔒 SIMULATED: In production, call inventory API
            # For now: deterministic check based on item names
            
            for item in items:
                item_name = item.get("name", "").lower()
                quantity = item.get("quantity", 0)
                
                # Simulate availability check with size
                # (In production: call inventory_api_url with timeout)
                available = self._check_item_size_available(item_name, size, quantity)
                
                if not available:
                    return ExecutionResult(
                        success=False,
                        failure_reason=FailureReason(
                            code=FailureCode.OUT_OF_STOCK,
                            message=f"Item '{item_name}' not available in size '{size}' for requested quantity",
                            retry_possible=True
                        )
                    )
            
            # All items available in size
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
        
        Domain-specific:
        - Some sizes may have pickup-only constraint (e.g., custom fit)
        - Check size-based delivery restrictions
        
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
            # Extract size for size-specific checks
            size = payload.get("size")
            
            # Priority order for delivery fallback
            delivery_priority = [
                ("delivery", "shop_delivery"),
                ("delivery", "qflow_delivery"),
                ("delivery", "alternate_vendor"),
                ("pickup", "pickup")
            ]
            
            # Try each delivery mode in priority order
            for mode, service in delivery_priority:
                is_available = self._check_delivery_available(mode, service, size, payload)
                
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
                    message="No delivery mode available for this area and size",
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
        Execute order placement for shoes.
        
        Business logic:
        - Create order in system
        - Generate order ID
        - Calculate ETA (may vary by size/delivery)
        - Confirm with inventory
        
        Domain-specific:
        - Size must be included in order
        - Size affects ETA calculation
        
        🔒 IMPORTANT:
        selected_delivery_mode comes from check_delivery() result.
        This is the ACTUAL mode to use, not payload.delivery_type.
        
        Args:
            payload: Order payload (includes size)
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
            size = payload.get("size")
            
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
            
            if not size:
                return ExecutionResult(
                    success=False,
                    failure_reason=FailureReason(
                        code=FailureCode.INVALID_PAYLOAD,
                        message="Cannot execute order without size",
                        retry_possible=False
                    )
                )
            
            # 🔒 Call _place_order with structured failure codes
            # (no string parsing)
            order_result = self._place_order(items, size, delivery_mode)
            
            if order_result["success"]:
                return ExecutionResult(
                    success=True,
                    order_id=order_result.get("order_id"),
                    eta=order_result.get("eta")  # e.g., "2-3 business days"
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
    
    def _check_item_size_available(self, item_name: str, size: str, quantity: int) -> bool:
        """
        Simulated size-specific availability check.
        
        In production: Call inventory API with size parameter.
        """
        # Simulate: Most items available in most sizes
        if item_name == "unavailable_item":
            return False
        
        # Simulate: Size XXL has limited stock (max 5 per item)
        if size == "XXL" and quantity > 5:
            return False
        
        # Simulate: Max quantity per item per size is 50
        if quantity > 50:
            return False
        
        return True
    
    def _check_delivery_available(self, mode: str, service: str, size: str, payload: Dict[str, Any]) -> bool:
        """
        Simulated size-specific delivery availability check.
        
        Domain-specific: Some sizes may have delivery constraints.
        
        In production: Call delivery service API with size parameter.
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
    
    def _place_order(self, items: list, size: str, delivery_mode: str) -> Dict[str, Any]:
        """
        Simulated order placement for shoes.
        
        🔒 STRUCTURED FAILURE CODES:
        Returns failure_code as FailureCode enum, not inferred from strings.
        
        Domain-specific:
        - Order ID includes size
        - ETA varies by size and delivery mode
        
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
        # Simulate order creation with size
        order_id = f"SHOES-{size}-{hash(str(items)) % 100000}"
        
        # Simulate: "fail_order" item triggers availability failure
        if any(item.get("name", "").startswith("fail_") for item in items):
            return {
                "success": False,
                "failure_code": FailureCode.OUT_OF_STOCK,
                "message": f"Item not available in size {size}",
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
        
        # Success - ETA depends on size and delivery mode
        # Larger sizes may take longer for custom fitting
        if size in ["XL", "XXL"]:
            eta = "2-3 business days (custom fit)"
        else:
            eta = "1-2 business days"
        
        return {
            "success": True,
            "order_id": order_id,
            "eta": eta
        }