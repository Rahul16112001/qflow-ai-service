"""
Layer 10 — Ranking Engine Tests

Tests verify:
- Basic preference-based ranking
- Multiple preferences active
- Tie-breaking determinism
- No mutations
- Edge cases (single, identical)
"""

import pytest

from app.core.catalog.models import ProductCandidate
from app.core.decision.models import UserPreferenceProfile
from app.core.decision.scoring_policy import ScoringPolicy
from app.core.decision.ranking_engine import RankingEngine


class TestBasicRanking:
    """Test basic ranking by single preference."""
    
    @pytest.fixture
    def candidates(self):
        """Create test candidates."""
        return [
            ProductCandidate(
                shop_id="shop_01",
                product_id="prod_01",
                product_name="Pizza 1",
                price=250.0,
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            ),
            ProductCandidate(
                shop_id="shop_02",
                product_id="prod_02",
                product_name="Pizza 2",
                price=300.0,
                rating=4.0,
                distance_km=3.5,
                estimated_delivery_time=35,
                availability=True
            ),
            ProductCandidate(
                shop_id="shop_03",
                product_id="prod_03",
                product_name="Pizza 3",
                price=200.0,
                rating=4.8,
                distance_km=1.5,
                estimated_delivery_time=25,
                availability=True
            ),
        ]
    
    @pytest.fixture
    def engine(self):
        """Create ranking engine."""
        policy = ScoringPolicy()
        return RankingEngine(policy)
    
    def test_001_price_sensitive_ranking(self, engine, candidates):
        """When price_sensitive=True, cheapest should rank first."""
        profile = UserPreferenceProfile(price_sensitive=True)
        
        ranked = engine.rank(candidates, profile)
        
        # shop_03 has price=200.0 (cheapest)
        assert ranked[0].shop_id == "shop_03"
        assert ranked[0].price == 200.0
        
        print("✅ TEST 001: Price-sensitive ranking works")
    
    def test_002_fast_delivery_ranking(self, engine, candidates):
        """When prefers_fast_delivery=True, fastest should rank first."""
        profile = UserPreferenceProfile(prefers_fast_delivery=True)
        
        ranked = engine.rank(candidates, profile)
        
        # shop_03 has delivery_time=25.0 (fastest)
        assert ranked[0].shop_id == "shop_03"
        assert ranked[0].estimated_delivery_time == 25
        
        print("✅ TEST 002: Fast delivery ranking works")
    
    def test_003_high_rating_ranking(self, engine, candidates):
        """When prefers_high_rating=True, highest rated should rank first."""
        profile = UserPreferenceProfile(prefers_high_rating=True)
        
        ranked = engine.rank(candidates, profile)
        
        # shop_03 has rating=4.8 (highest)
        assert ranked[0].shop_id == "shop_03"
        assert ranked[0].rating == 4.8
        
        print("✅ TEST 003: High rating ranking works")
    
    def test_004_no_preference_balanced_ranking(self, engine, candidates):
        """With no preferences, ranking balanced across all metrics."""
        profile = UserPreferenceProfile()  # All False
        
        ranked = engine.rank(candidates, profile)
        
        # shop_03 wins on price, delivery, and rating → should rank first
        assert ranked[0].shop_id == "shop_03"
        
        print("✅ TEST 004: Balanced ranking works")


class TestMultiplePreferences:
    """Test ranking with multiple preferences active."""
    
    @pytest.fixture
    def candidates(self):
        """Create test candidates."""
        return [
            ProductCandidate(
                shop_id="shop_a",
                product_id="prod_a",
                product_name="Product A",
                price=100.0,
                rating=4.0,
                distance_km=1.0,
                estimated_delivery_time=20,
                availability=True
            ),
            ProductCandidate(
                shop_id="shop_b",
                product_id="prod_b",
                product_name="Product B",
                price=200.0,
                rating=5.0,
                distance_km=5.0,
                estimated_delivery_time=50,
                availability=True
            ),
        ]
    
    @pytest.fixture
    def engine(self):
        """Create ranking engine."""
        policy = ScoringPolicy()
        return RankingEngine(policy)
    
    def test_005_two_preferences_active(self, engine, candidates):
        """Test ranking with price_sensitive AND fast_delivery both True."""
        profile = UserPreferenceProfile(
            price_sensitive=True,
            prefers_fast_delivery=True
        )
        
        ranked = engine.rank(candidates, profile)
        
        # Both preferences boost shop_a
        assert ranked[0].shop_id == "shop_a"
        
        print("✅ TEST 005: Multiple preferences ranking works")
    
    def test_006_conflicting_preferences(self, engine, candidates):
        """Test ranking with conflicting preferences."""
        profile = UserPreferenceProfile(
            price_sensitive=True,      # Favors shop_a (cheaper)
            prefers_high_rating=True   # Favors shop_b (higher rating)
        )
        
        ranked = engine.rank(candidates, profile)
        
        # Should have some ranking (both preferences apply)
        assert len(ranked) == 2
        
        print("✅ TEST 006: Conflicting preferences ranking works")


class TestTieBreaking:
    """Test deterministic tie-breaking."""
    
    @pytest.fixture
    def engine(self):
        """Create ranking engine."""
        policy = ScoringPolicy()
        return RankingEngine(policy)
    
    def test_007_identical_candidates_tiebreak_by_shop_id(self, engine):
        """When all metrics identical, shop_id alphabetically breaks tie."""
        candidates = [
            ProductCandidate(
                shop_id="shop_z",
                product_id="prod_z",
                product_name="Product Z",
                price=250.0,
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            ),
            ProductCandidate(
                shop_id="shop_a",
                product_id="prod_a",
                product_name="Product A",
                price=250.0,
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            ),
        ]
        
        ranked = engine.rank(candidates)
        
        # shop_a should come first (alphabetically)
        assert ranked[0].shop_id == "shop_a"
        assert ranked[1].shop_id == "shop_z"
        
        print("✅ TEST 007: Shop ID tie-breaking works")
    
    def test_008_same_score_different_rating_tiebreak(self, engine):
        """When scores tied, higher rating wins."""
        candidates = [
            ProductCandidate(
                shop_id="shop_01",
                product_id="prod_01",
                product_name="Product 1",
                price=250.0,
                rating=4.0,  # Lower rating
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            ),
            ProductCandidate(
                shop_id="shop_02",
                product_id="prod_02",
                product_name="Product 2",
                price=250.0,
                rating=4.8,  # Higher rating
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            ),
        ]
        
        ranked = engine.rank(candidates)
        
        # shop_02 should win (higher rating)
        assert ranked[0].shop_id == "shop_02"
        assert ranked[0].rating == 4.8
        
        print("✅ TEST 008: Rating tie-breaking works")
    
    def test_009_same_rating_tiebreak_by_price(self, engine):
        """When scores and ratings tied, lower price wins."""
        candidates = [
            ProductCandidate(
                shop_id="shop_01",
                product_id="prod_01",
                product_name="Product 1",
                price=300.0,  # Higher price
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            ),
            ProductCandidate(
                shop_id="shop_02",
                product_id="prod_02",
                product_name="Product 2",
                price=250.0,  # Lower price
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            ),
        ]
        
        ranked = engine.rank(candidates)
        
        # shop_02 should win (lower price)
        assert ranked[0].shop_id == "shop_02"
        assert ranked[0].price == 250.0
        
        print("✅ TEST 009: Price tie-breaking works")


class TestDeterminism:
    """Test deterministic behavior."""
    
    @pytest.fixture
    def candidates(self):
        """Create test candidates."""
        return [
            ProductCandidate(
                shop_id="shop_01",
                product_id="prod_01",
                product_name="Pizza 1",
                price=250.0,
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            ),
            ProductCandidate(
                shop_id="shop_02",
                product_id="prod_02",
                product_name="Pizza 2",
                price=300.0,
                rating=4.0,
                distance_km=3.5,
                estimated_delivery_time=35,
                availability=True
            ),
        ]
    
    @pytest.fixture
    def engine(self):
        """Create ranking engine."""
        policy = ScoringPolicy()
        return RankingEngine(policy)
    
    def test_010_same_query_same_result(self, engine, candidates):
        """Same input should produce same output every time."""
        profile = UserPreferenceProfile(price_sensitive=True)
        
        ranked1 = engine.rank(candidates, profile)
        ranked2 = engine.rank(candidates, profile)
        ranked3 = engine.rank(candidates, profile)
        
        # All should have same order
        assert [c.shop_id for c in ranked1] == [c.shop_id for c in ranked2]
        assert [c.shop_id for c in ranked2] == [c.shop_id for c in ranked3]
        
        print("✅ TEST 010: Deterministic ranking verified")


class TestEdgeCases:
    """Test edge cases."""
    
    @pytest.fixture
    def engine(self):
        """Create ranking engine."""
        policy = ScoringPolicy()
        return RankingEngine(policy)
    
    def test_011_empty_list(self, engine):
        """Empty candidate list returns empty."""
        ranked = engine.rank([])
        
        assert ranked == []
        
        print("✅ TEST 011: Empty list handled")
    
    def test_012_single_candidate(self, engine):
        """Single candidate returns same candidate."""
        candidates = [
            ProductCandidate(
                shop_id="shop_01",
                product_id="prod_01",
                product_name="Product",
                price=250.0,
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            )
        ]
        
        ranked = engine.rank(candidates)
        
        assert len(ranked) == 1
        assert ranked[0].shop_id == "shop_01"
        
        print("✅ TEST 012: Single candidate handled")
    
    def test_013_all_identical_candidates(self, engine):
        """All identical candidates ordered by shop_id."""
        candidates = [
            ProductCandidate(
                shop_id="shop_c",
                product_id="prod_c",
                product_name="Product C",
                price=250.0,
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            ),
            ProductCandidate(
                shop_id="shop_a",
                product_id="prod_a",
                product_name="Product A",
                price=250.0,
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            ),
            ProductCandidate(
                shop_id="shop_b",
                product_id="prod_b",
                product_name="Product B",
                price=250.0,
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            ),
        ]
        
        ranked = engine.rank(candidates)
        
        # Should be alphabetical by shop_id
        shop_ids = [c.shop_id for c in ranked]
        assert shop_ids == ["shop_a", "shop_b", "shop_c"]
        
        print("✅ TEST 013: Identical candidates ordered by shop_id")
    
    def test_014_normalize_single_value(self, engine):
        """Normalizing single value returns [1.0]."""
        policy = engine.policy
        
        result = policy.normalize([250.0])
        
        assert result == [1.0]
        
        print("✅ TEST 014: Single value normalization returns [1.0]")
    
    def test_015_normalize_all_equal_values(self, engine):
        """Normalizing all equal values returns [1.0, 1.0, ...]."""
        policy = engine.policy
        
        result = policy.normalize([250.0, 250.0, 250.0])
        
        assert result == [1.0, 1.0, 1.0]
        
        print("✅ TEST 015: Equal values normalization returns all 1.0")


class TestNoMutation:
    """Test that ranking doesn't mutate input."""
    
    @pytest.fixture
    def candidates(self):
        """Create test candidates."""
        return [
            ProductCandidate(
                shop_id="shop_02",
                product_id="prod_02",
                product_name="Pizza 2",
                price=300.0,
                rating=4.0,
                distance_km=3.5,
                estimated_delivery_time=35,
                availability=True
            ),
            ProductCandidate(
                shop_id="shop_01",
                product_id="prod_01",
                product_name="Pizza 1",
                price=250.0,
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30,
                availability=True
            ),
        ]
    
    @pytest.fixture
    def engine(self):
        """Create ranking engine."""
        policy = ScoringPolicy()
        return RankingEngine(policy)
    
    def test_016_original_list_unchanged(self, engine, candidates):
        """Original list should not be mutated by ranking."""
        original_order = [c.shop_id for c in candidates]
        
        engine.rank(candidates)
        
        # Original should still be in original order
        after_order = [c.shop_id for c in candidates]
        assert after_order == original_order
        
        print("✅ TEST 016: Original list not mutated")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])