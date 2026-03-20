from abc import ABC, abstractmethod


class BaseDomain(ABC):
    """
    Base contract for all domains.
    
    Domains are plug-in modules that:
    - Define required slots
    - Validate slot data
    - Prepare execution payload
    - Do NOT mutate orchestrator state
    - Do NOT trigger transitions
    - Do NOT delete slots
    """
    
    @abstractmethod
    def required_slots(self):
        """
        Return list of required slot keys for this domain.
        
        Base slots (task_type, delivery_type, items) handled by orchestrator.
        This returns ADDITIONAL domain-specific slots.
        
        Example:
        return ["size", "color"]
        
        Returns:
            list of slot keys
        """
        pass
    
    @abstractmethod
    def optional_slots(self):
        """
        Return list of optional slot keys for this domain.
        
        Returns:
            list of slot keys
        """
        pass
    
    @abstractmethod
    def validate(self, slots):
        """
        Validate slots for this domain.
        
        🔒 RULES:
        - Do NOT mutate slots
        - Do NOT trigger transitions
        - Do NOT delete anything
        - Return validation result only
        
        Args:
            slots: Current slot state
            
        Returns:
            (is_valid: bool, error_message: str or None)
        """
        pass
    
    @abstractmethod
    def prepare_execution(self, slots):
        """
        Prepare execution payload from validated slots.
        
        🔒 RULES:
        - Do NOT execute anything
        - Do NOT mutate slots
        - Do NOT trigger transitions
        - Return structured payload only
        
        Args:
            slots: Current slot state (guaranteed valid)
            
        Returns:
            execution_payload (dict)
        """
        pass

    @abstractmethod
    def merge_slots(self, current_slots: dict, new_entities: dict) -> dict:
        """
        Merge new entities into current slots.
        
        🔒 RULES:
        - Domain owns slot vocabulary and structure
        - Domain owns structural validation
        - Raise ValueError on invalid entity structure
        - Return full updated slot dict (not diff)
        - Do NOT mutate current_slots in place
        - Do NOT trigger transitions
        - Do NOT call context_repository
        
        Args:
            current_slots: Current slot state from context
            new_entities: New entities from NLU
            
        Returns:
            Full updated slots dict
            
        Raises:
            ValueError: If entity structure is invalid
        """
        pass