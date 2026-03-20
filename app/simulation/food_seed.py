"""
Food Simulation Seed — 10 Shops with Realistic Pricing

10 shops × 5 categories.
Deterministic pricing (shop-specific).
Clean signal for ranking validation.

Categories:
1. Cheap & Slow (2) — ₹160-180, rating 3.5-3.8, distance 4.5-5.0km
2. Expensive & Fast (2) — ₹380-420, rating 4.5-4.7, distance 0.8-1.2km
3. Balanced Mid-Tier (2) — ₹260-280, rating 4.0-4.2, distance 2.5-3.0km
4. High Rating but Far (2) — ₹330-350, rating 4.8-4.9, distance 6.5-7.0km
5. Low Rating / Risky (2) — ₹190-200, rating 2.8-3.0, distance 4.8-5.5km
"""

from types import MappingProxyType
from app.core.catalog.shop_registry import InMemoryShopRegistry


def create_food_simulation_registry():
    """
    Create minimal food registry with 10 deterministic shops.
    
    Returns:
        InMemoryShopRegistry with 10 shops (no pricing yet)
    """
    
    registry = InMemoryShopRegistry()
    
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 1️⃣ CHEAP & SLOW (2 shops)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    registry.register_shop(
        shop_id="shop_cheap_slow_01",
        shop_name="Budget Bites",
        domain="food",
        location="Sector 70, Noida",
        rating=3.8,
        products=MappingProxyType({
            "prod_pizza": "Budget Pizza",
            "prod_burger": "Simple Burger",
        }),
        distance_km=5.0
    )
    
    registry.register_shop(
        shop_id="shop_cheap_slow_02",
        shop_name="Economy Eats",
        domain="food",
        location="Sector 75, Noida",
        rating=3.5,
        products=MappingProxyType({
            "prod_pizza": "Economy Pizza",
            "prod_burger": "Classic Burger",
        }),
        distance_km=4.5
    )
    
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 2️⃣ EXPENSIVE & FAST (2 shops)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    registry.register_shop(
        shop_id="shop_expensive_fast_01",
        shop_name="Express Premium",
        domain="food",
        location="Sector 62, Noida",
        rating=4.7,
        products=MappingProxyType({
            "prod_pizza": "Gourmet Pizza",
            "prod_burger": "Wagyu Burger",
        }),
        distance_km=0.8
    )
    
    registry.register_shop(
        shop_id="shop_expensive_fast_02",
        shop_name="Quick Luxury",
        domain="food",
        location="Sector 63, Noida",
        rating=4.5,
        products=MappingProxyType({
            "prod_pizza": "Artisan Pizza",
            "prod_burger": "Premium Burger",
        }),
        distance_km=1.2
    )
    
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 3️⃣ BALANCED MID-TIER (2 shops)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    registry.register_shop(
        shop_id="shop_balanced_01",
        shop_name="Perfect Balance",
        domain="food",
        location="Sector 64, Noida",
        rating=4.2,
        products=MappingProxyType({
            "prod_pizza": "Classic Pizza",
            "prod_burger": "Tasty Burger",
        }),
        distance_km=2.5
    )
    
    registry.register_shop(
        shop_id="shop_balanced_02",
        shop_name="Reliable Kitchen",
        domain="food",
        location="Sector 65, Noida",
        rating=4.0,
        products=MappingProxyType({
            "prod_pizza": "Standard Pizza",
            "prod_burger": "Good Burger",
        }),
        distance_km=3.0
    )
    
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 4️⃣ HIGH RATING BUT FAR (2 shops)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    registry.register_shop(
        shop_id="shop_high_rating_far_01",
        shop_name="Legendary Palace",
        domain="food",
        location="Sector 50, Noida",
        rating=4.9,
        products=MappingProxyType({
            "prod_pizza": "Famous Pizza",
            "prod_burger": "Legend Burger",
        }),
        distance_km=7.0
    )
    
    registry.register_shop(
        shop_id="shop_high_rating_far_02",
        shop_name="Iconic Diner",
        domain="food",
        location="Sector 45, Noida",
        rating=4.8,
        products=MappingProxyType({
            "prod_pizza": "Signature Pizza",
            "prod_burger": "Icon Burger",
        }),
        distance_km=6.5
    )
    
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 5️⃣ LOW RATING / RISKY (2 shops)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    registry.register_shop(
        shop_id="shop_risky_01",
        shop_name="Questionable Kitchen",
        domain="food",
        location="Sector 80, Noida",
        rating=2.8,
        products=MappingProxyType({
            "prod_pizza": "Risky Pizza",
            "prod_burger": "Basic Burger",
        }),
        distance_km=5.5
    )
    
    registry.register_shop(
        shop_id="shop_risky_02",
        shop_name="Unpredictable Eats",
        domain="food",
        location="Sector 85, Noida",
        rating=3.0,
        products=MappingProxyType({
            "prod_pizza": "Uncertain Pizza",
            "prod_burger": "Dodgy Burger",
        }),
        distance_km=4.8
    )
    
    return registry


def get_food_simulation_price_map():
    """
    Get shop-specific pricing for simulation.
    
    Structure: (shop_id, product_id) → price
    
    Returns:
        Dict with realistic price spread per category
    """
    
    return {
        # CHEAP & SLOW
        ("shop_cheap_slow_01", "prod_pizza"): 180.0,
        ("shop_cheap_slow_01", "prod_burger"): 120.0,
        ("shop_cheap_slow_02", "prod_pizza"): 160.0,
        ("shop_cheap_slow_02", "prod_burger"): 110.0,
        
        # EXPENSIVE & FAST
        ("shop_expensive_fast_01", "prod_pizza"): 420.0,
        ("shop_expensive_fast_01", "prod_burger"): 350.0,
        ("shop_expensive_fast_02", "prod_pizza"): 380.0,
        ("shop_expensive_fast_02", "prod_burger"): 320.0,
        
        # BALANCED
        ("shop_balanced_01", "prod_pizza"): 280.0,
        ("shop_balanced_01", "prod_burger"): 200.0,
        ("shop_balanced_02", "prod_pizza"): 260.0,
        ("shop_balanced_02", "prod_burger"): 190.0,
        
        # HIGH RATING / FAR
        ("shop_high_rating_far_01", "prod_pizza"): 350.0,
        ("shop_high_rating_far_01", "prod_burger"): 280.0,
        ("shop_high_rating_far_02", "prod_pizza"): 330.0,
        ("shop_high_rating_far_02", "prod_burger"): 260.0,
        
        # LOW RATING / RISKY
        ("shop_risky_01", "prod_pizza"): 200.0,
        ("shop_risky_01", "prod_burger"): 130.0,
        ("shop_risky_02", "prod_pizza"): 190.0,
        ("shop_risky_02", "prod_burger"): 125.0,
    }


def print_food_seed_summary():
    """Print shop distribution and pricing summary."""
    
    registry = create_food_simulation_registry()
    price_map = get_food_simulation_price_map()
    
    print("\n" + "="*90)
    print("FOOD SIMULATION SEED — 10 SHOPS WITH REALISTIC PRICING")
    print("="*90 + "\n")
    
    shops_data = {
        "shop_cheap_slow_01": ("Cheap & Slow", 3.8, 5.0),
        "shop_cheap_slow_02": ("Cheap & Slow", 3.5, 4.5),
        "shop_expensive_fast_01": ("Expensive & Fast", 4.7, 0.8),
        "shop_expensive_fast_02": ("Expensive & Fast", 4.5, 1.2),
        "shop_balanced_01": ("Balanced", 4.2, 2.5),
        "shop_balanced_02": ("Balanced", 4.0, 3.0),
        "shop_high_rating_far_01": ("High Rating / Far", 4.9, 7.0),
        "shop_high_rating_far_02": ("High Rating / Far", 4.8, 6.5),
        "shop_risky_01": ("Low Rating", 2.8, 5.5),
        "shop_risky_02": ("Low Rating", 3.0, 4.8),
    }
    
    print(f"{'Shop ID':<30} {'Category':<20} {'Pizza Price':>12} {'Rating':>8} {'Distance':>10}")
    print("-" * 90)
    
    for shop_id, (category, rating, distance) in shops_data.items():
        pizza_price = price_map.get((shop_id, "prod_pizza"), "N/A")
        price_str = f"₹{pizza_price:.0f}" if isinstance(pizza_price, float) else str(pizza_price)
        print(f"{shop_id:<30} {category:<20} {price_str:>12} {rating:>8.1f} {distance:>10.1f}km")
    
    print("\n" + "="*90)
    print("CATEGORY ANALYSIS")
    print("="*90 + "\n")
    
    categories = {
        "Cheap & Slow": ["shop_cheap_slow_01", "shop_cheap_slow_02"],
        "Expensive & Fast": ["shop_expensive_fast_01", "shop_expensive_fast_02"],
        "Balanced": ["shop_balanced_01", "shop_balanced_02"],
        "High Rating / Far": ["shop_high_rating_far_01", "shop_high_rating_far_02"],
        "Low Rating": ["shop_risky_01", "shop_risky_02"],
    }
    
    for category, shop_ids in categories.items():
        prices = [price_map.get((sid, "prod_pizza"), 200.0) for sid in shop_ids]
        ratings = [shops_data[sid][1] for sid in shop_ids]
        distances = [shops_data[sid][2] for sid in shop_ids]
        
        print(f"{category}:")
        print(f"  Shops: {len(shop_ids)}")
        print(f"  Price Range: ₹{min(prices):.0f} - ₹{max(prices):.0f} (avg: ₹{sum(prices)/len(prices):.0f})")
        print(f"  Rating Range: {min(ratings):.1f} - {max(ratings):.1f} (avg: {sum(ratings)/len(ratings):.1f})")
        print(f"  Distance Range: {min(distances):.1f} - {max(distances):.1f}km (avg: {sum(distances)/len(distances):.1f}km)")
        print()


if __name__ == "__main__":
    print_food_seed_summary()