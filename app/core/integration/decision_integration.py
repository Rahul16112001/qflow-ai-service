"""
Layer 11 — Decision Integration Layer

Connects Catalog (Layer 9.5) + Ranking (Layer 10) to Orchestrator.

🔒 RULES:
- Pure function (no state)
- No context access
- No orchestrator knowledge
- No slot mutation
- No orchestrator import
- Dependency injection only
- Stateless
"""

from typing import List, Optional, Union, Dict

from app.core.catalog.models import ProductCandidate
from app.core.catalog.catalog_service import CatalogService
from app.core.decision.models import UserPreferenceProfile
from app.core.decision.ranking_engine import RankingEngine


class DecisionIntegration:
    """
    Decision Advisor Layer.
    
    Responsibility:
    - Accept domain + item + optional profile
    - Query catalog for candidates
    - Rank candidates using policy
    - Return top N (no selection, no mutation)
    
    Does NOT:
    - Know about context
    - Know about orchestrator
    - Know about state
    - Mutate anything
    - Have side effects
    
    Example:
        # Create with injected dependencies
        decision_integration = DecisionIntegration(catalog_service, ranking_engine)
        
        # Get suggestions (pure query)
        suggestions = decision_integration.suggest(
            domain="food",
            item_name="pizza",
            profile=None,
            limit=3
        )
        # Returns: List[ProductCandidate] (top 3, ranked)
    """
    
    def __init__(self, catalog: CatalogService, ranking: RankingEngine):
        """
        Initialize with injected dependencies.
        
        Args:
            catalog: CatalogService instance
            ranking: RankingEngine instance
        """
        self.catalog = catalog
        self.ranking = ranking
    
    def suggest(
        self,
        domain: str,
        item_name: str,
        profile: Optional[Union[Dict, UserPreferenceProfile]] = None,
        limit: int = 3,
        shop_id: Optional[str] = None
    ) -> List[ProductCandidate]:
        """
        Get ranked suggestions for an order item.
        
        Process:
        1. Query catalog for candidates
        2. Rank using policy + profile
        3. Return top N
        4. No mutations
        5. Deterministic
        
        Args:
            domain: Domain name (e.g., "food", "shoes")
            item_name: Item name to find (e.g., "pizza")
            profile: Optional dict or UserPreferenceProfile for ranking adjustment.
                If dict, expected keys: price_sensitive, prefers_fast_delivery, prefers_high_rating
            limit: Max suggestions to return (default 3)
            
        Returns:
            List[ProductCandidate] ranked by score (best first)
            Empty list if no candidates found
            
        Example:
            # With dict profile (new, from orchestrator)
            suggestions = decision_integration.suggest(
                domain="food",
                item_name="pizza",
                profile={
                    "price_sensitive": True,
                    "prefers_fast_delivery": False,
                    "prefers_high_rating": True
                },
                limit=3
            )
            
            # With UserPreferenceProfile object (legacy)
            suggestions = decision_integration.suggest(
                domain="food",
                item_name="pizza",
                profile=UserPreferenceProfile(price_sensitive=True),
                limit=3
            )
            
            # Returns:
            # [
            #     ProductCandidate(shop_id="shop_01", price=200, ...),
            #     ProductCandidate(shop_id="shop_02", price=250, ...),
            #     ProductCandidate(shop_id="shop_03", price=300, ...),
            # ]
        """
        
        # Convert profile dict to UserPreferenceProfile object if needed
        user_profile = None
        if profile:
            # If it's already a UserPreferenceProfile object, use it directly
            if isinstance(profile, UserPreferenceProfile):
                user_profile = profile
            # If it's a dict, convert it
            elif isinstance(profile, dict):
                user_profile = UserPreferenceProfile(
                    price_sensitive=profile.get("price_sensitive", False),
                    prefers_fast_delivery=profile.get("prefers_fast_delivery", False),
                    prefers_high_rating=profile.get("prefers_high_rating", False),
                )
                
        # STEP 1: Get candidates from catalog
        if shop_id:
            candidates = self.catalog.get_candidates_by_shop(
                shop_id=shop_id,
                product_name=item_name
            )
        else:
            candidates = self.catalog.get_candidates(
                domain=domain,
                product_name=item_name
            )
        
        # STEP 2: Empty fallback
        if not candidates:
            return []
        
        # STEP 3: Rank candidates
        ranked = self.ranking.rank(candidates, user_profile)
        
        # STEP 4: Return top N
        return ranked[:limit]


__all__ = ["DecisionIntegration"]