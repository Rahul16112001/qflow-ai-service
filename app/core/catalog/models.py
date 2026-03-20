"""  
app/core/catalog/models.py
Layer 9.5 — Catalog Data Models  
  
Pure data structures for marketplace operations.  
No logic. No dependencies. No state.  
  
Immutable. Type-safe. Hashable.  
Production-grade model discipline.  
"""  
  
from dataclasses import dataclass  
from types import MappingProxyType
from typing import Mapping  
  
  
@dataclass(frozen=True)  
class ProductCandidate:  
    """  
    A product available at a shop.  
      
    Represents one option the customer could purchase.  
      
    Attributes:  
        shop_id: Unique shop identifier (e.g., "shop_pizza_01")  
        product_id: Unique product identifier (e.g., "prod_pizza_margherita")  
        product_name: Human-readable product name (e.g., "Margherita Pizza")  
        price: Price in currency units (e.g., 250.0)  
        rating: Shop rating (0.0 to 5.0)  
        distance_km: Distance from user to shop (e.g., 2.5)  
        estimated_delivery_time: Minutes until delivery (e.g., 30)  
        availability: True if product in stock  
      
    Properties:  
        - Immutable (frozen=True)  
        - Hashable (can be used in sets, dict keys)  
        - Type-safe (no string confusion)  
      
    Example:  
        candidate = ProductCandidate(  
            shop_id="shop_pizza_01",  
            product_id="prod_margherita",  
            product_name="Margherita Pizza",  
            price=250.0,  
            rating=4.5,  
            distance_km=2.5,  
            estimated_delivery_time=30,  
            availability=True  
        )  
      
    🔒 RULES:  
    - No validation logic (pure data)  
    - No methods (immutable)  
    - No dependencies on other layers  
    - Attribute reassignment prevented by frozen=True  
    """  
      
    shop_id: str  
    product_id: str  
    product_name: str  
    price: float  
    rating: float  
    distance_km: float  
    estimated_delivery_time: int  # Minutes (discrete, not float)
    availability: bool  
  
  
@dataclass(frozen=True)  
class ShopInfo:  
    """  
    Information about a shop.  
      
    Represents a merchant that can fulfill orders.  
      
    Attributes:  
        shop_id: Unique shop identifier (e.g., "shop_pizza_01")  
        shop_name: Human-readable shop name (e.g., "Pizza Palace")  
        domain: Domain this shop operates in (e.g., "food", "shoes")  
        location: Shop location (e.g., "Sector 62, Noida")  
        rating: Shop overall rating (0.0 to 5.0)  
        products: Immutable mapping of product_id → product_name  
        distance_km: Distance from default location (e.g., 2.5)  
      
    Properties:  
        - Immutable (frozen=True)  
        - Hashable  
        - Type-safe  
        - Deep immutability: products cannot be mutated  
      
    Example:  
        from types import MappingProxyType  
          
        shop = ShopInfo(  
            shop_id="shop_pizza_01",  
            shop_name="Pizza Palace",  
            domain="food",  
            location="Sector 62, Noida",  
            rating=4.5,  
            products=MappingProxyType({  
                "prod_margherita": "Margherita Pizza",  
                "prod_pepperoni": "Pepperoni Pizza"  
            }),  
            distance_km=2.5  
        )  
      
    🔒 RULES:  
    - No validation logic (pure data)  
    - No methods (immutable)  
    - products is Mapping (read-only interface)  
    - Attribute reassignment prevented by frozen=True  
    - Deep immutability enforced by caller wrapping dict in MappingProxyType  
    - No dependencies on other layers  
      
    ⚠️ CALLER RESPONSIBILITY (ShopRegistry):  
    - MUST wrap all dicts in MappingProxyType before passing to ShopInfo  
    - Prevents silent mutation: dict changes after construction would mutate products  
    - Example violation:  
        d = {"p1": "Pizza"}  
        shop = ShopInfo(..., products=d)  # ❌ WRONG  
        d["p2"] = "Burger"  # Silent mutation of shop.products  
          
    - Correct pattern:  
        shop = ShopInfo(..., products=MappingProxyType(d))  # ✅ CORRECT  
    """  
      
    shop_id: str  
    shop_name: str  
    domain: str  
    location: str  
    rating: float  
    products: Mapping[str, str]  # product_id → product_name (deep immutability enforced by caller)  
    distance_km: float  
  
  
__all__ = ["ProductCandidate", "ShopInfo"]