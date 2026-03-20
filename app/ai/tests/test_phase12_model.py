"""
Phase 12 — Model Integration Tests.

Two tests covering model path via patch.object on module-level variables.
ENABLE_LLM is read at import time — env var patching has no effect.
patch.object on module attribute is the correct approach.
"""

from unittest.mock import patch
from app.ai.intent_map import VALID_INTENTS
import app.ai.parser as parser_module
import app.ai.model_loader as model_loader_module


def test_12_1_model_present_enable_llm_returns_valid_intent():
    """
    ENABLE_LLM=true + model present → prediction returned from model.
    Result must have valid intent from VALID_INTENTS.
    No exception raised.
    """
    with patch.object(parser_module, "ENABLE_LLM", True):
        result = parser_module.parse("i want food")

    assert isinstance(result, dict)
    assert "intent" in result
    assert "entities" in result
    assert result["intent"] in VALID_INTENTS
    # No exception — guaranteed


def test_12_2_model_missing_enable_llm_fallback_no_error():
    """
    ENABLE_LLM=true + model missing → fallback, no exception raised.
    Result must be valid dict with intent and entities.
    """
    with patch.object(parser_module, "ENABLE_LLM", True), \
         patch.object(model_loader_module, "_model_loaded", False), \
         patch.object(model_loader_module, "_model", None):
        result = parser_module.parse("some completely unknown phrase xyz")

    assert isinstance(result, dict)
    assert "intent" in result
    assert "entities" in result
    # No exception — fallback guaranteed