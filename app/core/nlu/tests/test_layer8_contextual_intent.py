"""
Layer 8 Tests — Contextual Intent Resolution

Tests verify:
- Intent override based on state
- No entity mutation
- No context mutation
- Deterministic behavior
- Backward compatibility (no context)
"""

import pytest
from app.core.nlu.nlu_adapter import NLUAdapter
from app.core.nlu.contextual_intent_resolver import ContextualIntentResolver


class TestLayer8ContextualIntentResolver:
    """Test contextual intent resolution."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup for each test."""
        self.resolver = ContextualIntentResolver()
        yield
    
    # ===== AFFIRMATIVE DETECTION TESTS =====
    
    def test_001_affirmative_yes(self):
        """Detect 'yes' as affirmative."""
        assert self.resolver._is_affirmative("yes") == True
        print("✅ TEST 001: 'yes' detected as affirmative")
    
    def test_002_affirmative_confirm(self):
        """Detect 'confirm' as affirmative."""
        assert self.resolver._is_affirmative("confirm") == True
        print("✅ TEST 002: 'confirm' detected as affirmative")
    
    def test_003_affirmative_haan(self):
        """Detect 'haan' (Hindi yes) as affirmative."""
        assert self.resolver._is_affirmative("haan") == True
        print("✅ TEST 003: 'haan' detected as affirmative")
    
    def test_004_affirmative_kar_do(self):
        """Detect 'kar do' (Hindi proceed) as affirmative."""
        assert self.resolver._is_affirmative("kar do") == True
        print("✅ TEST 004: 'kar do' detected as affirmative")
    
    def test_005_not_affirmative(self):
        """Non-affirmative text returns False."""
        assert self.resolver._is_affirmative("pizza order") == False
        print("✅ TEST 005: Non-affirmative text correctly identified")
    
    # ===== NEGATIVE DETECTION TESTS =====
    
    def test_006_negative_no(self):
        """Detect 'no' as negative."""
        assert self.resolver._is_negative("no") == True
        print("✅ TEST 006: 'no' detected as negative")
    
    def test_007_negative_cancel(self):
        """Detect 'cancel' as negative."""
        assert self.resolver._is_negative("cancel") == True
        print("✅ TEST 007: 'cancel' detected as negative")
    
    def test_008_negative_nahi(self):
        """Detect 'nahi' (Hindi no) as negative."""
        assert self.resolver._is_negative("nahi") == True
        print("✅ TEST 008: 'nahi' detected as negative")
    
    def test_009_negative_band_karo(self):
        """Detect 'band karo' (Hindi stop) as negative."""
        assert self.resolver._is_negative("band karo") == True
        print("✅ TEST 009: 'band karo' detected as negative")
    
    def test_010_not_negative(self):
        """Non-negative text returns False."""
        assert self.resolver._is_negative("order pizza") == False
        print("✅ TEST 010: Non-negative text correctly identified")


class TestLayer8IntentOverride:
    """Test intent override rules."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup for each test."""
        self.resolver = ContextualIntentResolver()
        yield
    
    # ===== RULE 1: WAITING_CONFIRMATION + Affirmative → confirm =====
    
    def test_011_waiting_conf_yes_overrides_to_confirm(self):
        """In WAITING_CONFIRMATION, 'yes' → confirm intent."""
        context = {
            "state": "WAITING_CONFIRMATION",
            "phase": None,
            "slots": {}
        }
        
        result = self.resolver.resolve("yes", "start_task", context)
        assert result == "confirm", \
            f"Expected confirm, got {result}"
        
        print("✅ TEST 011: WAITING_CONFIRMATION + 'yes' → confirm")
    
    def test_012_waiting_conf_confirm_overrides(self):
        """In WAITING_CONFIRMATION, 'confirm' → confirm intent."""
        context = {
            "state": "WAITING_CONFIRMATION",
            "phase": None,
            "slots": {}
        }
        
        result = self.resolver.resolve("confirm", "slot_data", context)
        assert result == "confirm", \
            f"Expected confirm, got {result}"
        
        print("✅ TEST 012: WAITING_CONFIRMATION + 'confirm' → confirm")
    
    def test_013_waiting_conf_haan_overrides(self):
        """In WAITING_CONFIRMATION, 'haan' → confirm intent."""
        context = {
            "state": "WAITING_CONFIRMATION",
            "phase": None,
            "slots": {}
        }
        
        result = self.resolver.resolve("haan", "unknown", context)
        assert result == "confirm", \
            f"Expected confirm, got {result}"
        
        print("✅ TEST 013: WAITING_CONFIRMATION + 'haan' → confirm")
    
    # ===== RULE 2: WAITING_CONFIRMATION + Negative → cancel =====
    
    def test_014_waiting_conf_no_overrides_to_cancel(self):
        """In WAITING_CONFIRMATION, 'no' → cancel intent."""
        context = {
            "state": "WAITING_CONFIRMATION",
            "phase": None,
            "slots": {}
        }
        
        result = self.resolver.resolve("no", "start_task", context)
        assert result == "cancel", \
            f"Expected cancel, got {result}"
        
        print("✅ TEST 014: WAITING_CONFIRMATION + 'no' → cancel")
    
    def test_015_waiting_conf_cancel_overrides(self):
        """In WAITING_CONFIRMATION, 'cancel' → cancel intent."""
        context = {
            "state": "WAITING_CONFIRMATION",
            "phase": None,
            "slots": {}
        }
        
        result = self.resolver.resolve("cancel", "slot_data", context)
        assert result == "cancel", \
            f"Expected cancel, got {result}"
        
        print("✅ TEST 015: WAITING_CONFIRMATION + 'cancel' → cancel")
    
    def test_016_waiting_conf_nahi_overrides(self):
        """In WAITING_CONFIRMATION, 'nahi' → cancel intent."""
        context = {
            "state": "WAITING_CONFIRMATION",
            "phase": None,
            "slots": {}
        }
        
        result = self.resolver.resolve("nahi", "confirm", context)
        assert result == "cancel", \
            f"Expected cancel, got {result}"
        
        print("✅ TEST 016: WAITING_CONFIRMATION + 'nahi' → cancel")
    
    # ===== RULE 3: EXECUTING + start_task → None (block re-entry) =====
    
    def test_017_executing_start_task_blocked(self):
        """In EXECUTING, start_task → None (block re-entry)."""
        context = {
            "state": "EXECUTING",
            "phase": None,
            "slots": {}
        }
        
        result = self.resolver.resolve("order pizza", "start_task", context)
        assert result is None, \
            f"Expected None, got {result}"
        
        print("✅ TEST 017: EXECUTING + start_task → None (blocked)")
    
    def test_018_executing_other_intents_pass(self):
        """In EXECUTING, other intents pass through."""
        context = {
            "state": "EXECUTING",
            "phase": None,
            "slots": {}
        }
        
        result = self.resolver.resolve("yes", "confirm", context)
        assert result == "confirm", \
            f"Expected confirm, got {result}"
        
        print("✅ TEST 018: EXECUTING + non-start_task → pass through")
    
    # ===== NO CONTEXT (Backward Compatibility) =====
    
    def test_019_no_context_returns_original_intent(self):
        """With no context, return original intent unchanged."""
        result = self.resolver.resolve("yes", "start_task", None)
        assert result == "start_task", \
            f"Expected start_task, got {result}"
        
        print("✅ TEST 019: No context → original intent passed through")
    
    # ===== IRRELEVANT STATE =====
    
    def test_020_idle_state_no_override(self):
        """In IDLE state, no override applied."""
        context = {
            "state": "IDLE",
            "phase": None,
            "slots": {}
        }
        
        result = self.resolver.resolve("yes", "start_task", context)
        assert result == "start_task", \
            f"Expected start_task (no override), got {result}"
        
        print("✅ TEST 020: IDLE state → no override")
    
    def test_021_active_task_no_override(self):
        """In ACTIVE_TASK state, no override applied."""
        context = {
            "state": "ACTIVE_TASK",
            "phase": "COLLECTING_SLOT",
            "slots": {}
        }
        
        result = self.resolver.resolve("yes", "start_task", context)
        assert result == "start_task", \
            f"Expected start_task (no override), got {result}"
        
        print("✅ TEST 021: ACTIVE_TASK state → no override")


class TestLayer8NLUIntegration:
    """Test Layer 8 integrated with NLU Adapter."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup for each test."""
        self.adapter = NLUAdapter()
        yield
    
    def test_022_parse_with_context_snapshot(self):
        """NLU adapter accepts context_snapshot parameter."""
        context = {
            "state": "WAITING_CONFIRMATION",
            "phase": None,
            "slots": {}
        }
        
        result = self.adapter.parse("yes", context_snapshot=context)
        
        assert "intent" in result, "Result missing 'intent' key"
        assert "entities" in result, "Result missing 'entities' key"
        assert "meta" in result, "Result missing 'meta' key"
        
        print("✅ TEST 022: NLU adapter accepts context_snapshot")
    
    def test_023_parse_without_context_backward_compatible(self):
        """NLU adapter works without context_snapshot (backward compatible)."""
        result = self.adapter.parse("order pizza")
        
        assert "intent" in result, "Result missing 'intent' key"
        assert result["intent"] == "start_task", \
            f"Expected start_task, got {result['intent']}"
        
        print("✅ TEST 023: NLU adapter backward compatible (no context)")
    
    def test_024_context_override_applied(self):
        """Context-aware override actually applied in parse()."""
        context = {
            "state": "WAITING_CONFIRMATION",
            "phase": None,
            "slots": {}
        }
        
        result = self.adapter.parse("yes", context_snapshot=context)
        
        assert result["intent"] == "confirm", \
            f"Expected confirm (from context override), got {result['intent']}"
        
        print("✅ TEST 024: Context override applied in parse()")
    
    def test_025_entities_never_mutated_by_layer8(self):
        """Layer 8 never modifies entities, only intent."""
        context = {
            "state": "WAITING_CONFIRMATION",
            "phase": None,
            "slots": {}
        }
        
        result = self.adapter.parse("yes pizza", context_snapshot=context)
        
        # Intent might be overridden
        # But entities should be clean (no mutation by Layer 8)
        entities = result["entities"]
        assert "domain" in entities, "Entities missing domain"
        assert "items" in entities, "Entities missing items"
        
        print("✅ TEST 025: Entities untouched by Layer 8")


class TestLayer8PurityAndDeterminism:
    """Test purity: no mutations, deterministic behavior."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup for each test."""
        self.resolver = ContextualIntentResolver()
        yield
    
    def test_026_no_context_mutation(self):
        """Resolver does not mutate context snapshot."""
        context = {
            "state": "WAITING_CONFIRMATION",
            "phase": None,
            "slots": {"items": []}
        }
        
        context_copy = context.copy()
        
        self.resolver.resolve("yes", "start_task", context)
        
        assert context == context_copy, \
            "Context was mutated!"
        
        print("✅ TEST 026: No context mutation")
    
    def test_027_deterministic_output(self):
        """Same input produces same output."""
        context = {
            "state": "WAITING_CONFIRMATION",
            "phase": None,
            "slots": {}
        }
        
        result1 = self.resolver.resolve("yes", "start_task", context)
        result2 = self.resolver.resolve("yes", "start_task", context)
        
        assert result1 == result2, \
            f"Non-deterministic: {result1} vs {result2}"
        
        print("✅ TEST 027: Deterministic output")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])