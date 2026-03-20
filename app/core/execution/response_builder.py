from typing import Dict, Any, Optional


class ResponseBuilder:
    """
    Builds user-facing responses for execution layer.
    
    🔒 LAYER 4 RULES:
    - No state mutations
    - No orchestration decisions
    - No business logic
    - Pure message formatting
    - No suggestions unless explicitly requested
    
    Responsibilities:
    - Format success responses
    - Format failure responses with retry options
    - Generate clear, neutral messages
    - Report facts, offer actions only
    """
    
    # ==================== SUCCESS TEMPLATES ====================
    
    @staticmethod
    def format_execution_success(execution_result: Dict[str, Any], domain: str) -> Dict[str, str]:
        """
        Format execution success response.
        
        Args:
            execution_result: Result from orchestrator.handle_execution()
                - order_id: Order ID
                - eta: Estimated time
                - delivery_mode: Selected delivery mode
            domain: Domain name (food, shoes, etc)
            
        Returns:
            {
                "title": str,
                "message": str,
                "order_id": str,
                "eta": str,
                "delivery_mode": str,
                "next_steps": str
            }
        """
        
        order_id = execution_result.get("order_id")
        eta = execution_result.get("eta")
        delivery_mode = execution_result.get("delivery_mode")
        
        # Domain-specific templates
        if domain == "food":
            title = "🎉 Order Confirmed!"
            message = "Your order has been placed."
            next_steps = "You will receive updates on your order."
        
        elif domain == "shoes":
            title = "🎉 Order Confirmed!"
            message = "Your order has been placed."
            next_steps = "You will receive updates on your order."
        
        else:
            title = "🎉 Order Confirmed!"
            message = "Your order has been placed."
            next_steps = "You will receive updates on your order."
        
        # Delivery mode details
        delivery_details = ResponseBuilder._format_delivery_mode(delivery_mode)
        
        return {
            "title": title,
            "message": message,
            "order_id": order_id,
            "eta": eta,
            "delivery_mode": delivery_details,
            "next_steps": next_steps,
            "action": "ORDER_COMPLETE"
        }
    
    # ==================== FAILURE TEMPLATES ====================
    
    @staticmethod
    def format_execution_failure(failure_reason: Dict[str, Any]) -> Dict[str, Any]:
        """
        Format execution failure response with retry options.
        
        🔒 RULE: Do NOT interpret failure reason.
        Simply format provided information.
        
        Args:
            failure_reason: Dict with:
                - code: Failure code string (e.g., "out_of_stock")
                - message: Neutral failure message
                - retry_possible: bool
            
        Returns:
            {
                "title": str,
                "message": str,
                "reason_code": str,
                "retry_possible": bool,
                "options": [...]
            }
        """
        
        code = failure_reason.get("code")
        message = failure_reason.get("message")
        retry_possible = failure_reason.get("retry_possible", True)
        
        # 🔒 STRING-BASED CODES ONLY (no enum)
        # Build title based on code
        if code == "out_of_stock":
            title = "❌ Items Unavailable"
        
        elif code == "delivery_unavailable":
            title = "❌ Delivery Unavailable"
        
        elif code == "shop_closed":
            title = "❌ Shop Closed"
        
        elif code == "area_blocked":
            title = "❌ Area Not Served"
        
        elif code == "timeout":
            title = "⏱️ Request Timed Out"
        
        elif code == "system_error":
            title = "⚠️ System Error"
        
        elif code == "invalid_payload":
            title = "❌ Invalid Order"
        
        else:
            title = "❌ Order Failed"
        
        # 🔒 NO ADVISORY TEXT
        # Just report the fact
        detailed_message = message
        
        # Build retry options based on flags only
        options = ResponseBuilder._build_failure_options(retry_possible)
        
        return {
            "title": title,
            "message": detailed_message,
            "reason_code": code,
            "retry_possible": retry_possible,
            "options": options,
            "action": "EXECUTION_FAILED"
        }
    
    # ==================== PRIVATE HELPERS ====================
    
    @staticmethod
    def _format_delivery_mode(delivery_mode: str) -> str:
        """
        Format delivery mode for user display.
        
        Args:
            delivery_mode: "delivery", "pickup", "alternate"
            
        Returns:
            Formatted string with emoji and description
        """
        
        if delivery_mode == "delivery":
            return "🚚 Home Delivery"
        elif delivery_mode == "pickup":
            return "🏪 Pickup"
        elif delivery_mode == "alternate":
            return "🔄 Alternate Vendor Delivery"
        else:
            return delivery_mode
    
    @staticmethod
    def _build_failure_options(retry_possible: bool) -> list:
        """
        Build user action options.
        
        🔒 RULE: Build from flags only, not from code/phase.
        
        Args:
            retry_possible: Can user retry?
            
        Returns:
            List of available actions
        """
        
        options = []
        
        # Allow retry if possible
        if retry_possible:
            options.append({
                "action": "RETRY",
                "label": "🔄 Retry",
                "description": "Retry the order"
            })
        
        # Always allow editing
        options.append({
            "action": "EDIT_ORDER",
            "label": "✏️ Edit Order",
            "description": "Modify order details"
        })
        
        # Always allow cancellation
        options.append({
            "action": "CANCEL",
            "label": "❌ Cancel",
            "description": "Cancel and start over"
        })
        
        return options
    
    # ==================== CONFIRMATION TEMPLATES ====================
    
    @staticmethod
    def format_order_summary(slots: Dict[str, Any], domain: str) -> Dict[str, Any]:
        """
        Format order summary for WAITING_CONFIRMATION.
        
        Args:
            slots: Current slot state
            domain: Domain name
            
        Returns:
            {
                "title": str,
                "order_details": {...},
                "message": str
            }
        """
        
        items = slots.get("items", [])
        delivery_type = slots.get("delivery_type")
        
        # Format items
        formatted_items = []
        for item in items:
            formatted_items.append({
                "name": item.get("name"),
                "quantity": item.get("quantity")
            })
        
        # Domain-specific templates
        if domain == "food":
            title = "🍕 Order Summary"
            message = "Please confirm your order."
        elif domain == "shoes":
            size = slots.get("size")
            title = "👟 Order Summary"
            message = f"Please confirm your order (Size: {size})."
        else:
            title = "📦 Order Summary"
            message = "Please confirm your order."
        
        return {
            "title": title,
            "items": formatted_items,
            "delivery_type": delivery_type,
            "item_count": len(formatted_items),
            "message": message,
            "action": "CONFIRM_ORDER"
        }
    
    # ==================== STATE-SPECIFIC MESSAGES ====================
    
    @staticmethod
    def format_listening_mode_response() -> Dict[str, str]:
        """
        Format response when system enters LISTEN_MODE.
        
        Returns:
            Neutral acknowledgment message
        """
        
        return {
            "title": "👂 Listening",
            "message": "I didn't understand that. Please rephrase.",
            "examples": [
                "'I want to order pizza'",
                "'Show me the menu'",
                "'Help'"
            ],
            "action": "LISTEN_MODE"
        }
    
    @staticmethod
    def format_task_blocked_response() -> Dict[str, str]:
        """
        Format response when new task blocked due to active task.
        
        Returns:
            Message explaining task is already active
        """
        
        return {
            "title": "⚠️ Task Active",
            "message": "You are currently completing a task.",
            "options": [
                "Continue with current task",
                "Cancel and start over"
            ],
            "action": "TASK_BLOCKED"
        }
    
    @staticmethod
    def format_unrelated_intent_blocked() -> Dict[str, str]:
        """
        Format response when unrelated intent blocked during active task.
        
        Returns:
            Message explaining topic switching blocked
        """
        
        return {
            "title": "🎯 Focus Required",
            "message": "Complete your current order first.",
            "action": "INTENT_BLOCKED"
        }
    
    # ==================== VALIDATION FAILURE ====================
    
    @staticmethod
    def format_validation_failure(error_message: str, domain: str) -> Dict[str, Any]:
        """
        Format validation failure response (Layer 3).
        
        🔒 RULE: Report error, offer actions only.
        
        Args:
            error_message: Error from domain.validate()
            domain: Domain name
            
        Returns:
            Structured failure response
        """
        
        return {
            "title": "❌ Order Invalid",
            "message": error_message,
            "options": [
                {
                    "action": "EDIT_SLOTS",
                    "label": "✏️ Fix Order",
                    "description": "Modify your order"
                },
                {
                    "action": "CANCEL",
                    "label": "❌ Cancel",
                    "description": "Start over"
                }
            ],
            "action": "VALIDATION_FAILED"
        }
    
    # ==================== NEUTRAL FAILURE RESPONSE ====================
    
    @staticmethod
    def format_generic_error(error_message: str) -> Dict[str, Any]:
        """
        Format generic error response.
        
        Args:
            error_message: Error message
            
        Returns:
            Structured error response
        """
        
        return {
            "title": "❌ Error",
            "message": error_message,
            "options": [
                {
                    "action": "CANCEL",
                    "label": "❌ Cancel",
                    "description": "Start over"
                }
            ],
            "action": "ERROR"
        }
    
    # ==================== MULTI-DOMAIN TEMPLATES ====================
    
    @staticmethod
    def format_multi_execution_success(results: list) -> Dict[str, Any]:
        """
        Format multi-domain execution success.
        
        🔒 RULE: Presentation only. No state logic.
        Orchestrator adds state/action/phase.
        
        Args:
            results: List of per-domain results
                [
                    {"domain": "food", "success": True, "order_id": "..."},
                    {"domain": "shoes", "success": True, "order_id": "..."}
                ]
        
        Returns:
            {
                "title": str,
                "message": str,
                "orders": [...]
            }
        """
        
        # Count successes
        success_count = len(results)
        
        # Build order list
        orders = []
        for result in results:
            if result["success"]:
                orders.append({
                    "domain": result["domain"],
                    "order_id": result["order_id"],
                    "eta": result["eta"],
                    "delivery_mode": result["delivery_mode"]
                })
        
        # Format title based on domain count
        if success_count == 1:
            title = "🎉 Order Confirmed!"
        else:
            title = f"🎉 {success_count} Orders Confirmed!"
        
        # Neutral message
        message = "All orders have been placed successfully."
        
        return {
            "title": title,
            "message": message,
            "orders": orders,
            "order_count": success_count
        }
    
    @staticmethod
    def format_multi_execution_failure(failure_reason: Dict[str, Any]) -> Dict[str, Any]:
        """
        Format multi-domain execution failure.
        
        🔒 RULE: Report status only. No suggestions.
        Neutral presentation of what happened.
        
        Args:
            failure_reason: Dict with:
                - code: Failure code string
                - message: Neutral message
                - retry_possible: bool
                - metadata: {partial_success, successful_domains, failed_domains, results}
        
        Returns:
            {
                "title": str,
                "message": str,
                "summary": {...}
            }
        """
        
        message = failure_reason.get("message", "Order execution failed")
        retry_possible = failure_reason.get("retry_possible", False)
        metadata = failure_reason.get("metadata", {})
        
        partial_success = metadata.get("partial_success", False)
        successful_domains = metadata.get("successful_domains", [])
        failed_domains = metadata.get("failed_domains", [])
        results = metadata.get("results", [])
        
        # Build title based on failure type
        if partial_success:
            title = "⚠️ Partial Execution"
        else:
            title = "❌ Execution Failed"
        
        # Build summary
        summary = {
            "partial_success": partial_success,
            "successful_count": len(successful_domains),
            "failed_count": len(failed_domains)
        }
        
        # Include domain lists
        if successful_domains:
            summary["succeeded"] = successful_domains
        
        if failed_domains:
            summary["failed"] = failed_domains
        
        # Build domain details
        domain_details = []
        for result in results:
            detail = {
                "domain": result["domain"],
                "success": result["success"]
            }
            
            if result["success"]:
                detail["order_id"] = result["order_id"]
            else:
                detail["error"] = result["failure_reason"]["message"] if result["failure_reason"] else "Unknown error"
            
            domain_details.append(detail)
        
        result = {
             "title": title,
             "message": message,
             "summary": summary,
             "domains": domain_details
            }

        if partial_success:
          result["retry_possible"] = retry_possible

        return result


# Global instance
response_builder = ResponseBuilder()