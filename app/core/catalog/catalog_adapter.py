"""
app/core/catalog/catalog_adapter.py
CatalogAdapter — Product Data Retrieval Interface

Abstracts product data source (seeded → HTTP backend).

Responsibility:
- Fetch raw product data from source
- Return ProductCandidate objects
- No matching logic
- No filtering logic

Layer boundary:
HTTP/DB ↔ CatalogAdapter ↔ CatalogService
"""

from abc import ABC, abstractmethod
from typing import List, Optional

from app.core.catalog.models import ProductCandidate


class CatalogAdapter(ABC):
    """
    Abstract interface for product data retrieval.
    
    Implementations:
    - InMemoryCatalogAdapter (current: seeded shops)
    - HTTPCatalogAdapter (future: JS backend API)
    """

    @abstractmethod
    def get_products(self, shop_id: str) -> List[ProductCandidate]:
        """
        Get all products from a shop.
        
        Args:
            shop_id: Shop identifier
            
        Returns:
            List[ProductCandidate]
        """
        raise NotImplementedError

    @abstractmethod
    def get_product(self, shop_id: str, product_id: str) -> Optional[ProductCandidate]:
        """
        Get single product from specific shop.
        
        Args:
            shop_id: Shop identifier
            product_id: Product identifier
            
        Returns:
            ProductCandidate if found, None if not
        """
        raise NotImplementedError


__all__ = ["CatalogAdapter"]