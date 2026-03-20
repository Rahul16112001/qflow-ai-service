"""
app/core/catalog/catalog_service.py
Layer 9.5 — Catalog Service

Main query interface for marketplace data.

Responsibilities:
- Query available products by domain and name
- Filter by availability
- Return ProductCandidate list for ranking/selection

🔒 RULES:
- Read-only (no mutations)
- Stateless (pure queries)
- Deterministic (same inputs → same outputs)
- No orchestrator/context/execution coupling

🔌 ADAPTER SUPPORT:
- Optional CatalogAdapter injection
- If adapter provided: delegates product fetch to adapter
- If no adapter: uses direct registry access (existing behavior)
- Behavior identical either way
"""

from typing import List, Mapping, Optional

from app.core.catalog.models import ProductCandidate
from app.core.catalog.shop_registry import ShopRegistry


class CatalogService:
    """
    Marketplace catalog query service.
    
    Single responsibility: Answer "Who can fulfill this order?"
    
    Does NOT:
    - Rank candidates (Layer 10 does)
    - Select candidate (execution layer does)
    - Mutate anything
    - Know about orchestrator/context
    
    Example (existing path — no adapter):
        registry = InMemoryShopRegistry()
        registry.seal()
        catalog = CatalogService(registry)
        candidates = catalog.get_candidates("food", "pizza")

    Example (adapter path):
        registry = InMemoryShopRegistry()
        registry.seal()
        adapter = InMemoryCatalogAdapter(registry)
        catalog = CatalogService(registry, adapter=adapter)
        candidates = catalog.get_candidates("food", "pizza")
    """
    
    # ⚠️ TRANSITIONAL: Used when no adapter injected
    # Replace when adapter path is fully wired
    _PRICE_MAP = {
        "prod_margherita": 250.0,
        "prod_pepperoni": 300.0,
        "prod_burger": 180.0,
        "prod_nike_air": 6500.0,
        "prod_adidas_run": 4500.0,
    }
    
    # ⚠️ TRANSITIONAL: Used when no adapter injected
    _UNAVAILABLE_PRODUCTS = {
        ("shop_pizza_02", "prod_margherita"),
        ("shop_shoes_02", "prod_nike_air"),
    }
    
    def __init__(
        self,
        shop_registry: ShopRegistry,
        adapter=None  # Optional[CatalogAdapter] — avoids circular import
    ):
        """
        Initialize catalog service.
        
        Args:
            shop_registry: ShopRegistry instance (injected dependency)
            adapter: Optional CatalogAdapter instance
                     If provided: product data fetched via adapter
                     If None: direct registry access (existing behavior)
        """
        self.shop_registry = shop_registry
        self._adapter = adapter
    
    def get_candidates(
        self,
        domain: str,
        product_name: str
    ) -> List[ProductCandidate]:
        """
        Get all product candidates for a query.
        
        ⚠️ BEHAVIOR:
        - Returns ALL matches (including unavailable=False)
        - Caller responsible for filtering if needed
        - First substring match per shop wins (deterministic)
        
        Args:
            domain: Domain to search (e.g., "food", "shoes")
            product_name: Product to find (e.g., "pizza")
            
        Returns:
            List[ProductCandidate] — all matches found
            Empty list if no matches or empty product_name
        """
        if not product_name.strip():
            return []
        
        shops = self.shop_registry.get_shops_by_domain(domain)
        
        if not shops:
            return []
        
        candidates = []
        
        for shop in shops:
            product_id = self._find_product_id(shop.products, product_name)
            
            if product_id is None:
                continue
            
            # ── ADAPTER PATH ──────────────────────────────
            if self._adapter is not None:
                candidate = self._adapter.get_product(shop.shop_id, product_id)
                if candidate is not None:
                    candidates.append(candidate)
            
            # ── DIRECT PATH (no adapter) ──────────────────
            else:
                actual_product_name = shop.products[product_id]
                candidate = ProductCandidate(
                    shop_id=shop.shop_id,
                    product_id=product_id,
                    product_name=actual_product_name,
                    price=self._get_product_price(shop.shop_id, product_id),
                    rating=shop.rating,
                    distance_km=shop.distance_km,
                    estimated_delivery_time=self._estimate_delivery_time(
                        shop.distance_km
                    ),
                    availability=self._check_availability(shop.shop_id, product_id)
                )
                candidates.append(candidate)
        
        return candidates
    
    def get_candidates_by_shop(self, shop_id: str, product_name: Optional[str] = None) -> List[ProductCandidate]:
        """
        Get all products available at a specific shop.
        
        Args:
            shop_id: Shop identifier
            
        Returns:
            List[ProductCandidate] — empty if shop not found
        """
        # ── ADAPTER PATH ──────────────────────────────
        if self._adapter is not None:
            products = self._adapter.get_products(shop_id)
            if products is None:
                return None  # Transport failure — pass through, do not reinterpret
            if product_name:
                return [p for p in products if product_name.lower() in p.product_name.lower()]
            return products
        
        # ── DIRECT PATH ───────────────────────────────
        shop = self.shop_registry.get_shop(shop_id)

        if shop is None:
            return []

        candidates = []

        for product_id, prod_name in shop.products.items():  # renamed: product_name → prod_name
            candidate = ProductCandidate(
                shop_id=shop.shop_id,
                product_id=product_id,
                product_name=prod_name,
                price=self._get_product_price(shop.shop_id, product_id),
                rating=shop.rating,
                distance_km=shop.distance_km,
                estimated_delivery_time=self._estimate_delivery_time(shop.distance_km),
                availability=self._check_availability(shop.shop_id, product_id)
            )
            candidates.append(candidate)

        if product_name:
            return [c for c in candidates if product_name.lower() in c.product_name.lower()]
        return candidates
    
    def filter_available(
        self,
        candidates: List[ProductCandidate]
    ) -> List[ProductCandidate]:
        """Filter candidates to only available products."""
        return [c for c in candidates if c.availability]
    
    def count_candidates_by_domain(self, domain: str) -> int:
        """Count total products available in domain."""
        shops = self.shop_registry.get_shops_by_domain(domain)
        total = 0
        for shop in shops:
            total += len(shop.products)
        return total
    
    # ──────────────────────────────────────────────────
    # Private helpers (direct path only — no adapter)
    # ⚠️ TRANSITIONAL: Delete when adapter path fully wired
    # ──────────────────────────────────────────────────
    
    def _find_product_id(
        self,
        products: Mapping[str, str],
        product_name: str
    ) -> Optional[str]:
        """Find product ID by name (case-insensitive substring match)."""
        product_name_lower = product_name.lower()
        for prod_id, prod_name in products.items():
            if product_name_lower in prod_name.lower():
                return prod_id
        return None
    
    def _get_product_price(self, shop_id: str, product_id: str) -> float:
        """
        ⚠️ TRANSITIONAL: Mock pricing.
        Delete when adapter returns full ProductCandidate.
        """
        return self._PRICE_MAP.get(product_id, 200.0)
    
    def _check_availability(self, shop_id: str, product_id: str) -> bool:
        """
        ⚠️ TRANSITIONAL: Mock availability.
        Delete when adapter returns full ProductCandidate.
        """
        return (shop_id, product_id) not in self._UNAVAILABLE_PRODUCTS
    
    def _estimate_delivery_time(self, distance_km: float) -> int:
        """
        ⚠️ TRANSITIONAL: Mock delivery time.
        Delete when adapter returns full ProductCandidate.
        """
        return int(min(10.0 + (distance_km * 2.0), 120.0))


__all__ = ["CatalogService"]