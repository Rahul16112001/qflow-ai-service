"""
app/core/tools/tool_schemas.py

Phase 12.6 — Tool Schemas

OpenAI function calling schema definitions for all 9 tools.
Pure data — no logic, no imports from system.

Exports:
  TOOL_SCHEMAS    — list of all schema dicts
  TOOL_SCHEMA_MAP — dict keyed by tool name for fast lookup
"""

TOOL_SCHEMAS = [
    {
        "name": "search_shops",
        "description": "Search for shops by query and domain",
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "query": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Search query string"
                },
                "domain": {
                    "type": "string",
                    "enum": ["food"],
                    "default": "food",
                    "description": "Domain to search in"
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "get_shop_details",
        "description": "Get details for a specific shop",
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "shop_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Shop identifier"
                }
            },
            "required": ["shop_id"]
        }
    },
    {
        "name": "search_menu_items",
        "description": "Search menu items in a shop",
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "shop_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Shop identifier"
                },
                "query": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Search query for menu items"
                }
            },
            "required": ["shop_id", "query"]
        }
    },
    {
        "name": "create_order",
        "description": "Create a new order at a shop",
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "shop_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Shop identifier"
                },
                "items": {
                    "type": "array",
                    "description": "List of items to order",
                    "minItems": 1,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "item_id": {
                                "type": "string",
                                "minLength": 1,
                                "description": "Item identifier"
                            },
                            "quantity": {
                                "type": "integer",
                                "description": "Quantity to order",
                                "minimum": 1
                            }
                        },
                        "required": ["item_id", "quantity"]
                    }
                }
            },
            "required": ["shop_id", "items"]
        }
    },
    {
        "name": "add_item_to_order",
        "description": "Add an item to an existing order",
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "execution_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Execution identifier"
                },
                "item_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Item identifier to add"
                },
                "quantity": {
                    "type": "integer",
                    "description": "Quantity to add",
                    "minimum": 1
                }
            },
            "required": ["execution_id", "item_id", "quantity"]
        }
    },
    {
        "name": "remove_item_from_order",
        "description": "Remove an item from an existing order by item name",
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "execution_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Execution identifier"
                },
                "item_name": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Name of item to remove"
                }
            },
            "required": ["execution_id", "item_name"]
        }
    },
    {
        "name": "cancel_order",
        "description": "Cancel an existing order",
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "execution_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Execution identifier"
                },
                "reason": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Reason for cancellation (optional)"
                }
            },
            "required": ["execution_id"]
        }
    },
    {
        "name": "check_order_status",
        "description": "Get current status of an order",
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "execution_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Execution identifier"
                }
            },
            "required": ["execution_id"]
        }
    },
    {
        "name": "get_delivery_eta",
        "description": "Get estimated delivery time for an order",
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "execution_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Execution identifier"
                }
            },
            "required": ["execution_id"]
        }
    },
]

TOOL_SCHEMA_MAP = {schema["name"]: schema for schema in TOOL_SCHEMAS}