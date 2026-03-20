"""
scripts/seed_memory.py
Phase 15 — Seed synthetic memory for test_user
"""
import sys, os
sys.path.insert(0, os.getcwd())

from app.bootstrap import create_orchestrator, get_memory_retriever
from app.core.memory.memory_repository import memory_repository
from app.core.identity.user_identity import UserIdentity

create_orchestrator()

USER_ID = "test_user"

# Preferences
memory_repository.save_preference(USER_ID, "dietary",           "preference", "vegetarian")
memory_repository.save_preference(USER_ID, "cuisine",           "preference", "indian, italian")
memory_repository.save_preference(USER_ID, "price_sensitivity", "preference", "medium")

# Behaviors
memory_repository.save_behavior(USER_ID, "shop_visit", {"shop_id": "Shiv Shakti Pizza"})
memory_repository.save_behavior(USER_ID, "shop_visit", {"shop_id": "Shiv Shakti Pizza"})
memory_repository.save_behavior(USER_ID, "shop_visit", {"shop_id": "Shiv Shakti Pizza"})
memory_repository.save_behavior(USER_ID, "shop_visit", {"shop_id": "Shiv Shakti Pizza"})
memory_repository.save_behavior(USER_ID, "shop_visit", {"shop_id": "Shiv Shakti Pizza"})
memory_repository.save_behavior(USER_ID, "shop_visit", {"shop_id": "Pizza Corner"})
memory_repository.save_behavior(USER_ID, "shop_visit", {"shop_id": "Pizza Corner"})

# Orders
memory_repository.save_order(
    USER_ID, "order_001", "Shiv Shakti Pizza",
    [{"name": "Paneer Pizza", "qty": 2}], 450.0
)
memory_repository.save_order(
    USER_ID, "order_002", "Shiv Shakti Pizza",
    [{"name": "Masala Garlic Bread", "qty": 1}], 120.0
)
memory_repository.save_order(
    USER_ID, "order_003", "Pizza Corner",
    [{"name": "Margherita", "qty": 1}], 280.0
)

# Verify retrieval
identity = UserIdentity(tenant_id="default", user_id=USER_ID)
retriever = get_memory_retriever()
result = retriever.retrieve(identity, "pizza")

print("=== Memory Seed Verification ===")
print(f"Preferences : {len(result['preferences'])} records")
print(f"Recent orders: {len(result['recent_orders'])} records")
print(f"Behaviors   : {len(result['behaviors'])} records")
print(f"Semantic    : {len(result['semantic'])} records")
print(f"Session     : {result['session']}")
print("================================")
print("Seed complete.")