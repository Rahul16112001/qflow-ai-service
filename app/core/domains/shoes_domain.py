from app.core.domains.domain_base import BaseDomain


class ShoesDomain(BaseDomain):
    """
    Shoe ordering domain.
    
    Required slots: items, delivery_type, size
    Optional slots: None
    """
    # NEW: Domain owns its vocabulary for NLU detection
    vocabulary = [
        "nike", "shoes", "adidas", "sneakers", "boot", "footwear",
        "shoe", "sandal", "heel", "running", "sport", "trainer",
        "puma", "reebok", "converse"
    ]
    
    def required_slots(self):
        """
        Shoes domain requires items, delivery_type, and size.
        
        'size' is domain-specific.
        """
        return ["items", "delivery_type", "size"]
    
    def optional_slots(self):
        """Shoes domain has no optional slots."""
        return []
    
    def validate(self, slots):
        """
        Validate shoe order slots.
        
        Rules:
        1. items not empty
        2. each item has quantity > 0
        3. delivery_type in ["delivery", "pickup"]
        4. size is set (e.g., "S", "M", "L", "XL")
        
        Returns:
            (is_valid, error_message)
        """
        
        if slots is None:
            return False, "Slots not initialized"
        
        # Check items exist and not empty
        items = slots.get("items", [])
        if not items:
            return False, "No items in order"
        
        # Check each item has valid quantity
        for item in items:
            name = item.get("name")
            quantity = item.get("quantity")
            
            if not name:
                return False, f"Item name missing"
            
            if quantity is None or quantity <= 0:
                return False, f"Item '{name}' must have quantity > 0"
        
        # Check delivery_type
        delivery_type = slots.get("delivery_type")
        if delivery_type not in ["delivery", "pickup"]:
            return False, f"Invalid delivery_type: {delivery_type}. Must be 'delivery' or 'pickup'"
        
        # Check size (domain-specific)
        size = slots.get("size")
        valid_sizes = ["XS", "S", "M", "L", "XL", "XXL"]
        if not size or size not in valid_sizes:
            return False, f"Size must be one of {valid_sizes}, got {size}"
        
        return True, None
    
    def prepare_execution(self, slots):
        """
        Prepare shoe order execution payload.
        
        Returns:
            {
                "domain": "shoes",
                "payload": {
                    "items": [...],
                    "delivery_type": "delivery",
                    "size": "M"
                }
            }
        """
        
        items = slots.get("items", [])
        delivery_type = slots.get("delivery_type")
        size = slots.get("size")
        
        payload = {
            "domain": "shoes",
            "payload": {
                "items": items,
                "delivery_type": delivery_type,
                "size": size,
                "order_type": "SHOES"
            }
        }
        
        return payload
    
    def merge_slots(self, current_slots: dict, new_entities: dict) -> dict:
        import copy
        from app.core.domains.validators import validate_items_structure

        updated = copy.deepcopy(current_slots)

        task_type = new_entities.get("task_type")
        items = new_entities.get("items", [])
        delivery_type = new_entities.get("delivery_type")

        if task_type:
            updated["task_type"] = task_type

        if items:
            # Pre-validate delta — preserve semantic equivalence with original behavior
            is_valid, error = validate_items_structure(items)
            if not is_valid:
                raise ValueError(error)
            existing_items = updated.get("items", [])
            for new_item in items:
                existing = next(
                    (i for i in existing_items if i["name"] == new_item["name"]),
                    None
                )
                if existing:
                    if new_item.get("quantity") is not None:
                        existing["quantity"] = new_item["quantity"]
                else:
                    existing_items.append({
                        "name": new_item["name"],
                        "quantity": new_item.get("quantity")
                    })
            updated["items"] = existing_items
            is_valid, error = validate_items_structure(updated["items"])
            if not is_valid:
                raise ValueError(error)

        if delivery_type:
            updated["delivery_type"] = delivery_type

        for key, value in new_entities.items():
            if key not in ["task_type", "items", "delivery_type", "domain"]:
                updated[key] = value

        return updated