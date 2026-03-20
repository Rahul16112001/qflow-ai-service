import pytest
from app.core.hybrid.domain_splitter import domain_splitter
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain
from app.core.domains.shoes_domain import ShoesDomain


class TestLayer5Step2Setup:
    """Setup: Register domains."""
    
    @staticmethod
    def setup_all():
        """Initialize domains."""
        domain_registry.register_domain("food", FoodDomain())
        domain_registry.register_domain("shoes", ShoesDomain())
    
    def test_domains_ready(self):
        """Verify domains registered."""
        TestLayer5Step2Setup.setup_all()
        assert "food" in domain_registry.list_domains()
        assert "shoes" in domain_registry.list_domains()


class TestLayer5Step2SingleDomain:
    """Test SINGLE_DOMAIN detection."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step2Setup.setup_all()
        yield
    
    def test_001_single_item_single_domain(self):
        """Test: Single item → SINGLE_DOMAIN."""
        print("\n--- TEST 001: Single Item ---")
        
        slots = {
            "domain": "food",
            "items": [{"name": "pizza", "quantity": 2}]
        }
        
        result = domain_splitter.split(slots)
        
        assert result["mode"] == "SINGLE_DOMAIN"
        assert result["primary_domain"] == "food"
        assert result["domain_count"] == 1
        assert "food" in result["items_by_domain"]
        assert len(result["items_by_domain"]["food"]) == 1
        print("✅ Single item detected as SINGLE_DOMAIN (food)")
    
    def test_002_multiple_items_same_domain(self):
        """Test: Multiple items same domain → SINGLE_DOMAIN."""
        print("\n--- TEST 002: Multiple Items Same Domain ---")
        
        slots = {
            "domain": "food",
            "items": [
                {"name": "pizza", "quantity": 2},
                {"name": "coke", "quantity": 1},
                {"name": "salad", "quantity": 1}
            ]
        }
        
        result = domain_splitter.split(slots)
        
        assert result["mode"] == "SINGLE_DOMAIN"
        assert result["primary_domain"] == "food"
        assert result["domain_count"] == 1
        assert len(result["items_by_domain"]["food"]) == 3
        print("✅ 3 food items detected as SINGLE_DOMAIN")
    
    def test_003_no_items_single_domain(self):
        """Test: No items → SINGLE_DOMAIN (fallback)."""
        print("\n--- TEST 003: No Items ---")
        
        slots = {
            "domain": "food",
            "items": []
        }
        
        result = domain_splitter.split(slots)
        
        assert result["mode"] == "SINGLE_DOMAIN"
        assert result["primary_domain"] == "food"
        assert result["domain_count"] == 0
        print("✅ No items defaults to SINGLE_DOMAIN (food)")


class TestLayer5Step2MultiDomain:
    """Test MULTI_DOMAIN detection."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step2Setup.setup_all()
        yield
    
    def test_004_mixed_items_multi_domain(self):
        """Test: Mixed items (food + shoes) → MULTI_DOMAIN."""
        print("\n--- TEST 004: Mixed Items ---")
        
        slots = {
            "domain": "food",
            "items": [
                {"name": "pizza", "quantity": 2},
                {"name": "nike shoes", "quantity": 1}
            ]
        }
        
        result = domain_splitter.split(slots)
        
        assert result["mode"] == "MULTI_DOMAIN"
        assert result["primary_domain"] is None
        assert result["domain_count"] == 2
        assert "food" in result["items_by_domain"]
        assert "shoes" in result["items_by_domain"]
        assert len(result["items_by_domain"]["food"]) == 1
        assert len(result["items_by_domain"]["shoes"]) == 1
        print("✅ Mixed items detected as MULTI_DOMAIN")
    
    def test_005_three_domains(self):
        """Test: 3 different domains in one order."""
        print("\n--- TEST 005: Three Domains (if supported) ---")
        
        # For now, we only have food + shoes registered
        # This test would add a third domain if available
        
        slots = {
            "domain": "food",
            "items": [
                {"name": "pizza", "quantity": 1},
                {"name": "running shoes", "quantity": 1}
            ]
        }
        
        result = domain_splitter.split(slots)
        
        # Even with potential 3rd domain, we only have 2
        assert result["mode"] == "MULTI_DOMAIN"
        assert result["domain_count"] == 2
        print("✅ Multiple domains properly grouped")


class TestLayer5Step2VocabularyDetection:
    """Test exact vocabulary matching."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step2Setup.setup_all()
        yield
    
    def test_006_exact_domain_name_match(self):
        """Test: Item name = exact domain name."""
        print("\n--- TEST 006: Exact Domain Name ---")
        
        slots = {
            "domain": "food",
            "items": [
                {"name": "shoes", "quantity": 1}
            ]
        }
        
        result = domain_splitter.split(slots)
        
        # "shoes" matches "shoes" domain
        assert result["primary_domain"] == "shoes"
        assert "shoes" in result["items_by_domain"]
        print("✅ Item 'shoes' detected as shoes domain")
    
    def test_007_case_insensitive_detection(self):
        """Test: Case-insensitive vocabulary match."""
        print("\n--- TEST 007: Case Insensitive ---")
        
        slots = {
            "domain": "food",
            "items": [
                {"name": "NIKE SHOES", "quantity": 1},
                {"name": "Pizza", "quantity": 2}
            ]
        }
        
        result = domain_splitter.split(slots)
        
        assert result["mode"] == "MULTI_DOMAIN"
        assert "food" in result["items_by_domain"]
        assert "shoes" in result["items_by_domain"]
        print("✅ Case-insensitive detection works")
    
    def test_008_partial_domain_match(self):
        """Test: Item name contains domain name (substring)."""
        print("\n--- TEST 008: Substring Match ---")
        
        slots = {
            "domain": "food",
            "items": [
                {"name": "adidas shoes", "quantity": 1},
                {"name": "italian pizza", "quantity": 1}
            ]
        }
        
        result = domain_splitter.split(slots)
        
        assert result["mode"] == "MULTI_DOMAIN"
        assert "food" in result["items_by_domain"]
        assert "shoes" in result["items_by_domain"]
        print("✅ Substring matching works (adidas shoes → shoes, italian pizza → food)")


class TestLayer5Step2Fallback:
    """Test fallback to slot domain."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step2Setup.setup_all()
        yield
    
    def test_009_unknown_item_uses_fallback(self):
        """Test: Unknown item name → fallback to slots['domain']."""
        print("\n--- TEST 009: Unknown Item Fallback ---")
        
        slots = {
            "domain": "food",
            "items": [
                {"name": "unknown_item", "quantity": 1}
            ]
        }
        
        result = domain_splitter.split(slots)
        
        # No match found, fallback to food
        assert result["primary_domain"] == "food"
        assert "food" in result["items_by_domain"]
        assert len(result["items_by_domain"]["food"]) == 1
        print("✅ Unknown item falls back to slot domain (food)")
    
    def test_010_mixed_known_unknown(self):
        """Test: Mix of known and unknown items."""
        print("\n--- TEST 010: Mixed Known/Unknown ---")
        
        slots = {
            "domain": "food",
            "items": [
                {"name": "pizza", "quantity": 1},
                {"name": "mysterious_item", "quantity": 1},
                {"name": "running shoes", "quantity": 1}
            ]
        }
        
        result = domain_splitter.split(slots)
        
        # pizza → food, mysterious_item → fallback food, shoes → shoes
        assert result["domain_count"] == 2
        assert len(result["items_by_domain"]["food"]) == 2
        assert len(result["items_by_domain"]["shoes"]) == 1
        print("✅ Mixed known/unknown properly distributed")


class TestLayer5Step2NoMutation:
    """Verify no side effects."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup before each test."""
        TestLayer5Step2Setup.setup_all()
        yield
    
    def test_011_slots_not_mutated(self):
        """Test: Slots dict not mutated by split()."""
        print("\n--- TEST 011: No Slot Mutation ---")
        
        original_slots = {
            "domain": "food",
            "items": [
                {"name": "pizza", "quantity": 2},
                {"name": "shoes", "quantity": 1}
            ]
        }
        
        # Deep copy to verify no changes
        import copy
        slots_before = copy.deepcopy(original_slots)
        
        result = domain_splitter.split(original_slots)
        
        # Verify slots unchanged
        assert original_slots == slots_before
        print("✅ Slots not mutated")
    
    def test_012_stateless_function(self):
        """Test: Multiple calls with same input = same output."""
        print("\n--- TEST 012: Stateless Function ---")
        
        slots = {
            "domain": "food",
            "items": [
                {"name": "pizza", "quantity": 1},
                {"name": "shoes", "quantity": 1}
            ]
        }
        
        result1 = domain_splitter.split(slots)
        result2 = domain_splitter.split(slots)
        result3 = domain_splitter.split(slots)
        
        # All three should be identical
        assert result1 == result2 == result3
        print("✅ Function is deterministic and stateless")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])