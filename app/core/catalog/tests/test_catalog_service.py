"""
Layer 9.5 — Catalog Service Tests

Deterministic test suite for marketplace catalog.

Tests verify:
- Product queries work correctly
- Availability filtering works
- Distance calculations deterministic
- Delivery time estimates reasonable
- No mutations occur
- Same inputs → same outputs
"""

import pytest

from app.core.catalog.catalog_service import CatalogService
from app.core.catalog.models import ProductCandidate, ShopInfo
from app.core.catalog.shop_registry import InMemoryShopRegistry
from types import MappingProxyType


class TestCatalogServiceSetup:
    """Test catalog service initialization and setup."""
    
    @pytest.fixture
    def registry(self):
        """Create fresh registry for each test."""
        reg = InMemoryShopRegistry()
        reg.seal()  # Seal immediately for empty registry tests
        return reg
    
    @pytest.fixture
    def catalog(self, registry):
        """Create catalog service with registry."""
        return CatalogService(registry)
    
    @pytest.fixture
    def sample_shops(self):
        """Create registry with sample shops."""
        registry = InMemoryShopRegistry()
        
        # Food shops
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
        
        # Shoe shops
        registry.register_shop(
            shop_id="shop_shoes_01",
            shop_name="Nike Store",
            domain="shoes",
            location="Sector 18, Noida",
            rating=4.8,
            products=MappingProxyType({
                "prod_nike_air": "Nike Air Max",
                "prod_nike_run": "Nike Running Shoe"
            }),
            distance_km=5.0
        )
        
        registry.seal()  # Seal after all registrations
        return registry
    
    def test_001_catalog_creation(self, catalog):
        """Test catalog service can be created."""
        assert catalog is not None
        assert catalog.shop_registry is not None
        print("✅ TEST 001: Catalog service created successfully")
    
    def test_002_registry_injection(self, catalog, registry):
        """Test registry is properly injected."""
        assert catalog.shop_registry is registry
        print("✅ TEST 002: Registry properly injected")


class TestCandidateQueries:
    """Test product candidate queries."""
    
    @pytest.fixture
    def catalog(self):
        """Create catalog with sample data."""
        registry = InMemoryShopRegistry()
        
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
            shop_id="shop_shoes_01",
            shop_name="Nike Store",
            domain="shoes",
            location="Sector 18, Noida",
            rating=4.8,
            products=MappingProxyType({
                "prod_nike_air": "Nike Air Max",
                "prod_nike_run": "Nike Running Shoe"
            }),
            distance_km=5.0
        )
        
        registry.seal()  # Seal after all registrations
        return CatalogService(registry)
    
    def test_003_find_pizza_candidates(self, catalog):
        """Test finding pizza candidates (first match per shop)."""
        candidates = catalog.get_candidates("food", "pizza")
        
        # Each shop returns first match only
        assert len(candidates) == 2, f"Expected 2 pizza shops, got {len(candidates)}"
        assert all(isinstance(c, ProductCandidate) for c in candidates)
        assert all("pizza" in c.product_name.lower() for c in candidates)
        
        print("✅ TEST 003: Found 2 pizza candidates (one per shop)")
    
    def test_004_find_margherita_candidates(self, catalog):
        """Test finding specific margherita pizza."""
        candidates = catalog.get_candidates("food", "margherita")
        
        assert len(candidates) == 2, f"Expected 2 margherita matches, got {len(candidates)}"
        assert all("margherita" in c.product_name.lower() for c in candidates)
        
        print("✅ TEST 004: Found 2 margherita candidates")
    
    def test_005_find_nike_candidates(self, catalog):
        """Test finding Nike shoe candidates (first match per shop)."""
        candidates = catalog.get_candidates("shoes", "nike")
        
        # Nike Store has 2 Nike products, but only first match returned
        assert len(candidates) == 1, f"Expected 1 Nike match, got {len(candidates)}"
        assert "nike" in candidates[0].product_name.lower()
        
        print("✅ TEST 005: Found 1 Nike candidate (first match)")
    
    def test_006_find_nonexistent_product(self, catalog):
        """Test finding product that doesn't exist."""
        candidates = catalog.get_candidates("food", "pasta")
        
        assert len(candidates) == 0, f"Expected 0 pasta candidates, got {len(candidates)}"
        
        print("✅ TEST 006: Correctly returned empty list for non-existent product")
    
    def test_007_find_in_nonexistent_domain(self, catalog):
        """Test finding product in domain that doesn't exist."""
        candidates = catalog.get_candidates("pharmacy", "aspirin")
        
        assert len(candidates) == 0, f"Expected 0 pharmacy results, got {len(candidates)}"
        
        print("✅ TEST 007: Correctly returned empty list for non-existent domain")
    
    def test_008_case_insensitive_search(self, catalog):
        """Test that product search is case-insensitive."""
        candidates1 = catalog.get_candidates("food", "PIZZA")
        candidates2 = catalog.get_candidates("food", "pizza")
        candidates3 = catalog.get_candidates("food", "PiZzA")
        
        assert len(candidates1) == len(candidates2) == len(candidates3) == 2
        
        print("✅ TEST 008: Search is case-insensitive")
    
    def test_009_candidate_structure(self, catalog):
        """Test that returned candidates have correct structure."""
        candidates = catalog.get_candidates("food", "pizza")
        
        assert len(candidates) > 0
        
        candidate = candidates[0]
        
        # Verify all required fields
        assert hasattr(candidate, "shop_id")
        assert hasattr(candidate, "product_id")
        assert hasattr(candidate, "product_name")
        assert hasattr(candidate, "price")
        assert hasattr(candidate, "rating")
        assert hasattr(candidate, "distance_km")
        assert hasattr(candidate, "estimated_delivery_time")
        assert hasattr(candidate, "availability")
        
        # Verify types
        assert isinstance(candidate.shop_id, str)
        assert isinstance(candidate.product_id, str)
        assert isinstance(candidate.product_name, str)
        assert isinstance(candidate.price, float)
        assert isinstance(candidate.rating, float)
        assert isinstance(candidate.distance_km, float)
        assert isinstance(candidate.estimated_delivery_time, int)  # Fixed: int not float
        assert isinstance(candidate.availability, bool)
        
        print("✅ TEST 009: Candidate structure correct")
    
    def test_010_empty_product_name(self, catalog):
        """Test that empty product name returns empty list."""
        candidates1 = catalog.get_candidates("food", "")
        candidates2 = catalog.get_candidates("food", "   ")
        candidates3 = catalog.get_candidates("food", "\t\n")
        
        assert len(candidates1) == 0
        assert len(candidates2) == 0
        assert len(candidates3) == 0
        
        print("✅ TEST 010: Empty/whitespace product name returns empty list")


class TestAvailabilityFiltering:
    """Test availability checking."""
    
    @pytest.fixture
    def catalog(self):
        """Create catalog with availability test data."""
        registry = InMemoryShopRegistry()
        
        registry.register_shop(
            shop_id="shop_pizza_01",
            shop_name="Pizza Palace",
            domain="food",
            location="Sector 62, Noida",
            rating=4.5,
            products=MappingProxyType({
                "prod_margherita": "Margherita Pizza",  # Available
                "prod_pepperoni": "Pepperoni Pizza"     # Available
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
                "prod_margherita": "Margherita Pizza",  # OUT OF STOCK (mocked)
            }),
            distance_km=3.5
        )
        
        registry.seal()  # Seal after all registrations
        return CatalogService(registry)
    
    def test_011_availability_checked(self, catalog):
        """Test that availability is checked."""
        candidates = catalog.get_candidates("food", "margherita")
        
        # Should have 2 candidates, but one marked unavailable
        assert len(candidates) == 2
        
        available = [c for c in candidates if c.availability]
        unavailable = [c for c in candidates if not c.availability]
        
        assert len(available) == 1, f"Expected 1 available, got {len(available)}"
        assert len(unavailable) == 1, f"Expected 1 unavailable, got {len(unavailable)}"
        
        print("✅ TEST 011: Availability correctly marked")
    
    def test_012_filter_available(self, catalog):
        """Test filtering to only available products."""
        candidates = catalog.get_candidates("food", "margherita")
        
        available = catalog.filter_available(candidates)
        
        assert len(available) == 1
        assert all(c.availability for c in available)
        
        print("✅ TEST 012: Filter available works correctly")


class TestDeliveryTimeEstimation:
    """Test delivery time calculation."""
    
    @pytest.fixture
    def catalog(self):
        """Create catalog."""
        registry = InMemoryShopRegistry()
        registry.seal()
        return CatalogService(registry)
    
    def test_013_delivery_time_formula(self, catalog):
        """Test delivery time = 10 + (distance * 2)."""
        # Distance 0 → 10 mins
        time_0 = catalog._estimate_delivery_time(0)
        assert time_0 == 10
        
        # Distance 5 → 20 mins
        time_5 = catalog._estimate_delivery_time(5)
        assert time_5 == 20
        
        # Distance 10 → 30 mins
        time_10 = catalog._estimate_delivery_time(10)
        assert time_10 == 30
        
        print("✅ TEST 013: Delivery time formula correct")
    
    def test_014_delivery_time_capped(self, catalog):
        """Test that delivery time is capped at 2 hours."""
        # Distance 100 would be 210 mins, but capped at 120
        time_far = catalog._estimate_delivery_time(100)
        assert time_far == 120
        
        print("✅ TEST 014: Delivery time capped at 120 mins")


class TestPricingMocking:
    """Test pricing mock data."""
    
    @pytest.fixture
    def catalog(self):
        """Create catalog."""
        registry = InMemoryShopRegistry()
        registry.seal()
        return CatalogService(registry)
    
    def test_015_pricing_deterministic(self, catalog):
        """Test that pricing is deterministic."""
        price1 = catalog._get_product_price("shop_01", "prod_margherita")
        price2 = catalog._get_product_price("shop_01", "prod_margherita")
        price3 = catalog._get_product_price("shop_02", "prod_margherita")
        
        assert price1 == price2 == price3 == 250.0
        
        print("✅ TEST 015: Pricing is deterministic")
    
    def test_016_pricing_fallback(self, catalog):
        """Test that unknown products have default price."""
        price = catalog._get_product_price("shop_01", "prod_unknown")
        
        assert price == 200.0  # Default mock price
        
        print("✅ TEST 016: Default pricing for unknown products")


class TestDeterminism:
    """Test deterministic behavior."""
    
    @pytest.fixture
    def catalog(self):
        """Create catalog with sample data."""
        registry = InMemoryShopRegistry()
        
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
        
        registry.seal()  # Seal after all registrations
        return CatalogService(registry)
    
    def test_017_same_query_same_result(self, catalog):
        """Test that same query returns same results."""
        candidates1 = catalog.get_candidates("food", "pizza")
        candidates2 = catalog.get_candidates("food", "pizza")
        candidates3 = catalog.get_candidates("food", "pizza")
        
        assert len(candidates1) == len(candidates2) == len(candidates3)
        
        # Compare shop IDs (candidates are frozen dataclasses)
        shops1 = [c.shop_id for c in candidates1]
        shops2 = [c.shop_id for c in candidates2]
        shops3 = [c.shop_id for c in candidates3]
        
        assert shops1 == shops2 == shops3
        
        print("✅ TEST 017: Same query returns same results (deterministic)")
    
    def test_018_no_mutation_on_query(self, catalog):
        """Test that queries don't mutate internal state."""
        original_count = catalog.shop_registry.count_shops()
        
        # Query multiple times
        catalog.get_candidates("food", "pizza")
        catalog.get_candidates("food", "pizza")
        catalog.get_candidates("food", "burger")
        
        # Shop count should be unchanged
        final_count = catalog.shop_registry.count_shops()
        assert original_count == final_count
        
        print("✅ TEST 018: Queries don't mutate state")


class TestCatalogByShop:
    """Test getting all products from a shop."""
    
    @pytest.fixture
    def catalog(self):
        """Create catalog with sample data."""
        registry = InMemoryShopRegistry()
        
        registry.register_shop(
            shop_id="shop_pizza_01",
            shop_name="Pizza Palace",
            domain="food",
            location="Sector 62, Noida",
            rating=4.5,
            products=MappingProxyType({
                "prod_margherita": "Margherita Pizza",
                "prod_pepperoni": "Pepperoni Pizza",
                "prod_veggie": "Veggie Pizza"
            }),
            distance_km=2.5
        )
        
        registry.seal()  # Seal after all registrations
        return CatalogService(registry)
    
    def test_019_get_all_products_by_shop(self, catalog):
        """Test getting all products from specific shop."""
        candidates = catalog.get_candidates_by_shop("shop_pizza_01")
        
        assert len(candidates) == 3
        assert all(c.shop_id == "shop_pizza_01" for c in candidates)
        
        product_names = [c.product_name for c in candidates]
        assert "Margherita Pizza" in product_names
        assert "Pepperoni Pizza" in product_names
        assert "Veggie Pizza" in product_names
        
        print("✅ TEST 019: Got all 3 products from shop")
    
    def test_020_nonexistent_shop(self, catalog):
        """Test querying nonexistent shop."""
        candidates = catalog.get_candidates_by_shop("shop_nonexistent")
        
        assert len(candidates) == 0
        
        print("✅ TEST 020: Nonexistent shop returns empty list")


class TestCountMetrics:
    """Test counting and metrics."""
    
    @pytest.fixture
    def catalog(self):
        """Create catalog with sample data."""
        registry = InMemoryShopRegistry()
        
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
                "prod_margherita": "Margherita Pizza"
            }),
            distance_km=3.5
        )
        
        registry.seal()  # Seal after all registrations
        return CatalogService(registry)
    
    def test_021_count_candidates_by_domain(self, catalog):
        """Test counting products in domain."""
        count = catalog.count_candidates_by_domain("food")
        
        # 2 shops: first has 2 products, second has 1 = 3 total
        assert count == 3
        
        print("✅ TEST 021: Counted 3 food products")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])