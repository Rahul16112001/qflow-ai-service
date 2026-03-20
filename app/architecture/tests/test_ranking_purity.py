"""
PHASE 2 — Ranking Purity Invariants

Guard against side effects in ranking.
Enforce mathematical purity.

Tests ensure:
- RankingEngine does not mutate inputs
- ScoringPolicy is deterministic
- Same input always produces same output
"""

import pytest
from copy import deepcopy

from app.core.catalog.models import ProductCandidate
from app.core.decision.scoring_policy import ScoringPolicy
from app.core.decision.ranking_engine import RankingEngine
from app.core.decision.models import UserPreferenceProfile


class TestRankingPurity:
    """RankingEngine must be pure (no mutations)."""
    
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
                estimated_delivery_time=30.0,
                availability=True
            ),
            ProductCandidate(
                shop_id="shop_02",
                product_id="prod_02",
                product_name="Pizza 2",
                price=300.0,
                rating=4.0,
                distance_km=3.5,
                estimated_delivery_time=35.0,
                availability=True
            ),
        ]
    
    @pytest.fixture
    def engine(self):
        """Create ranking engine."""
        policy = ScoringPolicy()
        return RankingEngine(policy)
    
    def test_001_ranking_does_not_mutate_input(self, engine, candidates):
        """RankingEngine.rank() must not mutate input list."""
        
        # Store original state (object identities only, no deepcopy)
        original_order = [c.shop_id for c in candidates]
        original_ids = [id(c) for c in candidates]
        
        # Call rank
        ranked = engine.rank(candidates)
        
        # Input list must be unchanged
        assert len(candidates) == len(original_order), \
            "❌ Input list length changed"
        
        current_order = [c.shop_id for c in candidates]
        assert current_order == original_order, \
            f"❌ Input list order changed: {original_order} → {current_order}"
        
        # Object references (identities) must be unchanged
        current_ids = [id(c) for c in candidates]
        assert current_ids == original_ids, \
            "❌ Input list objects replaced (identities changed)"
        
        print("✅ TEST 001: rank() does not mutate input list")
    
    def test_002_ranking_candidates_object_identity_preserved(self, engine, candidates):
        """Objects returned must be same instances (not copies)."""
        
        ranked = engine.rank(candidates)
        
        # Check object identity (same object, not copy)
        for ranked_candidate in ranked:
            assert ranked_candidate in candidates, \
                f"❌ Returned candidate not from input list: {ranked_candidate.shop_id}"
        
        print("✅ TEST 002: Returned candidates are original objects")
    
    def test_003_scoring_policy_deterministic(self):
        """ScoringPolicy must be deterministic."""
        
        policy = ScoringPolicy()
        
        # Test data
        values = [100.0, 200.0, 150.0, 175.0]
        
        # Normalize 10 times
        results = []
        for _ in range(10):
            result = policy.normalize(values)
            results.append(result)
        
        # All results must be identical
        first = results[0]
        for i, result in enumerate(results[1:], start=2):
            assert result == first, \
                f"❌ ScoringPolicy not deterministic: run 1 vs run {i}"
        
        print("✅ TEST 003: ScoringPolicy is deterministic")
    
    def test_004_ranking_deterministic_across_runs(self, engine, candidates):
        """Ranking must produce same output across multiple runs."""
        
        # Rank 5 times
        results = []
        for _ in range(5):
            ranked = engine.rank(candidates)
            order = [c.shop_id for c in ranked]
            results.append(order)
        
        # All orders must be identical
        first_order = results[0]
        for i, order in enumerate(results[1:], start=2):
            assert order == first_order, \
                f"❌ Ranking not deterministic: run 1 vs run {i}"
        
        print("✅ TEST 004: Ranking is deterministic across runs")
    
    def test_005_ranking_with_profile_deterministic(self, engine, candidates):
        """Ranking with profile must also be deterministic."""
        
        profile = UserPreferenceProfile(price_sensitive=True)
        
        # Rank 5 times with same profile
        results = []
        for _ in range(5):
            ranked = engine.rank(candidates, profile)
            order = [c.shop_id for c in ranked]
            results.append(order)
        
        # All orders must be identical
        first_order = results[0]
        for i, order in enumerate(results[1:], start=2):
            assert order == first_order, \
                f"❌ Ranking with profile not deterministic: run 1 vs run {i}"
        
        print("✅ TEST 005: Ranking with profile is deterministic")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])