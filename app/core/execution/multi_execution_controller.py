from typing import Dict, List, Any, Optional
from app.core.execution.execution_router import execution_router


class MultiExecutionController:
    """
    Execute multiple domain payloads sequentially.
    
    🔒 LAYER 5 COORDINATOR (Pure):
    - Takes list of ExecutionPayloads
    - Executes each sequentially via execution_router
    - Collects results
    - Reports overall status
    
    NO state mutations
    NO slot modifications
    NO business logic interpretation
    NO transition handling
    
    Just coordination.
    """
    @staticmethod
    def execute_all(
        execution_payloads: List[Dict[str, Any]], 
        strategy_map: Optional[Dict[str, str]] = None,
        timeout: int = 30
    ) -> Dict[str, Any]:
        """
        Execute all payloads sequentially.
        
        🔒 LAYER 5 COORDINATION (Pure):
        - Takes list of ExecutionPayloads
        - Executes each sequentially via execution_router
        - Collects results
        - Reports overall status
        
        🆕 STEP 7: Accepts optional strategy_map for future routing
        
        ⚠️ IMPORTANT:
        strategy_map is OPTIONAL and currently UNUSED (reserved for strategy-aware adapters)
        This layer remains blind to execution strategy.
        Strategy is resolved at orchestration level only.
        
        Backward compatible: Old Layer 4 tests work without passing strategy_map.
        New Step 7 code can pass strategy_map for future extension.
        
        ...
        
        Args:
            execution_payloads: List of execution payloads
                [
                    {"domain": "food", "payload": {...}},
                    {"domain": "shoes", "payload": {...}}
                ]
            strategy_map: (Optional) Strategy routing map
                {"food": "local", "shoes": "ecommerce"}
                If None, defaults to empty dict (unused anyway)
                Currently unused (reserved for Layer 6+)
            timeout: Timeout per domain execution (seconds)
            
        Returns:
            {
                "overall_success": bool,
                "partial_success": bool,
                "results": [
                    {
                        "domain": "food",
                        "success": bool,
                        "order_id": str or None,
                        "eta": str or None,
                        "delivery_mode": str or None,
                        "failure_reason": {...} or None
                    }
                ]
            }
        """
        
        if not execution_payloads:
            return {
                "overall_success": False,
                "partial_success": False,
                "results": []
            }
        
        # Collect results in order
        results = []
        success_count = 0
        fail_count = 0
        
        # 🔒 EXECUTION LOOP: Unchanged from Step 4
        # strategy_map is accepted but NOT used (layer discipline)
        
        for payload in execution_payloads:
            # Handle both dict (old tests) and ExecutionPayload (orchestrator)
            if isinstance(payload, dict):
                domain = payload.get("domain")
            else:
                # ExecutionPayload object
                domain = payload.domain
            
            # Execute this domain (strategy not consulted here)
            execution_result = execution_router.route_execution(payload, timeout)
            
            # Format result
            if execution_result.success:
                success_count += 1
                result_entry = {
                    "domain": domain,
                    "success": True,
                    "order_id": execution_result.order_id,
                    "eta": execution_result.eta,
                    "delivery_mode": execution_result.delivery_mode,
                    "failure_reason": None
                }
            else:
                fail_count += 1
                result_entry = {
                    "domain": domain,
                    "success": False,
                    "order_id": None,
                    "eta": None,
                    "delivery_mode": None,
                    "failure_reason": execution_result.failure_reason.to_dict() if execution_result.failure_reason else None
                }
            
            results.append(result_entry)
        
        # Analyze overall status
        total = len(results)
        
        if success_count == total:
            # Case 1: All success
            overall_success = True
            partial_success = False
        
        elif success_count > 0 and fail_count > 0:
            # Case 2: Mixed (at least one success + one failure)
            overall_success = False
            partial_success = True
        
        else:
            # Case 3: All fail
            overall_success = False
            partial_success = False
        
        return {
            "overall_success": overall_success,
            "partial_success": partial_success,
            "results": results
        }


# Global instance
multi_execution_controller = MultiExecutionController()