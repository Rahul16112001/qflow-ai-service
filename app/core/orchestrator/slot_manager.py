class SlotManager:
    """
    Validates STRUCTURAL completeness only.
    
    🔒 LAYER 3 RULE:
    - SlotManager = structure only
    - Domain = validation only
    
    This method checks:
    1. Slots initialized
    2. Domain is set
    3. Required slot keys exist
    4. Values are non-None (or non-empty for lists)
    
    Does NOT check:
    - Quantity > 0 (domain validates)
    - Delivery type is valid (domain validates)
    - Domain-specific rules (domain validates)
    """
    
    @staticmethod
    def validate_items_structure(items):
        """
        Validate items structure strictly.
        
        🔒 LAYER 5 RULE:
        - Each item must have: name (str), quantity (int > 0)
        - No duplicates
        - Max 20 items
        
        Used for early validation before slot_complete check.
        
        Args:
            items: List of item dicts
            
        Returns:
            (is_valid: bool, error: str or None)
        """
        if not isinstance(items, list):
            return False, "Items must be a list"
        
        if len(items) == 0:
            return False, "Items list is empty"
        
        if len(items) > 20:
            return False, f"Maximum 20 items allowed, got {len(items)}"
        
        # Check structure and duplicates
        seen_names = set()
        
        for idx, item in enumerate(items):
            # Must be dict
            if not isinstance(item, dict):
                return False, f"Item {idx} must be dict, got {type(item)}"
            
            # Must have name (str)
            name = item.get("name")
            if not isinstance(name, str):
                return False, f"Item {idx} name must be string, got {type(name)}"
            
            if not name.strip():
                return False, f"Item {idx} name cannot be empty"
            
            # Check for duplicates (case-insensitive)
            name_lower = name.lower()
            if name_lower in seen_names:
                return False, f"Duplicate item: '{name}'"
            
            seen_names.add(name_lower)
            
            # Must have quantity (int > 0)
            quantity = item.get("quantity")
            if not isinstance(quantity, int):
                return False, f"Item '{name}' quantity must be integer, got {type(quantity)}"
            
            if quantity <= 0:
                return False, f"Item '{name}' quantity must be > 0, got {quantity}"
        
        return True, None
    
    @staticmethod
    def is_slots_complete(slots, domain):
            """
            Structural completeness only.

            Returns:
                (True, None)
                (False, "incomplete:...")
                (False, "invalid:...")
            """

            if slots is None:
                return False, "incomplete:Slots not initialized"

            if not slots.get("domain"):
                return False, "incomplete:Domain not set"

            # 🔒 BASE STRUCTURE
            base_required = ["task_type", "items", "delivery_type"]

            for key in base_required:
                value = slots.get(key)
                if value is None or value == [] or value == "":
                    return False, f"incomplete:Required slot '{key}' is missing"

            # 🔒 ITEM STRUCTURE VALIDATION
            items = slots.get("items", [])
            is_valid, error = SlotManager.validate_items_structure(items)
            if not is_valid:
                return False, f"invalid:{error}"

            # 🔒 DOMAIN REQUIRED SLOTS (but ONLY check existence, NOT failure)
            if domain:
                for key in domain.required_slots():
                    value = slots.get(key)
                    if value is None or value == "" or value == []:
                        return False, f"incomplete:Required slot '{key}' is missing"

            return True, None

    @staticmethod
    def get_slot_status(slots):
                """Get human-readable status of slots."""
                if slots is None:
                    return "No slots initialized"
                
                status = {
                    "domain": "✓" if slots.get("domain") else "✗",
                    "task_type": "✓" if slots.get("task_type") else "✗",
                    "items": f"{len(slots.get('items', []))} item(s)",
                    "delivery_type": "✓" if slots.get("delivery_type") else "✗"
                }
                return status

    @staticmethod
    def get_missing_required_slots(slots, domain) -> list:
        """
        Return list of missing required slot names.
        Structured — never parse error strings.
        domain must be a domain object (not a string).
        """
        missing = []
        if not slots:
            return ["slots_not_initialized"]

        base_required = ["task_type", "items", "delivery_type"]
        for key in base_required:
            value = slots.get(key)
            if value in (None, "", []):
                missing.append(key)

        if domain:
            for key in domain.required_slots():
                value = slots.get(key)
                if value in (None, "", []):
                    if key not in missing:
                        missing.append(key)

        return missing
        # Create instance
slot_manager = SlotManager()