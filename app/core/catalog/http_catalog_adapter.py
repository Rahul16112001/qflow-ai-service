"""
app/core/catalog/http_catalog_adapter.py
HTTPCatalogAdapter — Real Shop API Integration

Fetches product data from Express.js backend via HTTP.

Responsibility:
- Call /internal/shops/:shopId/products endpoint
- Convert JSON response to ProductCandidate objects
- Handle failures gracefully (return empty list)
- No retry logic
- No caching
- No ranking logic
- Pure data fetch

Layer boundary:
Express Backend ↔ HTTPCatalogAdapter ↔ CatalogService → DecisionIntegration
"""

from typing import List, Optional
import httpx
from app.config import config

from app.core.catalog.catalog_adapter import CatalogAdapter
from app.core.catalog.models import ProductCandidate
from app.core.resilience.circuit_breaker import CircuitBreaker, CircuitOpenError
import logging

logger = logging.getLogger("http_catalog_adapter")


class HTTPCatalogAdapter(CatalogAdapter):
    """
    HTTP adapter for fetching product data from Express.js backend.
    
    Implements CatalogAdapter interface for polymorphic DI.
    
    Real implementation that calls Express.js /internal endpoint.
    Graceful failure: If HTTP fails, returns empty list (engine continues).
    
    Shop-mode only: Single shop queries.
    Marketplace search not supported in this adapter.
    """
    
    def __init__(self, base_url: str, internal_api_key: str):
        """
        Initialize HTTP adapter.
        
        Args:
            base_url: Base URL of Express backend (e.g., "http://localhost:5001")
            internal_api_key: API key for /internal routes
            
        Example:
            adapter = HTTPCatalogAdapter(
                base_url="http://localhost:5001",
                internal_api_key="qflow-internal-secret-key-2024"
            )
        """
        self.base_url = base_url.rstrip('/')
        self.internal_api_key = internal_api_key
        self.timeout = 5.0  # 5 second timeout

        self._breaker = CircuitBreaker(
            name="catalog",
            failure_threshold=config.CIRCUIT_BREAKER_THRESHOLD,
            open_duration=config.CIRCUIT_BREAKER_OPEN_DURATION
        )
    
    def get_products(self, shop_id: str) -> List[ProductCandidate]:
        try:
            return self._breaker.call(self._fetch_products, shop_id)
        except CircuitOpenError:
            logger.warning("catalog circuit open — returning []")
            return []

    def _fetch_products(self, shop_id: str) -> List[ProductCandidate]:

        """
        Fetch all products from a shop via HTTP.
        
        Args:
            shop_id: Shop ID
            
        Returns:
            List[ProductCandidate] from HTTP response
            Empty list if HTTP fails or shop not found
            
        Graceful failure:
        - 404 (shop not found) → return []
        - 403 (shop inactive) → return []
        - 401 (bad key) → return []
        - Network error → return []
        - Timeout → return []
        """
        
        try:
            # Build URL
            print(f"🔵 Fetching products from backend for shop: {shop_id}") 
            url = f"{self.base_url}/internal/shops/{shop_id}/products"
            
            # Build headers
            headers = {
                "x-internal-key": self.internal_api_key,
                "Content-Type": "application/json"
            }
            
            # Make HTTP call
            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(url, headers=headers)
            
            # Handle HTTP errors gracefully
            if response.status_code != 200:
                # 404, 403, 401, 5xx — catalog unreachable, return None
                return None
            
            # Parse JSON response
            data = response.json()
            
            # Extract products array
            products_data = data.get("products", [])
            
            # Convert to ProductCandidate objects
            candidates = []
            for product_data in products_data:
                candidate = ProductCandidate(
                    shop_id=data.get("shop_id", shop_id),
                    product_id=product_data.get("product_id"),
                    product_name=product_data.get("name"),
                    price=float(product_data.get("price", 0)),
                    rating=0,  # Not provided by backend endpoint
                    distance_km=0,  # Not provided by backend endpoint
                    estimated_delivery_time=float(product_data.get("prep_time", 0)),
                    availability=product_data.get("available", True)
                )
                candidates.append(candidate)
            
            return candidates
        
        except Exception as e:
            # Network error, timeout, JSON parse error, etc.
            print(f"⚠️ HTTPCatalogAdapter error for shop {shop_id}: {str(e)}")
            return []
    
    def get_product(self, shop_id: str, product_id: str) -> Optional[ProductCandidate]:
        """
        Get single product from shop.
        
        Args:
            shop_id: Shop ID
            product_id: Product ID (format: menuitem_variantindex)
            
        Returns:
            ProductCandidate if found, None otherwise
            
        Implementation:
        Fetches all products, finds matching product_id.
        (Could be optimized with dedicated endpoint later)
        """
        
        try:
            # Fetch all products for shop
            products = self.get_products(shop_id)
            
            # Find matching product
            for product in products:
                if product.product_id == product_id:
                    return product
            
            # Not found
            return None
        
        except Exception as e:
            # Error during search
            print(f"⚠️ HTTPCatalogAdapter error finding product {product_id}: {str(e)}")
            return None
    
    def get_shop_metadata(self, shop_id: str) -> Optional[dict]:
        """
        Get shop metadata.
        
        Note: Shop-mode integration does not support full metadata.
        Backend /internal endpoint only returns shop_id and shop_name.
        
        Args:
            shop_id: Shop ID
            
        Returns:
            None (not implemented for HTTP adapter in shop-mode)
        """
        
        # Shop-mode integration does not require metadata
        # Backend endpoint doesn't provide rating, location, distance
        # Returning None is correct behavior
        return None
    
    def list_shops(self, domain: str) -> List[str]:
        """
        List all shops in domain.
        
        Args:
            domain: Domain name (food, shoes, etc.)
            
        Returns:
            Empty list (not supported in shop-mode)
            
        Note:
        Marketplace mode not supported in shop-mode integration.
        This adapter is for single-shop queries only.
        """
        
        # Marketplace search not supported
        # Would require separate GET /internal/domains/{domain}/shops endpoint
        # Shop-mode only supports direct shop_id queries
        return []


__all__ = ["HTTPCatalogAdapter"]