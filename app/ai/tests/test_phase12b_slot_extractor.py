"""
Phase 12B — Slot Extractor Tests.

Three tests covering slot extraction and schema validation.
"""

from app.ai.slot_extractor import extract_slots


def test_12b_1_food_delivery_extraction():
    """
    Food domain — delivery intent extracted correctly.
    """
    result = extract_slots("i want food delivery", "start_task", "food")
    assert result.get("domain") == "food"
    assert result.get("delivery_type") == "delivery"


def test_12b_2_shoes_size_color_extraction():
    """
    Shoes domain — size and color extracted correctly.
    """
    result = extract_slots("size 9 black shoes", "start_task", "shoes")
    assert result.get("domain") == "shoes"
    assert result.get("size") == "9"
    assert result.get("color") == "black"


def test_12b_3_unknown_keys_dropped():
    """
    Unknown keys must be dropped — LLM hallucination protection.
    Only schema-allowed keys pass through.
    """
    from app.ai.slot_extractor import _validate
    raw_slots = {
        "domain": "food",
        "delivery_type": "delivery",
        "hallucinated_key": "bad_value",
        "another_fake": 123,
    }
    validated = _validate(raw_slots, domain="food")
    assert "hallucinated_key" not in validated
    assert "another_fake" not in validated
    assert validated.get("domain") == "food"
    assert validated.get("delivery_type") == "delivery"