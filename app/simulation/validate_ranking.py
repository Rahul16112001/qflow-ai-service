"""
Validate Ranking — Deterministic Test

Single ranking run with clean signal.
Demonstrates price spread actually affects ranking.
No randomness. Deterministic output.

Test cases:
1. Default persona (balanced weighting)
2. Price-sensitive persona
3. Speed-sensitive persona
4. Quality-sensitive persona
"""

import sys

from app.simulation.catalog_service_sim import SimulationCatalogService
from app.simulation.food_seed import create_food_simulation_registry, get_food_simulation_price_map
from app.core.decision.scoring_policy import ScoringPolicy
from app.core.decision.ranking_engine import RankingEngine
from app.core.decision.models import UserPreferenceProfile


def validate_ranking():
    """Run deterministic ranking validation."""
    
    print("\n" + "="*90)
    print("RANKING VALIDATION — DETERMINISTIC TEST")
    print("="*90 + "\n")
    
    # Create registry and catalog with pricing
    registry = create_food_simulation_registry()
    price_map = get_food_simulation_price_map()
    catalog = SimulationCatalogService(registry, price_map)
    
    # Seal registry (production discipline)
    registry.seal()
    
    # Create ranking engine
    policy = ScoringPolicy()
    engine = RankingEngine(policy)
    
    # Get candidates
    candidates = catalog.get_candidates("food", "pizza")
    print(f"✅ Fetched {len(candidates)} candidates for 'pizza'\n")
    
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # TEST 1: DEFAULT (NO PREFERENCE)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    print("-" * 90)
    print("TEST 1: DEFAULT RANKING (Balanced Weighting)")
    print("-" * 90 + "\n")
    
    ranked_default = engine.rank(candidates)
    print(f"{'Rank':<6} {'Shop ID':<30} {'Price':>10} {'Rating':>10} {'Distance':>10}")
    print("-" * 90)
    
    for rank, candidate in enumerate(ranked_default, 1):
        print(f"{rank:<6} {candidate.shop_id:<30} ₹{candidate.price:>8.0f} "
              f"{candidate.rating:>10.1f} {candidate.distance_km:>10.1f}km")
    
    print()
    
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # TEST 2: PRICE SENSITIVE
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    print("-" * 90)
    print("TEST 2: PRICE SENSITIVE")
    print("-" * 90 + "\n")
    
    profile_price = UserPreferenceProfile(price_sensitive=True)
    w_price, w_distance, w_rating, w_delivery = policy.adjust_weights(profile_price)
    print(f"DEBUG: Adjusted weights → price={w_price:.3f}, distance={w_distance:.3f}, rating={w_rating:.3f}, delivery={w_delivery:.3f}\n")
    
    ranked_price = engine.rank(candidates, profile_price)
    print(f"{'Rank':<6} {'Shop ID':<30} {'Price':>10} {'Rating':>10} {'Distance':>10}")
    print("-" * 90)
    
    for rank, candidate in enumerate(ranked_price, 1):
        print(f"{rank:<6} {candidate.shop_id:<30} ₹{candidate.price:>8.0f} "
              f"{candidate.rating:>10.1f} {candidate.distance_km:>10.1f}km")
    
    print()
    
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # TEST 3: SPEED SENSITIVE (FAST DELIVERY)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    print("-" * 90)
    print("TEST 3: SPEED SENSITIVE (Fast Delivery)")
    print("-" * 90 + "\n")
    
    profile_speed = UserPreferenceProfile(prefers_fast_delivery=True)
    ranked_speed = engine.rank(candidates, profile_speed)
    print(f"{'Rank':<6} {'Shop ID':<30} {'Price':>10} {'Rating':>10} {'Distance':>10}")
    print("-" * 90)
    
    for rank, candidate in enumerate(ranked_speed, 1):
        print(f"{rank:<6} {candidate.shop_id:<30} ₹{candidate.price:>8.0f} "
              f"{candidate.rating:>10.1f} {candidate.distance_km:>10.1f}km")
    
    print()
    
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # TEST 4: QUALITY SENSITIVE (HIGH RATING)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    print("-" * 90)
    print("TEST 4: QUALITY SENSITIVE (High Rating)")
    print("-" * 90 + "\n")
    
    profile_quality = UserPreferenceProfile(prefers_high_rating=True)
    ranked_quality = engine.rank(candidates, profile_quality)
    print(f"{'Rank':<6} {'Shop ID':<30} {'Price':>10} {'Rating':>10} {'Distance':>10}")
    print("-" * 90)
    
    for rank, candidate in enumerate(ranked_quality, 1):
        print(f"{rank:<6} {candidate.shop_id:<30} ₹{candidate.price:>8.0f} "
              f"{candidate.rating:>10.1f} {candidate.distance_km:>10.1f}km")
    
    print()
    
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # VALIDATION CHECKS
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    
    print("="*90)
    print("VALIDATION CHECKS")
    print("="*90 + "\n")
    
    # Check 1: Price sensitive prefers cheap
    price_sensitive_top = ranked_price[0].shop_id
    assert price_sensitive_top in ["shop_cheap_slow_01", "shop_cheap_slow_02"], \
        f"Price sensitive should prefer cheap shops, got {price_sensitive_top}"
    print(f"✅ Check 1: Price-sensitive prefers {price_sensitive_top} (cheap)")
    
    # Check 2: Speed sensitive prefers close
    speed_sensitive_top = ranked_speed[0].shop_id
    assert speed_sensitive_top in ["shop_expensive_fast_01", "shop_expensive_fast_02"], \
        f"Speed sensitive should prefer fast shops, got {speed_sensitive_top}"
    print(f"✅ Check 2: Speed-sensitive prefers {speed_sensitive_top} (fast)")
    
    # Check 3: Quality sensitive should have high-rating shops in top 3
    top_3_quality = [ranked_quality[i].shop_id for i in range(min(3, len(ranked_quality)))]
    high_rating_shops = ["shop_high_rating_far_01", "shop_high_rating_far_02", "shop_expensive_fast_01", "shop_expensive_fast_02"]
    has_high_rating = any(shop in high_rating_shops for shop in top_3_quality)
    assert has_high_rating, \
        f"Quality sensitive should have high-rating shops in top 3, got {top_3_quality}"
    print(f"✅ Check 3: Quality-sensitive top 3 includes high-rating shops {top_3_quality}")
    
    # Check 4: Ranking is deterministic
    ranked_again = engine.rank(candidates, profile_price)
    assert [c.shop_id for c in ranked_price] == [c.shop_id for c in ranked_again], \
        "Ranking should be deterministic"
    print(f"✅ Check 4: Ranking is deterministic (same output on re-rank)")
    
    print()
    print("="*90)
    print("✅ ALL VALIDATION CHECKS PASSED")
    print("="*90 + "\n")
    
    return {
        "default": ranked_default,
        "price_sensitive": ranked_price,
        "speed_sensitive": ranked_speed,
        "quality_sensitive": ranked_quality,
    }


if __name__ == "__main__":
    results = validate_ranking()