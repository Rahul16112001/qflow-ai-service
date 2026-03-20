"""
app/ai/parser.py
Intent Parser — Phase 12A.

Translates raw user text → {intent, entities}.
Rules-based layer only. LLM stub present, wired in Phase 12B.

Never raises. Always returns engine-safe output.
"""

import os
import logging
from app.metrics.timing import timed_block
from app.events.event_emitter import emit

from app.ai.intent_map import VALID_INTENTS, RULES
from app.ai.slot_extractor import extract_slots

from app.config import config
ENABLE_LLM = config.ENABLE_LLM

logger = logging.getLogger(__name__)


def parse(raw_text: str) -> dict:
    raw_text = raw_text.strip().lower()

    with timed_block("parser") as t:
        parser_used = "rules"
        result = _try_rules(raw_text)
        if result:
            logger.debug("parser_used=rules intent=%s", result["intent"])
        elif ENABLE_LLM:
            parser_used = "model"
            try:
                result = _try_model(raw_text)
                if result:
                    logger.debug("parser_used=model intent=%s", result["intent"])
            except Exception:
                logger.warning("parser_used=model_error falling back")
                result = None
        if not result:
            parser_used = "fallback"
            logger.warning("parser_used=fallback raw_text=%s", raw_text)
            result = _fallback(raw_text)

        intent = result["intent"]
        # Only extract slots for intents that allow slot mutation
        # Control intents (confirm, cancel) must be atomic — no slot extraction
        if intent in {"start_task", "provide_info", "unknown"}:
            domain = result.get("entities", {}).get("domain")
            extracted = extract_slots(raw_text, intent, domain)
            result["entities"] = {**result.get("entities", {}), **extracted}

        # Shop choice extraction — only for provide_info
        # Runs after slot extraction — does not interfere with item slots
        if intent == "provide_info":
            shop_choice = _extract_shop_choice(raw_text)
            if shop_choice is not None:
                entities = result.setdefault("entities", {})
                entities["shop_choice"] = shop_choice

        # Upgrade unknown → provide_info only if real slot data exists (not domain-only)
        # Domain-only entities are not slot mutations — they are context signals
        if (
            result["intent"] == "unknown"
            and result["entities"]
            and any(k for k in result["entities"] if k != "domain")
        ):
            result["intent"] = "provide_info"

    emit(
        tenant_id="_system",
        user_id="_system",
        event_type="PARSER_RESULT",
        payload={
            "parser_used": parser_used,
            "intent": result["intent"],
            "latency_ms": t["ms"],
        },
    )

    return result


def _try_rules(text: str) -> dict | None:
    """Match text against known patterns. Returns engine-safe dict or None."""
    if text in VALID_INTENTS:
        return {"intent": text, "entities": {}}
    for signals, intent in RULES:
        for signal in signals:
            if text == signal:
                return {"intent": intent, "entities": {}}
    return None


def _try_model(text: str) -> dict | None:
    """Local model classification — wired to trained intent model."""
    from app.ai.model_loader import predict_intent
    intent = predict_intent(text)
    if intent:
        return {"intent": intent, "entities": {}}
    return None


def _fallback(text: str) -> dict:
    """Fallback — unknown intent, no fabricated data."""
    return {"intent": "unknown", "entities": {}}

def _extract_shop_choice(text: str):
    """
    Extract shop selection from user input.

    Returns:
        1 / 2 / 3 for numeric or ordinal responses
        None otherwise

    Shop name fallback handled in _handle_shop_selection — not here.
    Parser only detects numeric/ordinal selection.
    """
    text = text.strip().lower()

    if text in ("1", "pehla", "first", "pahla"):
        return 1
    if text in ("2", "doosra", "second"):
        return 2
    if text in ("3", "teesra", "third"):
        return 3

    return None

def _merge_slots(base: dict, extracted: dict) -> dict:
    """Merge extracted slots into base entities. Extracted takes precedence."""
    return {**base, **extracted}

def _extract_entities(text: str) -> dict:
    """Basic entity extraction from text."""
    entities = {}
    if "food" in text:
        entities["domain"] = "food"
    elif "shoe" in text or "shoes" in text:
        entities["domain"] = "shoes"
    return entities