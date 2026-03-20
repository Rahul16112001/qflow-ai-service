from enum import Enum
from typing import Dict, List, Any


class ExecutionStrategy(Enum):
    """
    Execution strategy for domain orders.
    
    🔒 LAYER 5 STRATEGY POLICY:
    - LOCAL: Execute via local fulfillment
    - ECOMMERCE: Execute via ecommerce platform
    
    Minimal surface area. Extensible.
    """
    LOCAL = "local"
    ECOMMERCE = "ecommerce"


# Domain-to-strategy mapping (pure lookup table)
DOMAIN_STRATEGY_CONFIG = {
    "food": ExecutionStrategy.LOCAL,
    "shoes": ExecutionStrategy.ECOMMERCE,
    # Add more domains as needed
}


class CommerceStrategy:
    """
    Resolve execution strategy for domains.
    
    🔒 PURE FUNCTION LAYER:
    - No context access
    - No state mutation
    - No imports from orchestrator/router/handler
    - Deterministic lookup only
    - Conservative defaults
    
    Used by: Orchestrator only
    Consumed by: MultiExecutionController (via orchestrator)
    """
    
    @staticmethod
    def resolve(execution_payloads: List[Dict[str, Any]]) -> Dict[str, str]:
        """
        Resolve execution strategy for each domain in payloads.
        
        🔒 RULE: Deterministic, no side effects
        
        Args:
            execution_payloads: List of execution payloads
                [
                    {"domain": "food", "payload": {...}},
                    {"domain": "shoes", "payload": {...}}
                ]
        
        Returns:
            strategy_map: Domain → strategy string
                {
                    "food": "local",
                    "shoes": "ecommerce"
                }
        
        Logic:
        1. For each payload, get domain
        2. Look up strategy in DOMAIN_STRATEGY_CONFIG
        3. If not found, default to LOCAL (conservative)
        4. Return as string values (enum.value)
        """
        
        strategy_map = {}
        
        for payload in execution_payloads:
            domain = payload.get("domain")
            
            # Look up strategy, default to LOCAL
            strategy_enum = DOMAIN_STRATEGY_CONFIG.get(
                domain,
                ExecutionStrategy.LOCAL  # Conservative fallback
            )
            
            # Store as string value (not enum)
            strategy_map[domain] = strategy_enum.value
        
        return strategy_map


# Global instance
commerce_strategy = CommerceStrategy()