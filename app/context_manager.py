class OrchestratorContextManager:
    """
    Manages conversation state + slot memory for each user.
    Simple in-memory storage.
    """
    
    def __init__(self):
        # Dictionary to store user contexts
        # Key: user_id, Value: {state, phase, slots, data}
        self.contexts = {}
    
    def get_context(self, user_id):
        """Get context for a user. Create if doesn't exist."""
        if user_id not in self.contexts:
            self.contexts[user_id] = {
                "state": "IDLE",
                "phase": None,
                "slots": None,
                "data": {},
                "execution_mode": "SINGLE_DOMAIN",  # 🆕 STEP 3
                "execution_status": None,  # 🆕 LAYER 4
                "execution_result": None  # 🆕 LAYER 4
            }
        return self.contexts[user_id]
    
    def update_state(self, user_id, state, phase=None):
        """Update user state and phase."""
        context = self.get_context(user_id)
        context["state"] = state
        context["phase"] = phase
        return context
    
    def initialize_slots(self, user_id):
        """Initialize empty slot container."""
        context = self.get_context(user_id)
        context["slots"] = {
            "task_type": None,
            "items": [],
            "delivery_type": None
        }
        return context["slots"]
    
    def update_slot(self, user_id, slot_key, slot_value):
        """
        Update a specific slot.
        
        For items: slot_value = {"name": str, "quantity": int or None}
        
        🔒 STRUCTURE GUARD: Ensures proper item structure
        - If item exists → update quantity
        - If item doesn't exist → append new item
        """
        context = self.get_context(user_id)
        
        # Ensure slots exist
        if context["slots"] is None:
            self.initialize_slots(user_id)
        
        slots = context["slots"]
        
        if slot_key == "items":
            # 🔒 GUARD: Ensure proper item structure
            assert isinstance(slot_value, dict), "Item must be dict"
            assert isinstance(slot_value.get("name"), str), "Item name must be string"
            
            # Check if item already exists
            existing_item = None
            for item in slots["items"]:
                if item["name"] == slot_value["name"]:
                    existing_item = item
                    break
            
            if existing_item:
                # Update existing item's quantity if provided
                if slot_value.get("quantity") is not None:
                    existing_item["quantity"] = slot_value["quantity"]
            else:
                # Append new item
                slots["items"].append(slot_value)
        
        elif slot_key == "task_type":
            slots["task_type"] = slot_value
        
        elif slot_key == "delivery_type":
            slots["delivery_type"] = slot_value
        
        return slots
    
    def update_quantity_last_item(self, user_id, quantity):
        """
        Attach quantity to most recent item without quantity.
        Sequential matching.
        """
        context = self.get_context(user_id)
        
        if context["slots"] is None or len(context["slots"]["items"]) == 0:
            return False
        
        # Find last item without quantity
        for item in reversed(context["slots"]["items"]):
            if item["quantity"] is None:
                item["quantity"] = quantity
                return True
        
        return False
    def set_execution_mode(self, user_id, mode):
        """
        Set execution mode (SINGLE_DOMAIN or MULTI_DOMAIN).
        
        🔒 LAYER 5 RULE:
        - Stored in context, not slots
        - Set at confirmation time
        - Used for routing decisions
        
        Args:
            user_id: User identifier
            mode: "SINGLE_DOMAIN" or "MULTI_DOMAIN"
        """
        context = self.get_context(user_id)
        context["execution_mode"] = mode
    
    def get_execution_mode(self, user_id):
        """
        Get execution mode for user.
        
        Args:
            user_id: User identifier
            
        Returns:
            "SINGLE_DOMAIN" (default) or "MULTI_DOMAIN"
        """
        context = self.get_context(user_id)
        return context.get("execution_mode", "SINGLE_DOMAIN")
    
    def set_execution_status(self, user_id, status):
        """
        Set execution status (Layer 4).
        
        🔒 GUARD: Only allowed when state == EXECUTING
        
        Args:
            user_id: User identifier
            status: ExecutionStatus enum value
        """
        context = self.get_context(user_id)
        
        # Guard: only during EXECUTING
        if context["state"] != "EXECUTING":
            raise ValueError(f"Can only set execution_status during EXECUTING, not {context['state']}")
        
        context["execution_status"] = status
    
    def get_execution_status(self, user_id):
        """
        Get execution status.
        
        Args:
            user_id: User identifier
            
        Returns:
            ExecutionStatus or None
        """
        context = self.get_context(user_id)
        return context.get("execution_status")
    
    def clear_execution_context(self, user_id):
        """
        Clear execution-specific context (status + result).
        
        Used after execution completes (success or failure).
        Keeps state + slots + mode.
        
        Args:
            user_id: User identifier
        """
        context = self.get_context(user_id)
        context["execution_status"] = None
        context["execution_result"] = None
    
    def get_slots(self, user_id):
        """Get current slot state."""
        context = self.get_context(user_id)
        return context["slots"]
    
    def clear_slots(self, user_id):
        """Clear all slots (used when cancelling or completing)."""
        context = self.get_context(user_id)
        context["slots"] = None
        return context
    
    def clear_context(self, user_id):
        """Clear entire user context (reset to IDLE)."""
        if user_id in self.contexts:
            self.contexts[user_id] = {
                "state": "IDLE",
                "phase": None,
                "slots": None,
                "data": {},
                "execution_mode": "SINGLE_DOMAIN",
                "execution_status": None,
                "execution_result": None
            }


# Create single instance to use everywhere
orchestrator_context = OrchestratorContextManager()