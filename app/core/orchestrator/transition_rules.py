class TransitionRules:
    """
    Validates state + phase transitions.
    Tuple-based: (current_state, current_phase) → [list of allowed next tuples]
    """
    
    # Define allowed phases per state
    PHASE_SEQUENCE = {
        "ACTIVE_TASK": ["INIT", "COLLECTING_SLOT"],
        "FAILURE": ["VALIDATION_FAILURE", "REAL_WORLD_FAILURE"]
    }
    
    # Define allowed transitions as lists (multiple paths allowed)
    ALLOWED_TRANSITIONS = {
        ("IDLE", None): [
            ("ACTIVE_TASK", "INIT"),
            ("LISTEN_MODE", None),
            ("FAILURE", "VALIDATION_FAILURE"),
            ("FAILURE", "REAL_WORLD_FAILURE"),
            ("SELECTING_SHOP", None)  # Phase 7
        ],
        ("LISTEN_MODE", None): [
            ("IDLE", None)
        ],
        ("SELECTING_SHOP", None): [
            ("WAITING_CONFIRMATION", None),
            ("IDLE", None)
        ],
        ("ACTIVE_TASK", "INIT"): [
            ("ACTIVE_TASK", "COLLECTING_SLOT"),
            ("IDLE", None)
        ],
        ("ACTIVE_TASK", "COLLECTING_SLOT"): [
            ("WAITING_CONFIRMATION", None),
            ("FAILURE", "VALIDATION_FAILURE"),
            ("IDLE", None)
        ],
        ("WAITING_CONFIRMATION", None): [
            ("EXECUTING", None),
            ("ACTIVE_TASK", "COLLECTING_SLOT"),
            ("IDLE", None)
        ],
        ("EXECUTING", None): [
            ("IDLE", None),
            ("FAILURE", "REAL_WORLD_FAILURE"),
            ("ACTIVE_TASK", "WAITING_CONFIRMATION"),
        ],
        # FAILURE states
        ("FAILURE", "VALIDATION_FAILURE"): [
            ("ACTIVE_TASK", "COLLECTING_SLOT"),  # Retry after validation failure
            ("IDLE", None)  # Give up
        ],
        ("FAILURE", "REAL_WORLD_FAILURE"): [
            ("WAITING_CONFIRMATION", None),  # Retry execution from confirmation (for Option 6B)
            ("IDLE", None)  # Give up on real-world failure
        ],
    }
    
    @staticmethod
    def is_valid_transition(current_state, current_phase, next_state, next_phase):
        """
        Check if (state, phase) transition is allowed.
        
        Args:
            current_state: Current state
            current_phase: Current phase
            next_state: Requested next state
            next_phase: Requested next phase
            
        Returns:
            True if allowed, False if not
        """
        # Create tuples
        current_tuple = (current_state, current_phase)
        next_tuple = (next_state, next_phase)
        
        # Check if current tuple exists in allowed transitions
        if current_tuple not in TransitionRules.ALLOWED_TRANSITIONS:
            return False
        
        # Get list of allowed next tuples
        allowed_next_list = TransitionRules.ALLOWED_TRANSITIONS[current_tuple]
        
        # Check if requested next_tuple exists in the allowed list
        return next_tuple in allowed_next_list
    
    @staticmethod
    def get_allowed_transitions(current_state, current_phase):
        """Get list of allowed next (state, phase) tuples from current (state, phase)."""
        current_tuple = (current_state, current_phase)
        return TransitionRules.ALLOWED_TRANSITIONS.get(current_tuple, [])


# Create instance
transition_rules = TransitionRules()