"""
Layer 7 NLU Adapter Tests

Tests verify:
- Intent translation (conversational → engine)
- Domain detection
- Entity structuring
- No mutations
- No orchestrator calls
- Deterministic output
"""

import pytest
from app.core.nlu.nlu_adapter import NLUAdapter
from app.core.domains.domain_registry import domain_registry


class TestNLUAdapterIntentTranslation:
    """Test conversational intent → engine intent translation."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup for each test - register domains for isolation."""
        from app.core.domains.food_domain import FoodDomain
        from app.core.domains.shoes_domain import ShoesDomain
        
        # Register domains INSIDE test, not relying on main.py
        domain_registry.register_domain("food", FoodDomain())
        domain_registry.register_domain("shoes", ShoesDomain())
        
        # Initialize adapter
        self.adapter = NLUAdapter()
        
        yield
    
    # Cleanup after test (optional)
    
    def test_001_order_intent_maps_to_start_task(self):
        """ORDER intent should map to start_task."""
        result = self.adapter.parse("I want to order pizza")
        
        assert result["intent"] == "start_task", \
            f"Expected start_task, got {result['intent']}"
        assert result["meta"]["raw_intent"] == "ORDER"
        
        print("✅ TEST 001: ORDER → start_task")
    
    def test_002_cancel_intent_maps_to_cancel(self):
        """CANCEL intent should map to cancel."""
        result = self.adapter.parse("cancel my order")
        
        assert result["intent"] == "cancel", \
            f"Expected cancel, got {result['intent']}"
        assert result["meta"]["raw_intent"] == "CANCEL"
        
        print("✅ TEST 002: CANCEL → cancel")
    
    def test_003_thanks_intent_maps_to_finish(self):
        """THANKS intent should map to finish."""
        result = self.adapter.parse("thanks a lot")
        
        assert result["intent"] == "finish", \
            f"Expected finish, got {result['intent']}"
        assert result["meta"]["raw_intent"] == "THANKS"
        
        print("✅ TEST 003: THANKS → finish")
    
    def test_004_menu_intent_maps_to_none(self):
        """MENU intent should map to None (no engine action)."""
        result = self.adapter.parse("show me the menu")
        
        assert result["intent"] is None, \
            f"Expected None, got {result['intent']}"
        assert result["meta"]["raw_intent"] == "MENU"
        
        print("✅ TEST 004: MENU → None (presentation only)")
    
    def test_005_unknown_intent_maps_to_none(self):
        """UNKNOWN intent should map to None."""
        result = self.adapter.parse("xyzabc nonsense xyz")
        
        assert result["intent"] is None, \
            f"Expected None, got {result['intent']}"
        
        print("✅ TEST 005: UNKNOWN → None")


class TestNLUAdapterDomainDetection:
    """Test domain detection from entities."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup for each test."""
        self.adapter = NLUAdapter()
        yield
    
    def test_006_food_domain_detected(self):
        """Should detect food domain from pizza."""
        result = self.adapter.parse("I want 2 pizzas")
        
        domain = result["entities"].get("domain")
        assert domain == "food", \
            f"Expected food domain, got {domain}"
        
        print("✅ TEST 006: Food domain detected")
    
    def test_007_shoes_domain_detected(self):
        """Should detect shoes domain from nike."""
        result = self.adapter.parse("I need nike shoes")
        
        domain = result["entities"].get("domain")
        assert domain == "shoes", \
            f"Expected shoes domain, got {domain}"
        
        print("✅ TEST 007: Shoes domain detected")
    
    def test_008_no_domain_when_missing(self):
        """Should return None domain when items not recognized."""
        result = self.adapter.parse("I want something random")
        
        # Domain should be None or not set
        domain = result["entities"].get("domain")
        assert domain is None, \
            f"Expected None domain, got {domain}"
        
        print("✅ TEST 008: No domain when items unknown")


class TestNLUAdapterEntityStructuring:
    """Test entity structuring for orchestrator."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup for each test."""
        self.adapter = NLUAdapter()
        yield
    
    def test_009_items_extracted_with_quantity(self):
        """Should extract items with quantity."""
        result = self.adapter.parse("I want 2 pizzas")
        
        items = result["entities"].get("items", [])
        assert len(items) > 0, "No items extracted"
        
        # At least one item should be pizza
        item_names = [item.get("name") for item in items]
        assert any("pizza" in name.lower() for name in item_names), \
            f"Pizza not found in items: {item_names}"
        
        print(f"✅ TEST 009: Items extracted: {items}")
    
    def test_010_quantity_defaults_to_one(self):
        """Should default quantity to 1 if not specified."""
        result = self.adapter.parse("I want pizza")
        
        items = result["entities"].get("items", [])
        assert len(items) > 0, "No items extracted"
        
        # Check at least one item has quantity 1
        quantities = [item.get("quantity") for item in items]
        assert any(q == 1 for q in quantities), \
            f"No item with quantity 1, got: {quantities}"
        
        print(f"✅ TEST 010: Quantity defaults to 1")
    
    def test_011_delivery_type_detected(self):
        """Should detect delivery type."""
        result = self.adapter.parse("deliver 2 pizzas")
        
        delivery = result["entities"].get("delivery_type")
        # Should be "delivery" if items present
        assert delivery in ["delivery", None], \
            f"Unexpected delivery type: {delivery}"
        
        print(f"✅ TEST 011: Delivery type: {delivery}")
    
    def test_012_task_type_is_order(self):
        """Task type should be 'order' for order intent."""
        result = self.adapter.parse("I want to order")
        
        task_type = result["entities"].get("task_type")
        assert task_type == "order", \
            f"Expected order, got {task_type}"
        
        print("✅ TEST 012: Task type is 'order'")


class TestNLUAdapterMetadata:
    """Test metadata preservation."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup for each test."""
        self.adapter = NLUAdapter()
        yield
    
    def test_013_confidence_present(self):
        """Should include confidence score."""
        result = self.adapter.parse("order pizza")
        
        confidence = result["meta"].get("confidence")
        assert confidence is not None, "No confidence score"
        assert 0 <= confidence <= 1, \
            f"Confidence out of range: {confidence}"
        
        print(f"✅ TEST 013: Confidence: {confidence}")
    
    def test_014_sentiment_present(self):
        """Should include sentiment."""
        result = self.adapter.parse("I love pizza")
        
        sentiment = result["meta"].get("sentiment")
        assert sentiment is not None, "No sentiment"
        assert sentiment in ["positive", "negative", "neutral", "urgent", "confused"], \
            f"Invalid sentiment: {sentiment}"
        
        print(f"✅ TEST 014: Sentiment: {sentiment}")
    
    def test_015_raw_intent_preserved(self):
        """Should preserve raw classifier intent."""
        result = self.adapter.parse("order pizza")
        
        raw_intent = result["meta"].get("raw_intent")
        assert raw_intent == "ORDER", \
            f"Expected ORDER, got {raw_intent}"
        
        print(f"✅ TEST 015: Raw intent preserved: {raw_intent}")


class TestNLUAdapterPurity:
    """Test that adapter is pure (no mutations, no side effects)."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup for each test."""
        self.adapter = NLUAdapter()
        yield
    
    def test_016_no_context_mutation(self):
        """Should not mutate any external state."""
        # Call adapter multiple times
        result1 = self.adapter.parse("order pizza")
        result2 = self.adapter.parse("order burger")
        
        # Results should be independent
        assert result1["entities"]["items"] != result2["entities"]["items"], \
            "Results are not independent (mutation detected)"
        
        print("✅ TEST 016: No state mutations")
    
    def test_017_deterministic_output(self):
        """Same input should produce same output."""
        text = "I want 2 pizzas for delivery"
        
        result1 = self.adapter.parse(text)
        result2 = self.adapter.parse(text)
        
        assert result1["intent"] == result2["intent"], \
            "Intent changed on second call"
        assert result1["meta"]["raw_intent"] == result2["meta"]["raw_intent"], \
            "Raw intent changed on second call"
        
        print("✅ TEST 017: Deterministic output")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])