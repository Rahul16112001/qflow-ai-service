"""
Layer 10 — Ranking Engine

Ranks product candidates based on scoring policy.
Pure deterministic math. No state.
"""

from typing import List, Optional
from app.core.catalog.models import ProductCandidate
from app.core.decision.models import UserPreferenceProfile
from app.core.decision.scoring_policy import ScoringPolicy


class RankingEngine:
    """
    Engine for ranking product candidates.
    
    Responsibilities:
    - Extract metrics from candidates
    - Normalize metrics
    - Compute weighted scores
    - Sort by score + tie-breakers
    - Return ranked list
    
    🔒 RULES:
    - Pure function (no state)
    - Deterministic (same input → same output)
    - No mutations (original list unchanged)
    - No random
    - No caching
    
    Example:
        engine = RankingEngine(scoring_policy)
        
        ranked = engine.rank(
            candidates=[...],
            profile=UserPreferenceProfile(price_sensitive=True)
        )
    """
    
    def __init__(self, scoring_policy: ScoringPolicy):
        """
        Initialize ranking engine with policy.
        
        Args:
            scoring_policy: ScoringPolicy instance
        """
        self.policy = scoring_policy
    
    def rank(
        self,
        candidates: List[ProductCandidate],
        profile: Optional[UserPreferenceProfile] = None
    ) -> List[ProductCandidate]:
        """
        Rank candidates based on scoring policy and profile.
        
        Process:
        1. Guard clauses (empty, single item)
        2. Extract metric arrays
        3. Normalize each metric
        4. Get adjusted weights
        5. Compute final scores
        6. Sort deterministically
        7. Return sorted candidates
        
        Args:
            candidates: List[ProductCandidate] to rank
            profile: Optional UserPreferenceProfile
            
        Returns:
            List[ProductCandidate] sorted by score (best first)
            Original list unmodified
        """
        
        # GUARD: Empty list
        if not candidates:
            return []
        
        # GUARD: Single candidate
        if len(candidates) == 1:
            return [candidates[0]]
        
        # EXTRACT: Metric arrays
        prices = [c.price for c in candidates]
        distances = [c.distance_km for c in candidates]
        ratings = [c.rating for c in candidates]
        delivery_times = [float(c.estimated_delivery_time) for c in candidates]
        
        # NORMALIZE: Each metric to [0.0, 1.0]
        price_scores = self.policy.normalize(prices, invert=True)
        distance_scores = self.policy.normalize(distances, invert=True)
        rating_scores = self.policy.normalize(ratings, invert=False)
        delivery_scores = self.policy.normalize(delivery_times, invert=True)
        
        # WEIGHTS: Get adjusted weights
        w_price, w_distance, w_rating, w_delivery = self.policy.adjust_weights(profile)
        
        # SCORE: Compute final score for each candidate
        scores = []
        
        for i in range(len(candidates)):
            final_score = (
                w_price * price_scores[i] +
                w_distance * distance_scores[i] +
                w_rating * rating_scores[i] +
                w_delivery * delivery_scores[i]
            )
            
            scores.append((candidates[i], final_score))
        
        # SORT: Deterministic sorting
        # Primary: higher score (descending)
        # Secondary: higher rating (descending)
        # Tertiary: lower price (ascending)
        # Quaternary: shop_id alphabetically (ascending)
        sorted_scores = sorted(
            scores,
            key=lambda x: (
                -x[1],                          # -score (higher first)
                -x[0].rating,                   # -rating (higher first)
                x[0].price,                     # price (lower first)
                x[0].shop_id                    # shop_id (alphabetical)
            )
        )
        
        # RETURN: Only candidates (not scores)
        return [candidate for candidate, score in sorted_scores]


__all__ = ["RankingEngine"]