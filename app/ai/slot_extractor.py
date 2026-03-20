"""
Slot Extractor — Phase 12B.

Pure, stateless, validated slot extraction from raw text.
Rule-based first. LLM stub present, wired in future phase.
Never raises. Always returns validated dict.

Contract:
    - Only returns keys in domain schema or GLOBAL_SLOTS
    - Never mutates engine state directly
    - Deterministic when ENABLE_LLM=false
    - Partial extraction is valid — empty dict is acceptable
    - Unknown catalog items returned as invalid_items (never silently dropped)

Catalog policy (Strict — Policy A):
    - Catalog is scanned directly — no generic word sweep
    - Invalid items only flagged via quantity+word or want/need/add+noun patterns
    - Domain inferred from catalog match — never from "food" in text
"""

import re
import logging
from app.ai.slot_schema import SLOT_SCHEMAS, GLOBAL_SLOTS, FOOD_CATALOG
from app.config import config

ENABLE_LLM = config.ENABLE_LLM
logger = logging.getLogger(__name__)

# Word-to-number map for quantity extraction
WORD_QUANTITIES = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3,
    "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10,
    # Hinglish direct number words — contextual Hinglish handled by LLM in Phase 12B
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5,
    "chhe": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
}

# Quantity pattern — digits or word numbers
QTY_PATTERN = r"(\d+|" + "|".join(WORD_QUANTITIES.keys()) + r")"

# Intent verbs — nouns following these are item candidates
INTENT_VERBS = {"want", "need", "add", "order", "get", "have", "give"}

# Delivery-related words — never flagged as invalid items
DELIVERY_WORDS = {"delivery", "deliver", "pickup", "takeaway", "dine"}


def extract_slots(raw_text: str, intent: str, domain: str = None) -> dict:
    """
    Extract slots from raw text.
    Returns validated dict with only schema-allowed keys.
    """
    raw_text = raw_text.strip().lower()
    slots = _try_rules(raw_text, intent, domain)

    if ENABLE_LLM and not slots:
        slots = _try_model(raw_text, intent, domain) or {}

    effective_domain = domain or slots.get("domain")
    return _validate(slots, effective_domain)


def _try_rules(text: str, intent: str, domain: str = None) -> dict:
    """
    Rule-based slot extraction.
    Catalog-first — never scans generic words.
    """
    slots = {}
    effective_domain = domain
    catalog_set = set(FOOD_CATALOG)

    # Echo domain back into slots if explicitly passed
    if domain:
        slots["domain"] = domain

    # Step 1: Catalog-first item scanning
    # Only triggered for food domain (explicit or inferred from matches)
    if effective_domain == "food" or effective_domain is None:

        item_accumulator = {}
        for item in sorted(FOOD_CATALOG, key=len, reverse=True):
            pattern = rf"\b({re.escape(item)}s?)\b"
            for match in re.finditer(pattern, text):
                if effective_domain is None:
                    effective_domain = "food"
                    slots["domain"] = "food"
                quantity = _extract_quantity_before(text, match.start())
                if item in item_accumulator:
                    item_accumulator[item] += quantity
                else:
                    item_accumulator[item] = quantity

        if item_accumulator:
            slots["items"] = [{"name": k, "quantity": item_accumulator[k]} for k in sorted(item_accumulator.keys())]

    # Step 2: Invalid item detection
    # Only flag when pattern resembles item request — never scan all words
    if effective_domain == "food" or effective_domain is None:
        invalid_items = []
        # Pattern A: quantity + word — e.g. "2 sushi", "three tacos"
        qty_noun_pattern = QTY_PATTERN + r"\s+(\w+)"
        for match in re.finditer(qty_noun_pattern, text):
            noun = match.group(2).lower()
            # Safe depluralize — only if singular exists in catalog
            singular = noun[:-1] if noun.endswith("s") and noun[:-1] in catalog_set else noun
            if (
                singular not in catalog_set
                and noun not in catalog_set
                and noun not in DELIVERY_WORDS
                and not noun.isdigit()
            ):
                if noun not in invalid_items:
                 invalid_items.append(noun)

        # Pattern B: intent verb + noun — e.g. "want sushi", "add tacos"
        verb_noun_pattern = r"\b(" + "|".join(INTENT_VERBS) + r")\s+(\w+)"
        for match in re.finditer(verb_noun_pattern, text):
            noun = match.group(2).lower()
            singular = noun[:-1] if noun.endswith("s") and noun[:-1] in catalog_set else noun
            if (
                singular not in catalog_set
                and noun not in catalog_set
                and noun not in DELIVERY_WORDS
                and noun not in {"food", "something", "anything", "me", "to"}
                and noun not in invalid_items
                and not noun.isdigit()
            ):
                invalid_items.append(noun)

        # Pattern C: single word input
        words = text.split()
        if len(words) == 1:
            noun = words[0][:-1] if words[0].endswith("s") and words[0][:-1] in catalog_set else words[0]
            if (
                noun not in catalog_set
                and not noun.isdigit()
                and noun not in DELIVERY_WORDS
                and noun not in invalid_items
            ):
                invalid_items.append(noun)

        # Set invalid_items after ALL patterns complete
        if invalid_items:
            if effective_domain is None:
                # NOTE: Domain inference from invalid item detection is allowed only because
                # current production deployment is single-domain (food).
                # If multi-domain support is introduced, this inference must be removed.
                # In multi-domain: domain must come from explicit slot, valid catalog match,
                # or prior session domain — never from invalid detection alone.
                effective_domain = "food"
                slots["domain"] = "food"
            slots["invalid_items"] = invalid_items

     # Step 3: Delivery type
        if "delivery" in text or "deliver" in text:
            slots["delivery_type"] = "delivery"
        elif "pickup" in text or "pick up" in text:
            slots["delivery_type"] = "pickup"
        elif "dine in" in text or "dine-in" in text:
            slots["delivery_type"] = "dine_in"

        # Step 4: Scheduled time — extract raw phrase, never compute timestamp here
        # Timestamp conversion happens in orchestrator via time_parser.parse_time()
        scheduling_patterns = [
            r'\d+\s*(?:minute?s?|min)\s*baad',   # "30 min baad"
            r'\d+\s*ghante?\s*baad',               # "2 ghante baad"
            r'kal\s+\w+\s+\d{1,2}\s*baje',        # "kal subah 9 baje"
            r'aaj\s+\w+\s+\d{1,2}\s*baje',        # "aaj shaam 6 baje"
            r'\d{1,2}:\d{2}\s*pe',                 # "8:15 pe"
            r'\d{1,2}\s*baje',                     # "7 baje"
        ]
        for pattern in scheduling_patterns:
            match = re.search(pattern, text)
            if match:
                slots["scheduled_time_text"] = match.group(0).strip()
                break

    # Step 5: Shoes
    if effective_domain == "shoes":
        for size in ["6", "7", "8", "9", "10", "11", "12"]:
            if f"size {size}" in text or f"size{size}" in text:
                slots["size"] = size
                break
        for color in ["black", "white", "red", "blue", "green"]:
            if color in text:
                slots["color"] = color
                break

    return slots


def _extract_quantity_before(text: str, item_start: int) -> int:
    """
    Look left of item match for a quantity word or digit.
    Returns 1 if none found.
    """
    prefix = text[:item_start].strip()
    match = re.search(QTY_PATTERN + r"\s*$", prefix)
    if match:
        token = match.group(1)
        if token.isdigit():
            return int(token)
        return WORD_QUANTITIES.get(token, 1)
    return 1


def _try_model(text: str, intent: str, domain: str = None) -> dict | None:
    """Local model slot extraction stub — future phase wires implementation."""
    return None


def _validate(slots: dict, domain: str = None) -> dict:
    """
    Validate extracted slots against domain schema.
    Only allowed keys pass through. Unknown keys dropped silently.
    Values stripped if string.
    """
    allowed_keys = set(GLOBAL_SLOTS)
    if domain and domain in SLOT_SCHEMAS:
        allowed_keys |= set(SLOT_SCHEMAS[domain].keys())
    else:
        for schema in SLOT_SCHEMAS.values():
            allowed_keys |= set(schema.keys())

    validated = {}
    for key, val in slots.items():
        if key not in allowed_keys:
            logger.warning("slot_extractor: dropping unknown key=%s", key)
            continue
        if isinstance(val, str):
            val = val.strip().lower()
        validated[key] = val

    return validated