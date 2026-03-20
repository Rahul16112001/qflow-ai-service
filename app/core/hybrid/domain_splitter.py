from typing import Dict, List, Any
from app.core.domains.domain_registry import domain_registry


class DomainSplitter:
    """
    Split items across multiple domains.
    
    🔒 LAYER 5 PURE STRUCTURAL LAYER:
    - No validation
    - No state mutation
    - No execution logic
    - Deterministic, stateless
    
    Detects which domain each item belongs to.
    Groups items by domain.
    Decides execution mode (SINGLE vs MULTI_DOMAIN).
    """
    
    @staticmethod
    def split(slots: Dict[str, Any]) -> Dict[str, Any]:
        """
        Split items by domain.
        
        🔒 RULE: Exact vocabulary match via domain_registry
        
        Logic:
        1. Extract items from slots
        2. Get registered domains
        3. For each item: match name (case-insensitive) to domain
        4. If no match: fallback to slots["domain"]
        5. Group items by detected domain
        6. Decide mode (SINGLE or MULTI_DOMAIN)
        
        Args:
            slots: Slot state with items and domain
            
        Returns:
            {
                "mode": "SINGLE_DOMAIN" | "MULTI_DOMAIN",
                "primary_domain": str (if SINGLE),
                "items_by_domain": {domain: [items]},
                "domain_count": int
            }
        """
        
        # Extract data
        items = slots.get("items", [])
        fallback_domain = slots.get("domain")
        
        # Get registered domains
        registered_domains = domain_registry.list_domains()
        
        # Initialize mapping
        items_by_domain = {}
        
        # Process each item
        for item in items:
            item_name = item.get("name", "").lower()
            
            # Try exact vocabulary match
            detected_domain = None
            
            for domain in registered_domains:
                # Exact match: does item name contain domain name?
                if domain.lower() in item_name:
                    detected_domain = domain
                    break
            
            # Fallback to slot domain if no match
            if detected_domain is None:
                detected_domain = fallback_domain
            
            # Group by domain
            if detected_domain not in items_by_domain:
                items_by_domain[detected_domain] = []
            
            items_by_domain[detected_domain].append(item)
        
        # Decide mode
        domain_count = len(items_by_domain)
        
        if domain_count == 0:
            # No items
            mode = "SINGLE_DOMAIN"
            primary_domain = fallback_domain
        elif domain_count == 1:
            # Single domain
            mode = "SINGLE_DOMAIN"
            primary_domain = list(items_by_domain.keys())[0]
        else:
            # Multiple domains
            mode = "MULTI_DOMAIN"
            primary_domain = None
        
        return {
            "mode": mode,
            "primary_domain": primary_domain,
            "items_by_domain": items_by_domain,
            "domain_count": domain_count
        }


# Global instance
domain_splitter = DomainSplitter()