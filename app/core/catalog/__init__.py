"""
Layer 9.5 — Catalog Infrastructure

Marketplace data source layer.
Read-only. Stateless. Deterministic.

Provides answer to: "Who can execute this order?"
"""
"""Catalog tests."""

from app.core.catalog.catalog_service import CatalogService
from app.core.catalog.models import ProductCandidate, ShopInfo
from app.core.catalog.shop_registry import InMemoryShopRegistry, ShopRegistry

__all__ = [
    "ProductCandidate",
    "ShopInfo",
    "ShopRegistry",
    "InMemoryShopRegistry",
    "CatalogService",
]