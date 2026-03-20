def validate_items_structure(items):
    if not isinstance(items, list):
        return False, "Items must be a list"
    if len(items) == 0:
        return False, "Items list is empty"
    if len(items) > 20:
        return False, f"Maximum 20 items allowed, got {len(items)}"
    
    seen_names = set()
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            return False, f"Item {idx} must be dict, got {type(item)}"
        name = item.get("name")
        if not isinstance(name, str):
            return False, f"Item {idx} name must be string, got {type(name)}"
        if not name.strip():
            return False, f"Item {idx} name cannot be empty"
        name_lower = name.lower()
        if name_lower in seen_names:
            return False, f"Duplicate item: '{name}'"
        seen_names.add(name_lower)
        quantity = item.get("quantity")
        if not isinstance(quantity, int):
            return False, f"Item '{name}' quantity must be integer, got {type(quantity)}"
        if quantity <= 0:
            return False, f"Item '{name}' quantity must be > 0, got {quantity}"
    
    return True, None