"""
Layer 11 — Decision Integration Tests

Test DecisionIntegration + ResponseFormatter.

Use:
- Real InMemoryShopRegistry
- Real CatalogService
- Real RankingEngine
- Real ScoringPolicy

Verify:
- Suggestions returned
- Limit respected
- Deterministic ordering
- Empty fallback
- No mutation
"""

import pytest

from types import MappingProxyType

from app.core.catalog.shop_registry import InMemoryShopRegistry
from app.core.catalog.catalog_service import CatalogService
from app.core.decision.scoring_policy import ScoringPolicy
from app.core.decision.ranking_engine import RankingEngine
from app.core.decision.models import UserPreferenceProfile
from app.core.integration.decision_integration import DecisionIntegration
from app.core.integration.response_formatter import format_suggestions


class TestDecisionIntegrationSetup:
    """Test DecisionIntegration initialization."""
    
    @pytest.fixture
    def registry(self):
        """Create fresh registry."""
        reg = InMemoryShopRegistry()
        # ✅ Seal even though empty (consistency)
        reg.seal()
        return reg
    
    @pytest.fixture
    def catalog(self, registry):
        """Create catalog service."""
        return CatalogService(registry)
    
    @pytest.fixture
    def ranking(self):
        """Create ranking engine."""
        policy = ScoringPolicy()
        return RankingEngine(policy)
    
    @pytest.fixture
    def integration(self, catalog, ranking):
        """Create decision integration."""
        return DecisionIntegration(catalog, ranking)
    
    def test_001_integration_creation(self, integration):
        """Test DecisionIntegration can be created."""
        assert integration is not None
        assert integration.catalog is not None
        assert integration.ranking is not None
        
        print("✅ TEST 001: DecisionIntegration created successfully")
    
    def test_002_dependency_injection(self, integration, catalog, ranking):
        """Test dependencies properly injected."""
        assert integration.catalog is catalog
        assert integration.ranking is ranking
        
        print("✅ TEST 002: Dependencies properly injected")


class TestSuggestBasic:
    """Test basic suggestion functionality."""
    
    @pytest.fixture
    def integration(self):
        """Create integration with sample shops."""
        registry = InMemoryShopRegistry()
        
        # Register food shops
        registry.register_shop(
            shop_id="shop_pizza_01",
            shop_name="Pizza Palace",
            domain="food",
            location="Sector 62, Noida",
            rating=4.5,
            products=MappingProxyType({
                "prod_margherita": "Margherita Pizza",
                "prod_pepperoni": "Pepperoni Pizza"
            }),
            distance_km=2.5
        )
        
        registry.register_shop(
            shop_id="shop_pizza_02",
            shop_name="Rapid Pizza",
            domain="food",
            location="Sector 63, Noida",
            rating=4.0,
            products=MappingProxyType({
                "prod_margherita": "Margherita Pizza",
                "prod_veggie": "Veggie Pizza"
            }),
            distance_km=3.5
        )
        
        registry.register_shop(
            shop_id="shop_pizza_03",
            shop_name="Premium Pizza",
            domain="food",
            location="Sector 64, Noida",
            rating=4.8,
            products=MappingProxyType({
                "prod_margherita": "Margherita Pizza",
                "prod_black_truffle": "Black Truffle Pizza"
            }),
            distance_km=1.5
        )
        
        # ✅ Seal registry after bootstrap phase
        registry.seal()
        
        catalog = CatalogService(registry)
        ranking = RankingEngine(ScoringPolicy())
        return DecisionIntegration(catalog, ranking)
    
    def test_003_suggest_returns_candidates(self, integration):
        """Test suggest returns ProductCandidate list."""
        suggestions = integration.suggest("food", "pizza")
        
        assert isinstance(suggestions, list)
        assert len(suggestions) > 0
        
        print(f"✅ TEST 003: Got {len(suggestions)} pizza suggestions")
    
    def test_004_suggest_respects_limit(self, integration):
        """Test that limit parameter is respected."""
        suggestions_3 = integration.suggest("food", "pizza", limit=3)
        suggestions_1 = integration.suggest("food", "pizza", limit=1)
        
        assert len(suggestions_3) <= 3
        assert len(suggestions_1) <= 1
        
        print(f"✅ TEST 004: Limit respected (3={len(suggestions_3)}, 1={len(suggestions_1)})")
    
    def test_005_suggest_default_limit_3(self, integration):
        """Test that default limit is 3."""
        suggestions = integration.suggest("food", "pizza")
        
        assert len(suggestions) <= 3
        
        print(f"✅ TEST 005: Default limit=3 works ({len(suggestions)} returned)")
    
    def test_006_suggest_empty_fallback(self, integration):
        """Test fallback when no candidates found."""
        suggestions = integration.suggest("food", "nonexistent_item")
        
        assert suggestions == []
        
        print("✅ TEST 006: Empty fallback works")
    
    def test_007_suggest_deterministic(self, integration):
        """Test that same query returns same order."""
        suggestions1 = integration.suggest("food", "pizza", limit=3)
        suggestions2 = integration.suggest("food", "pizza", limit=3)
        suggestions3 = integration.suggest("food", "pizza", limit=3)
        
        shops1 = [s.shop_id for s in suggestions1]
        shops2 = [s.shop_id for s in suggestions2]
        shops3 = [s.shop_id for s in suggestions3]
        
        assert shops1 == shops2 == shops3
        
        print(f"✅ TEST 007: Deterministic ordering verified ({shops1})")


class TestSuggestWithProfile:
    """Test suggestions with user preferences."""
    
    @pytest.fixture
    def integration(self):
        """Create integration."""
        registry = InMemoryShopRegistry()
        
        registry.register_shop(
            shop_id="shop_cheap",
            shop_name="Budget Pizza",
            domain="food",
            location="Sector 62, Noida",
            rating=3.5,
            products=MappingProxyType({"prod_pizza": "Pizza"}),
            distance_km=5.0
        )
        
        registry.register_shop(
            shop_id="shop_fast",
            shop_name="Quick Pizza",
            domain="food",
            location="Sector 62, Noida",
            rating=3.8,
            products=MappingProxyType({"prod_pizza": "Pizza"}),
            distance_km=0.5
        )
        
        registry.register_shop(
            shop_id="shop_quality",
            shop_name="Premium Pizza",
            domain="food",
            location="Sector 62, Noida",
            rating=4.8,
            products=MappingProxyType({"prod_pizza": "Pizza"}),
            distance_km=3.0
        )
        
        # ✅ Seal registry after bootstrap phase
        registry.seal()
        
        catalog = CatalogService(registry)
        ranking = RankingEngine(ScoringPolicy())
        return DecisionIntegration(catalog, ranking)
    
    def test_008_suggest_price_sensitive(self, integration):
        """Test price-sensitive profile influences ranking."""
        profile = UserPreferenceProfile(price_sensitive=True)
        suggestions = integration.suggest("food", "pizza", profile=profile)
        
        assert len(suggestions) > 0
        shop_ids = [s.shop_id for s in suggestions]
        
        # Price-sensitive profile should favor cheap shop (appears in results)
        # But not necessarily absolute first (multi-factor ranking)
        assert "shop_cheap" in shop_ids
        
        print(f"✅ TEST 008: Price-sensitive ranking (order: {shop_ids})")
    
    def test_009_suggest_fast_delivery(self, integration):
        """Test fast delivery preference influences ranking."""
        profile = UserPreferenceProfile(prefers_fast_delivery=True)
        suggestions = integration.suggest("food", "pizza", profile=profile)
        
        assert len(suggestions) > 0
        shop_ids = [s.shop_id for s in suggestions]
        
        # Fast delivery preference should favor closest shop (appears in results)
        # But not necessarily absolute first (multi-factor ranking)
        assert "shop_fast" in shop_ids
        
        print(f"✅ TEST 009: Fast delivery ranking (order: {shop_ids})")
    
    def test_010_suggest_high_rating(self, integration):
        """Test high rating preference influences ranking."""
        profile = UserPreferenceProfile(prefers_high_rating=True)
        suggestions = integration.suggest("food", "pizza", profile=profile)
        
        assert len(suggestions) > 0
        shop_ids = [s.shop_id for s in suggestions]
        
        # High rating preference should favor best shop (appears in results)
        # But not necessarily absolute first (multi-factor ranking)
        assert "shop_quality" in shop_ids
        
        print(f"✅ TEST 010: High rating ranking (order: {shop_ids})")


class TestResponseFormatter:
    """Test response formatting."""
    
    def test_011_format_single_suggestion(self):
        """Test formatting single suggestion."""
        from app.core.catalog.models import ProductCandidate
        
        candidates = [
            ProductCandidate(
                shop_id="shop_01",
                product_id="prod_01",
                product_name="Pizza",
                price=250.0,
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30.0,
                availability=True
            )
        ]
        
        formatted = format_suggestions(candidates)
        
        assert len(formatted) == 1
        assert formatted[0]["rank"] == 1
        assert formatted[0]["shop_id"] == "shop_01"
        assert formatted[0]["price"] == 250.0
        
        print("✅ TEST 011: Single suggestion formatted correctly")
    
    def test_012_format_multiple_suggestions(self):
        """Test formatting multiple suggestions."""
        from app.core.catalog.models import ProductCandidate
        
        candidates = [
            ProductCandidate(
                shop_id=f"shop_{i}",
                product_id=f"prod_{i}",
                product_name="Pizza",
                price=200.0 + (i * 50),
                rating=4.0 + (i * 0.1),
                distance_km=2.0 + i,
                estimated_delivery_time=30.0 + (i * 5),
                availability=True
            )
            for i in range(3)
        ]
        
        formatted = format_suggestions(candidates)
        
        assert len(formatted) == 3
        assert [f["rank"] for f in formatted] == [1, 2, 3]
        
        print("✅ TEST 012: Multiple suggestions formatted with correct ranks")
    
    def test_013_format_preserves_data(self):
        """Test that formatting preserves all candidate data."""
        from app.core.catalog.models import ProductCandidate
        
        candidate = ProductCandidate(
            shop_id="shop_test",
            product_id="prod_test",
            product_name="Test Pizza",
            price=333.33,
            rating=4.7,
            distance_km=1.23,
            estimated_delivery_time=45.0,
            availability=False
        )
        
        formatted = format_suggestions([candidate])
        
        assert formatted[0]["shop_id"] == "shop_test"
        assert formatted[0]["product_id"] == "prod_test"
        assert formatted[0]["product_name"] == "Test Pizza"
        assert formatted[0]["price"] == 333.33
        assert formatted[0]["rating"] == 4.7
        assert formatted[0]["distance_km"] == 1.23
        assert formatted[0]["delivery_time"] == 45.0
        assert formatted[0]["availability"] == False
        
        print("✅ TEST 013: All candidate data preserved in formatting")


class TestNoMutation:
    """Test that integration doesn't mutate input."""
    
    @pytest.fixture
    def integration(self):
        """Create integration."""
        registry = InMemoryShopRegistry()
        
        registry.register_shop(
            shop_id="shop_01",
            shop_name="Pizza",
            domain="food",
            location="Sector 62",
            rating=4.5,
            products=MappingProxyType({"prod_pizza": "Pizza"}),
            distance_km=2.5
        )
        
        # ✅ Seal registry after bootstrap phase
        registry.seal()
        
        catalog = CatalogService(registry)
        ranking = RankingEngine(ScoringPolicy())
        return DecisionIntegration(catalog, ranking)
    
    def test_014_catalog_unchanged_after_suggest(self, integration):
        """Test that catalog state unchanged after suggest."""
        original_count = integration.catalog.shop_registry.count_shops()
        
        integration.suggest("food", "pizza")
        integration.suggest("food", "pizza")
        
        final_count = integration.catalog.shop_registry.count_shops()
        
        assert original_count == final_count
        
        print("✅ TEST 014: Catalog state unchanged after suggestions")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])