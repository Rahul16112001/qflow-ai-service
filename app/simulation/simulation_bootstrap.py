"""
Simulation Bootstrap

Isolated composition root for validation simulations.
Wires:
- food_simulation_registry (10 shops, 5 categories)
- SimulationCatalogService (shop-specific pricing)
- DecisionIntegration
- Orchestrator

Zero production bootstrap dependency.
Clean separation for realistic behavior validation.
"""

from app.core.catalog.shop_registry import InMemoryShopRegistry
from app.simulation.catalog_service_sim import SimulationCatalogService
from app.simulation.food_seed import (
    create_food_simulation_registry,
    get_food_simulation_price_map
)
from app.core.decision.ranking_engine import RankingEngine
from app.core.decision.scoring_policy import ScoringPolicy
from app.core.integration.decision_integration import DecisionIntegration
from app.core.orchestrator.orchestrator import Orchestrator
from app.core.context.context_provider import context_repository
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain


def create_simulation_orchestrator():
    """
    Create orchestrator for simulation validation.
    
    Composition:
    1. Food simulation registry (10 shops, deterministic)
    2. Simulation catalog service (custom per-shop pricing)
    3. Scoring policy (preference-aware ranking)
    4. Ranking engine (deterministic sorting)
    5. Decision integration (suggestion generation)
    6. Orchestrator (main state machine)
    
    Returns:
        Orchestrator instance wired for simulation
    
    Isolation:
        - Does NOT use production bootstrap
        - Does NOT import from app.bootstrap
        - Registry sealed after creation
        - All dependencies explicit
    """
    
    # STEP 1: Create registry with 10 shops
    registry = create_food_simulation_registry()
    
    # STEP 2: Get simulation price map
    price_map = get_food_simulation_price_map()
    
    # STEP 3: Create SimulationCatalogService with shop-specific pricing
    catalog_service = SimulationCatalogService(registry, price_map)
    
    # STEP 4: Seal registry (prevent further modifications)
    registry.seal()
    
    # STEP 5: Create scoring policy (handles preference weighting)
    scoring_policy = ScoringPolicy()
    
    # STEP 6: Create ranking engine
    ranking_engine = RankingEngine(scoring_policy)
    
    # STEP 7: Create decision integration
    decision_integration = DecisionIntegration(
        catalog=catalog_service,
        ranking=ranking_engine
    )
    
    # STEP 8: Create orchestrator
    orchestrator = Orchestrator(decision_integration=decision_integration)
    
    # STEP 9: Register domains via domain_registry
    domain_registry.register_domain("food", FoodDomain())
    
    return orchestrator


def get_simulation_registry():
    """
    Get the food simulation registry.
    
    Returns:
        InMemoryShopRegistry with 10 shops
    """
    return create_food_simulation_registry()


def get_simulation_price_map():
    """
    Get the food simulation price map.
    
    Returns:
        Dict[(shop_id, product_id)] = price
    """
    return get_food_simulation_price_map()