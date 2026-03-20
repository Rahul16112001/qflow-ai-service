"""
Tests for ItemResolver — isolated, network-free, deterministic.

Mock CatalogService used — no HTTP calls.
"""

import pytest
from unittest.mock import MagicMock
from app.core.catalog.item_resolver import ItemResolver
from app.core.catalog.models import ProductCandidate


# ─── Helpers ────────────────────────────────────────────────

def make_candidate(product_id, product_name, price, availability=True):
    return ProductCandidate(
        shop_id="test_shop",
        product_id=product_id,
        product_name=product_name,
        price=price,
        rating=4.0,
        distance_km=1.0,
        estimated_delivery_time=20,
        availability=availability
    )


def make_resolver(candidates_map: dict) -> ItemResolver:
    """
    candidates_map: {product_name_query: [ProductCandidate, ...]}
    CatalogService.get_candidates_by_shop returns list based on product_name.
    """
    mock_catalog = MagicMock()

    def get_candidates_by_shop(shop_id, product_name=None):
        if product_name is None:
            return []
        return candidates_map.get(product_name.lower(), [])

    mock_catalog.get_candidates_by_shop.side_effect = get_candidates_by_shop
    return ItemResolver(mock_catalog)


# ─── Tests ───────────────────────────────────────────────────

def test_1_happy_path_resolves_correctly():
    """Single item, no hints. Confirm all fields correct."""
    resolver = make_resolver({
        "burger": [make_candidate("burger_0", "burger - Regular", 50.0)]
    })
    resolved, unresolved, catalog_available = resolver.resolve("test_shop", [
        {"name": "burger", "quantity": 2}
    ])
    assert len(resolved) == 1
    assert resolved[0]["item_id"] == "burger_0"
    assert resolved[0]["name"] == "burger - Regular"
    assert resolved[0]["price"] == 50.0
    assert resolved[0]["quantity"] == 2
    assert unresolved == []


def test_2_unresolved_item_not_in_catalog():
    """Item not in catalog goes to unresolved."""
    resolver = make_resolver({})
    resolved, unresolved, catalog_available = resolver.resolve("test_shop", [
        {"name": "wings", "quantity": 1}
    ])
    assert resolved == []
    assert "wings" in unresolved


def test_3_price_hint_selects_closest_variant():
    """price_hint=40 selects cheapest variant."""
    resolver = make_resolver({
        "burger": [
            make_candidate("burger_2", "burger - Small", 40.0),
            make_candidate("burger_0", "burger - Regular", 50.0),
            make_candidate("burger_1", "burger - Large", 70.0),
        ]
    })
    resolved, unresolved, catalog_available = resolver.resolve("test_shop", [
        {"name": "burger", "quantity": 1, "price_hint": 40.0}
    ])
    assert len(resolved) == 1
    assert resolved[0]["price"] == 40.0
    assert unresolved == []


def test_4_variant_hint_selects_by_name_match():
    """variant_hint=large selects burger - Large."""
    resolver = make_resolver({
        "burger": [
            make_candidate("burger_0", "burger - Regular", 50.0),
            make_candidate("burger_1", "burger - Large", 70.0),
        ]
    })
    resolved, unresolved, catalog_available = resolver.resolve("test_shop", [
        {"name": "burger", "quantity": 1, "variant_hint": "large"}
    ])
    assert len(resolved) == 1
    assert "Large" in resolved[0]["name"]
    assert unresolved == []


def test_5_default_picks_first_available():
    """No hints — first available candidate returned."""
    resolver = make_resolver({
        "burger": [
            make_candidate("burger_0", "burger - Regular", 50.0),
            make_candidate("burger_1", "burger - Large", 70.0),
        ]
    })
    resolved, unresolved, catalog_available = resolver.resolve("test_shop", [
        {"name": "burger", "quantity": 1}
    ])
    assert len(resolved) == 1
    assert resolved[0]["item_id"] == "burger_0"
    assert unresolved == []


def test_6_unavailable_item_goes_to_unresolved():
    """All candidates unavailable — item goes to unresolved."""
    resolver = make_resolver({
        "burger": [
            make_candidate("burger_0", "burger - Regular", 50.0, availability=False),
            make_candidate("burger_1", "burger - Large", 70.0, availability=False),
        ]
    })
    resolved, unresolved, catalog_available = resolver.resolve("test_shop", [
        {"name": "burger", "quantity": 1}
    ])
    assert resolved == []
    assert "burger" in unresolved


def test_7_invalid_input_guard_none():
    """raw_items=None returns ([], [], True) without raising."""
    resolver = make_resolver({})
    resolved, unresolved, catalog_available = resolver.resolve("test_shop", None)
    assert resolved == []
    assert unresolved == []
    assert catalog_available is True

def test_8_duplicate_unresolved_not_added_twice():
    """Same unresolved item appears only once."""
    resolver = make_resolver({})
    resolved, unresolved, catalog_available = resolver.resolve("test_shop", [
        {"name": "wings", "quantity": 1},
        {"name": "wings", "quantity": 2},
    ])
    assert resolved == []
    assert unresolved.count("wings") == 1


def test_9_multiple_items_mixed_resolved_unresolved():
    """One valid item + one not in catalog — correct split."""
    resolver = make_resolver({
        "burger": [make_candidate("burger_0", "burger - Regular", 50.0)]
    })
    resolved, unresolved, catalog_available = resolver.resolve("test_shop", [
        {"name": "burger", "quantity": 2},
        {"name": "wings", "quantity": 1},
    ])
    assert len(resolved) == 1
    assert resolved[0]["item_id"] == "burger_0"
    assert "wings" in unresolved

def test_10_catalog_unreachable_returns_not_available():
    """get_candidates_by_shop returns None — catalog unreachable signal."""
    mock_catalog = MagicMock()
    mock_catalog.get_candidates_by_shop.return_value = None
    resolver = ItemResolver(mock_catalog)

    resolved, unresolved, catalog_available = resolver.resolve("test_shop", [
        {"name": "burger", "quantity": 1}
    ])
    assert resolved == []
    assert unresolved == []
    assert catalog_available is False    