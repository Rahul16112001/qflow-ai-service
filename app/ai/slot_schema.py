"""
Slot Schema — Domain vocabulary and slot structure definitions.

FOOD_CATALOG is STATIC for Phase 1-6.
Phase 7 NOTE: When multi-shop discovery is introduced, FOOD_CATALOG must be
replaced with a dynamic fetch from HTTPCatalogAdapter per tenant/shop.
Static catalog is acceptable now because all tenants share one food domain
and slot extractor must remain stateless and network-free.
"""

# ============================================================
# FOOD_CATALOG — Static item vocabulary for slot extraction
#
# ⚠️ PHASE 7 CONCERN: This list is hardcoded.
# When dynamic multi-shop catalog is introduced in Phase 7,
# slot extractor must fetch this list per shop via CatalogService.
# Until then: stateless, fast, network-free extraction is the priority.
# ============================================================
FOOD_CATALOG = [
    "burger", "pizza", "biryani", "chicken", "rice",
    "roti", "naan", "sandwich", "pasta", "fries", "coke"
]

SLOT_SCHEMAS = {
    "food": {
        # items: list of extracted item objects
        # Each item contains:
        #   name: str          — raw name from user input
        #   quantity: int      — how many
        #   price_hint: float  — numeric price from user input ("40 wale" → 40.0) — optional
        #   variant_hint: str  — size signal ("small", "large", "medium") — optional
        "items": list,
        # Note: price_hint and variant_hint are nested inside each item object.
        # They are not top-level slot keys. _validate() passes list items through as-is.
        "invalid_items": list,
        "delivery_type": str,
        "domain": str,
    },
    "shoes": {
        "size": str,
        "color": str,
        "domain": str,
    }
}
GLOBAL_SLOTS = {
    "domain",
    "scheduled_time_text",  # Phase 10 — raw scheduling phrase, e.g. "kal subah 9 baje"
}