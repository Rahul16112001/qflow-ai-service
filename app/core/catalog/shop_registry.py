"""
app/core/catalog/shop_registry.py
Layer 9.5 — Shop Registry Interface

Abstract contract for shop storage and retrieval.
Enables swapping implementation (in-memory → DB) without changing dependents.

Registration allowed during system setup phase only.
After initialization, registry must be treated as read-only.
"""

from abc import ABC, abstractmethod
from types import MappingProxyType
from typing import Dict, List, Mapping, Optional

from app.core.catalog.models import ShopInfo


class ShopRegistry(ABC):
    """
    Abstract interface for shop data storage.
    
    Layer 6 abstraction pattern applied to catalog layer.
    
    Responsibilities:
    - Store shop information (bootstrap phase)
    - Query shops by domain
    - Retrieve shop by ID
    - Retrieve shop products
    
    🔒 CONTRACT RULES:
    - Registration allowed during system setup phase only
    - After initialization, registry must be sealed
    - All query methods return immutable data
    - No side effects in query methods
    - Deterministic results
    
    Example:
        registry = InMemoryShopRegistry()
        
        # Register shops (bootstrap phase)
        registry.register_shop(
            shop_id="shop_pizza_01",
            shop_name="Pizza Palace",
            domain="food",
            location="Sector 62, Noida",
            rating=4.5,
            products={"prod_margherita": "Margherita Pizza"},
            distance_km=2.5
        )
        
        # Seal registry
        registry.seal()
        
        # Query shops (read-only phase)
        shops = registry.get_shops_by_domain("food")
        shop = registry.get_shop("shop_pizza_01")
        products = registry.get_shop_products("shop_pizza_01")
    """
    
    @abstractmethod
    def register_shop(
        self,
        shop_id: str,
        shop_name: str,
        domain: str,
        location: str,
        rating: float,
        products: Mapping[str, str],
        distance_km: float
    ) -> None:
        """
        Register a new shop.
        
        ⚠️ BOOTSTRAP PHASE ONLY:
        - Called during system initialization
        - NOT called by orchestrator during runtime
        - Registry must be sealed after bootstrap
        
        Args:
            shop_id: Unique shop identifier
            shop_name: Human-readable shop name
            domain: Domain (e.g., "food", "shoes")
            location: Shop location
            rating: Shop rating (0.0 to 5.0)
            products: Immutable mapping of product_id → product_name
                      (Implementation MUST wrap dict in MappingProxyType 
                       before passing to ShopInfo constructor)
            distance_km: Distance from default location
            
        Raises:
            ValueError: If shop_id already exists, rating out of range, or distance negative
            RuntimeError: If registry is sealed
        """
        pass
    
    @abstractmethod
    def seal(self) -> None:
        """
        Seal registry to prevent further modifications.
        
        ⚠️ CRITICAL:
        - Called once after all shops registered
        - Makes registry truly read-only
        - Prevents accidental mutations during runtime
        
        Raises:
            RuntimeError: If registry already sealed
        """
        pass
    
    @abstractmethod
    def is_sealed(self) -> bool:
        """
        Check if registry is sealed.
        
        Returns:
            True if sealed (read-only), False if accepting registrations
        """
        pass
    
    @abstractmethod
    def get_shop(self, shop_id: str) -> Optional[ShopInfo]:
        """
        Retrieve shop by ID.
        
        Args:
            shop_id: Unique shop identifier
            
        Returns:
            ShopInfo if found, None otherwise
        """
        pass
    
    @abstractmethod
    def get_shops_by_domain(self, domain: str) -> List[ShopInfo]:
        """
        Retrieve all shops in a domain.
        
        Args:
            domain: Domain identifier (e.g., "food", "shoes")
            
        Returns:
            List of ShopInfo objects
            Empty list if no shops found
            List is a copy (not backed by registry)
        """
        pass
    
    @abstractmethod
    def get_shop_products(self, shop_id: str) -> Optional[Mapping[str, str]]:
        """
        Retrieve products available at shop.
        
        Args:
            shop_id: Unique shop identifier
            
        Returns:
            Immutable mapping of product_id → product_name if shop exists
            None if shop not found
        """
        pass
    
    @abstractmethod
    def shop_exists(self, shop_id: str) -> bool:
        """
        Check if shop is registered.
        
        Args:
            shop_id: Unique shop identifier
            
        Returns:
            True if shop registered, False otherwise
        """
        pass
    
    @abstractmethod
    def list_all_domains(self) -> List[str]:
        """
        List all registered domains.
        
        Returns:
            List of domain identifiers
            Empty list if no shops registered
        """
        pass
    
    @abstractmethod
    def count_shops(self) -> int:
        """
        Get total number of registered shops.
        
        Returns:
            Count of shops
        """
        pass


class InMemoryShopRegistry(ShopRegistry):
    """
    In-memory implementation of ShopRegistry.
    
    Layer 9.5 catalog infrastructure.
    
    Storage:
    - shops: Dict[shop_id, ShopInfo]
    - domains_index: Dict[domain, List[shop_id]] (for fast lookups)
    - _sealed: Boolean flag preventing post-bootstrap mutations
    
    🔒 RULES:
    - All queries return read-only data
    - No mutation of returned objects
    - Deterministic within single instance
    - Safe for concurrent reads after sealing
    
    Example:
        registry = InMemoryShopRegistry()
        
        # Register shops (bootstrap phase)
        registry.register_shop(
            shop_id="shop_pizza_01",
            shop_name="Pizza Palace",
            domain="food",
            location="Sector 62, Noida",
            rating=4.5,
            products={"prod_margherita": "Margherita Pizza"},
            distance_km=2.5
        )
        
        # Seal registry (transition to read-only)
        registry.seal()
        
        # Query (safe for concurrent reads)
        shops = registry.get_shops_by_domain("food")
    """
    
    def __init__(self):
        """Initialize empty registry."""
        # Main storage: shop_id → ShopInfo
        self.shops: Dict[str, ShopInfo] = {}
        
        # Index for fast domain lookups: domain → List[shop_id]
        self.domains_index: Dict[str, List[str]] = {}
        
        # Seal flag: prevents mutations after bootstrap
        self._sealed: bool = False
    
    def seal(self) -> None:
        """
        Seal registry to prevent further modifications.
        
        Raises:
            RuntimeError: If registry already sealed
        """
        if self._sealed:
            raise RuntimeError("Registry is already sealed")
        self._sealed = True
    
    def is_sealed(self) -> bool:
        """
        Check if registry is sealed.
        
        Returns:
            True if sealed (read-only), False if accepting registrations
        """
        return self._sealed
    
    def register_shop(
        self,
        shop_id: str,
        shop_name: str,
        domain: str,
        location: str,
        rating: float,
        products: Mapping[str, str],
        distance_km: float
    ) -> None:
        """
        Register a new shop.
        
        Args:
            shop_id: Unique shop identifier
            shop_name: Human-readable shop name
            domain: Domain (e.g., "food", "shoes")
            location: Shop location
            rating: Shop rating (0.0 to 5.0)
            products: Immutable mapping of product_id → product_name
            distance_km: Distance from default location
            
        Raises:
            ValueError: If shop_id already exists, rating out of range, or distance negative
            RuntimeError: If registry is sealed
        """
        # Enforce bootstrap boundary
        if self._sealed:
            raise RuntimeError(
                "Registry is sealed. No further registrations allowed. "
                "register_shop() can only be called during bootstrap phase."
            )
        
        # Check for duplicate shop_id
        if shop_id in self.shops:
            raise ValueError(f"Shop '{shop_id}' already registered")
        
        # Validate rating range
        if not (0.0 <= rating <= 5.0):
            raise ValueError("rating must be between 0.0 and 5.0")
        
        # Validate distance non-negative
        if distance_km < 0:
            raise ValueError("distance_km cannot be negative")
        
        # Wrap products in MappingProxyType for structural immutability
        # dict(products) handles both dict and Mapping inputs safely
        immutable_products = MappingProxyType(dict(products))
        
        # Create immutable ShopInfo
        shop = ShopInfo(
            shop_id=shop_id,
            shop_name=shop_name,
            domain=domain,
            location=location,
            rating=rating,
            products=immutable_products,
            distance_km=distance_km
        )
        
        # Store shop
        self.shops[shop_id] = shop
        
        # Update domain index
        if domain not in self.domains_index:
            self.domains_index[domain] = []
        self.domains_index[domain].append(shop_id)
    
    def get_shop(self, shop_id: str) -> Optional[ShopInfo]:
        """
        Retrieve shop by ID.
        
        Args:
            shop_id: Unique shop identifier
            
        Returns:
            ShopInfo if found, None otherwise
        """
        return self.shops.get(shop_id)
    
    def get_shops_by_domain(self, domain: str) -> List[ShopInfo]:
        """
        Retrieve all shops in a domain.
        
        Args:
            domain: Domain identifier (e.g., "food", "shoes")
            
        Returns:
            List of ShopInfo objects
            Empty list if no shops found
            List is a copy (not backed by registry)
        """
        # Get shop IDs for this domain
        shop_ids = self.domains_index.get(domain, [])
        
        # Return list of ShopInfo objects (copy, not reference)
        return [self.shops[shop_id] for shop_id in shop_ids]
    
    def get_shop_products(self, shop_id: str) -> Optional[Mapping[str, str]]:
        """
        Retrieve products available at shop.
        
        Args:
            shop_id: Unique shop identifier
            
        Returns:
            Immutable mapping of product_id → product_name if shop exists
            None if shop not found
        """
        shop = self.shops.get(shop_id)
        if shop is None:
            return None
        
        # Return the Mapping directly (already immutable MappingProxyType)
        return shop.products
    
    def shop_exists(self, shop_id: str) -> bool:
        """
        Check if shop is registered.
        
        Args:
            shop_id: Unique shop identifier
            
        Returns:
            True if shop registered, False otherwise
        """
        return shop_id in self.shops
    
    def list_all_domains(self) -> List[str]:
        """
        List all registered domains.
        
        Returns:
            List of domain identifiers
            Empty list if no shops registered
        """
        return list(self.domains_index.keys())
    
    def count_shops(self) -> int:
        """
        Get total number of registered shops.
        
        Returns:
            Count of shops
        """
        return len(self.shops)


__all__ = ["ShopRegistry", "InMemoryShopRegistry"]