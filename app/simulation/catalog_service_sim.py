"""
SimulationCatalogService

Subclass of CatalogService for validation phase only.
Allows custom per-shop pricing without modifying core.

Core CatalogService remains pure.
Simulation logic is isolated.
No architecture contamination.
"""

from app.core.catalog.catalog_service import CatalogService


class SimulationCatalogService(CatalogService):
    """
    CatalogService with injectable price map for simulation.
    
    Usage:
        price_map = {
            ("shop_01", "prod_pizza"): 250.0,
            ("shop_02", "prod_pizza"): 180.0,
            ...
        }
        sim_catalog = SimulationCatalogService(registry, price_map)
        candidates = sim_catalog.get_candidates("food", "pizza")
    
    Price map structure:
        (shop_id, product_id) → price (float)
    """
    
    def __init__(self, shop_registry, price_map=None):
        """
        Initialize SimulationCatalogService.
        
        Args:
            shop_registry: InMemoryShopRegistry instance
            price_map: Dict[(shop_id, product_id)] = price
                      If None, falls back to default 200.0
        """
        super().__init__(shop_registry)
        self._simulation_price_map = price_map or {}
    
    def _get_product_price(self, shop_id, product_id):
        """
        Get price for product in specific shop.
        
        Override to use simulation price map first.
        Falls back to core default if not found.
        
        Args:
            shop_id: Shop identifier
            product_id: Product identifier
        
        Returns:
            float: Price in rupees
        """
        # Check simulation map first (shop-specific)
        key = (shop_id, product_id)
        if key in self._simulation_price_map:
            return self._simulation_price_map[key]
        
        # Fall back to core logic (generic product pricing)
        return super()._get_product_price(shop_id, product_id)