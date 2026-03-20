class DomainRegistry:
    """
    Central registry for all domains.
    Single source of truth.
    
    🔒 RULES:
    - No direct domain instantiation elsewhere
    - All domain lookups go through registry
    - Missing domain → None
    """
    
    def __init__(self):
        self._domains = {}
    
    def register_domain(self, name, domain_instance):
        """
        Register a domain instance.
        
        Args:
            name: Domain name (e.g., "food", "shoes")
            domain_instance: Instance of BaseDomain subclass
        """
        if not hasattr(domain_instance, 'required_slots'):
            raise ValueError(f"Domain {name} must implement required_slots()")
        if not hasattr(domain_instance, 'validate'):
            raise ValueError(f"Domain {name} must implement validate()")
        if not hasattr(domain_instance, 'prepare_execution'):
            raise ValueError(f"Domain {name} must implement prepare_execution()")
        
        self._domains[name] = domain_instance
        print(f"✅ Domain registered: {name}")
    
    def get_domain(self, name):
        """
        Get domain instance by name.
        
        Args:
            name: Domain name
            
        Returns:
            Domain instance or None if not found
        """
        return self._domains.get(name)
    
    def list_domains(self):
        """List all registered domains."""
        return list(self._domains.keys())
    
    def reset(self):
        """
        Clear all registered domains.
        
        Used for testing to ensure clean state between test runs.
        
        🔒 TEST ONLY: Never call in production.
        """
        self._domains = {}
    
    def domain_exists(self, name):
        """Check if domain is registered."""
        return name in self._domains
    
    def clear(self):
     """Clear all registered domains (used in tests)."""
     self._domains.clear()


# Global registry instance
domain_registry = DomainRegistry()