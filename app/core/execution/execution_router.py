from app.core.execution.execution_models import ExecutionPayload, ExecutionResult, FailureReason, FailureCode


class ExecutionRouter:
    """
    Central router for execution payloads.
    
    🔒 LAYER 4 RULES:
    - No state transitions
    - No orchestrator access
    - No slot mutations
    - No business logic interpretation
    - Pure routing layer
    
    Routes payload to handler.
    Propagates result without modification.
    """
    
    def __init__(self):
        """Initialize router with handler registry."""
        self._handlers = {}
    
    def register_handler(self, domain_name, handler_instance):
        """
        Register execution handler for domain.
        
        Args:
            domain_name: Domain name (e.g., "food", "shoes")
            handler_instance: Instance of execution handler
        """
        if not hasattr(handler_instance, 'check_availability'):
            raise ValueError(f"Handler for {domain_name} must implement check_availability()")
        if not hasattr(handler_instance, 'check_delivery'):
            raise ValueError(f"Handler for {domain_name} must implement check_delivery()")
        if not hasattr(handler_instance, 'execute'):
            raise ValueError(f"Handler for {domain_name} must implement execute()")
        
        self._handlers[domain_name] = handler_instance
    
    def get_handler(self, domain_name):
        """
        Get execution handler for domain.
        
        Args:
            domain_name: Domain name
            
        Returns:
            Handler instance or None if not found
        """
        return self._handlers.get(domain_name)
    
    def list_handlers(self):
        """List all registered handlers."""
        return list(self._handlers.keys())
    
    def route_execution(self, execution_payload, timeout=30):
        """
        Route execution payload to correct handler.
        
        Flow:
        1. Validate payload structure
        2. Get handler for domain
        3. Run check_availability() → if fail, return result
        4. Run check_delivery() → if fail, return result
        5. Run execute() → return result
        
        🔒 RULE: Router does NOT interpret results.
        Handler returns ExecutionResult with FailureReason.
        Router simply propagates.
        
        Args:
            execution_payload: ExecutionPayload from domain.prepare_execution()
            timeout: Execution timeout in seconds
            
        Returns:
            ExecutionResult (success or failure, as returned by handler)
        """
        
        # Validate payload structure
        if not execution_payload or not execution_payload.domain:
            return ExecutionResult(
                success=False,
                failure_reason=FailureReason(
                    code=FailureCode.INVALID_PAYLOAD,
                    message="Execution payload missing domain",
                    retry_possible=True
                )
            )
        
        # Get handler for domain
        handler = self.get_handler(execution_payload.domain)
        
        if handler is None:
            return ExecutionResult(
                success=False,
                failure_reason=FailureReason(
                    code=FailureCode.SYSTEM_ERROR,
                    message=f"No execution handler for domain '{execution_payload.domain}'",
                    retry_possible=False
                )
            )
        
        # Step 1: Check availability
        try:
            availability_result = handler.check_availability(execution_payload.payload, timeout=timeout)
            
            # 🔒 RULE: If handler returns failure, propagate directly
            if not availability_result.success:
                return availability_result
        
        except TimeoutError:
            return ExecutionResult(
                success=False,
                failure_reason=FailureReason(
                    code=FailureCode.TIMEOUT,
                    message="Availability check timed out",
                    retry_possible=True
                )
            )
        
        except Exception as e:
            return ExecutionResult(
                success=False,
                failure_reason=FailureReason(
                    code=FailureCode.SYSTEM_ERROR,
                    message=f"Availability check error: {str(e)}",
                    retry_possible=False
                )
            )
        
        # Step 2: Check delivery
        try:
            delivery_result = handler.check_delivery(execution_payload.payload, timeout=timeout)
            
            # 🔒 RULE: If handler returns failure, propagate directly
            if not delivery_result.success:
                return delivery_result
            
            # Extract delivery mode selected by handler (fallback logic inside handler)
            delivery_mode = delivery_result.delivery_mode
        
        except TimeoutError:
            return ExecutionResult(
                success=False,
                failure_reason=FailureReason(
                    code=FailureCode.TIMEOUT,
                    message="Delivery check timed out",
                    retry_possible=True
                )
            )
        
        except Exception as e:
            return ExecutionResult(
                success=False,
                failure_reason=FailureReason(
                    code=FailureCode.SYSTEM_ERROR,
                    message=f"Delivery check error: {str(e)}",
                    retry_possible=False
                )
            )
        
        # Step 3: Execute
        try:
            execution_result = handler.execute(execution_payload.payload, selected_delivery_mode=delivery_mode, timeout=timeout)
            
            # 🔒 RULE: Propagate result as-is
            if execution_result.success:
                # Add delivery_mode from step 2 to result
                execution_result.delivery_mode = delivery_mode
            
            return execution_result
        
        except TimeoutError:
            return ExecutionResult(
                success=False,
                failure_reason=FailureReason(
                    code=FailureCode.TIMEOUT,
                    message="Execution timed out",
                    retry_possible=True
                )
            )
        
        except Exception as e:
            return ExecutionResult(
                success=False,
                failure_reason=FailureReason(
                    code=FailureCode.SYSTEM_ERROR,
                    message=f"Execution error: {str(e)}",
                    retry_possible=False
                )
            )


# Global router instance
execution_router = ExecutionRouter()