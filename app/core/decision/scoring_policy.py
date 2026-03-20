"""
Layer 10 — Scoring Policy

Computes normalized scores for candidates.
Pure math. No state mutations. Deterministic.
"""

from typing import List, Optional, Tuple

from app.core.decision.models import UserPreferenceProfile


class ScoringPolicy:
    """
    Policy for scoring product candidates.
    
    Responsibilities:
    - Normalize metric values (0.0 to 1.0)
    - Adjust weights based on preferences
    - Compute final weighted scores
    
    🔒 RULES:
    - Configuration stored (base_weights) but never mutated
    - All methods are pure functions
    - Deterministic (same input → same output)
    - No side effects
    
    Example:
        policy = ScoringPolicy(
            w_price=0.25,
            w_distance=0.25,
            w_rating=0.25,
            w_delivery=0.25
        )
        
        # Score single candidate by position
        score = policy.score_by_position(
            candidate_index=0,
            all_prices=[250.0, 300.0, 200.0],
            all_distances=[2.5, 3.5, 1.5],
            all_ratings=[4.5, 4.0, 4.8],
            all_delivery_times=[30, 35, 25],
            profile=UserPreferenceProfile(price_sensitive=True)
        )
        # Returns: 0.75 (example)
    """
    
    def __init__(
        self,
        w_price: float = 0.25,
        w_distance: float = 0.25,
        w_rating: float = 0.25,
        w_delivery: float = 0.25,
    ):
        """
        Initialize scoring policy with base weights.
        
        ⚠️ ASSUMPTION: Weights should sum to 1.0
        - Caller responsible for ensuring normalized weights
        - If weights don't sum to 1.0, scores may exceed [0.0, 1.0] range
        - No validation performed (design choice for flexibility)
        - Example: ScoringPolicy(10, 10, 10, 10) is allowed but not recommended
        
        Args:
            w_price: Weight for price metric (default: 0.25)
            w_distance: Weight for distance metric (default: 0.25)
            w_rating: Weight for rating metric (default: 0.25)
            w_delivery: Weight for delivery time metric (default: 0.25)
        """
        # Store as configuration (never mutated after init)
        self.base_weights = (w_price, w_distance, w_rating, w_delivery)
    
    def score_by_position(
        self,
        candidate_index: int,
        all_prices: List[float],
        all_distances: List[float],
        all_ratings: List[float],
        all_delivery_times: List[int],
        profile: Optional[UserPreferenceProfile] = None
    ) -> float:
        """
        Compute weighted score for a candidate by position.
        
        ✅ SAFE: Uses positional indexing, not .index() lookup
        Avoids duplicate value bug where .index() returns first match.
        
        Process:
        1. Adjust weights based on user profile
        2. Normalize all metrics across all candidates
        3. Extract normalized scores at candidate_index
        4. Compute weighted sum

        ⚠️ PERFORMANCE NOTE:
        This method normalizes all candidates on each call.
        If scoring multiple candidates, normalization is repeated.
        For batch scoring, caller should normalize once and reuse.
        
        Args:
            candidate_index: Position of candidate in all_* lists (0-based)
                             Must be valid index: 0 <= candidate_index < len(all_prices)
                             Caller responsible for ensuring valid index             
            all_prices: All candidate prices (for normalization)
            all_distances: All candidate distances (for normalization)
            all_ratings: All candidate ratings (for normalization)
            all_delivery_times: All candidate delivery times (for normalization)
            profile: Optional user preference profile
            
        Returns:
            Score in [0.0, 1.0] range (higher is better)
            
        Example:
            # Rank 3 candidates, score the first one
            score = policy.score_by_position(
                candidate_index=0,
                all_prices=[250.0, 300.0, 200.0],
                all_distances=[2.5, 3.5, 1.5],
                all_ratings=[4.5, 4.0, 4.8],
                all_delivery_times=[30, 35, 25]
            )
        """
        # Adjust weights based on profile
        w_price, w_distance, w_rating, w_delivery = self.adjust_weights(profile)
        
        # Normalize all metrics
        normalized_prices = self.normalize(all_prices, invert=True)  # Lower is better
        normalized_distances = self.normalize(all_distances, invert=True)  # Lower is better
        normalized_ratings = self.normalize(all_ratings, invert=False)  # Higher is better
        normalized_delivery_times = self.normalize(
            [float(t) for t in all_delivery_times], 
            invert=True
        )  # Lower is better
        
        # Extract scores at candidate position (safe indexing)
        price_score = normalized_prices[candidate_index]
        distance_score = normalized_distances[candidate_index]
        rating_score = normalized_ratings[candidate_index]
        delivery_score = normalized_delivery_times[candidate_index]
        
        # Compute weighted sum
        final_score = (
            w_price * price_score +
            w_distance * distance_score +
            w_rating * rating_score +
            w_delivery * delivery_score
        )
        
        return final_score
    
    def adjust_weights(
        self,
        profile: Optional[UserPreferenceProfile] = None
    ) -> Tuple[float, float, float, float]:
        """
        Adjust weights based on user preferences.
        
        Rules:
        - Start with base weights
        - If price_sensitive: w_price += 0.2
        - If prefers_fast_delivery: w_delivery += 0.2
        - If prefers_high_rating: w_rating += 0.2
        - Then normalize: sum(weights) == 1.0
        
        Args:
            profile: Optional UserPreferenceProfile
            
        Returns:
            Tuple[w_price, w_distance, w_rating, w_delivery]
            Normalized to sum = 1.0
            
        Example:
            # No profile → base weights
            w = policy.adjust_weights(None)
            # (0.25, 0.25, 0.25, 0.25)
            
            # Price sensitive → price weight boosted
            profile = UserPreferenceProfile(price_sensitive=True)
            w = policy.adjust_weights(profile)
            # (0.36, 0.21, 0.21, 0.21) approximately
        """
        w_price, w_distance, w_rating, w_delivery = self.base_weights
        
        # If no profile, use base weights
        if profile is None:
            return self.base_weights
        
        # Apply boosts for active preferences
        if profile.price_sensitive:
            w_price += 0.5
        
        if profile.prefers_fast_delivery:
            w_delivery += 0.5
        
        if profile.prefers_high_rating:
            w_rating += 0.5
        
        # Normalize: sum(weights) == 1.0
        total = w_price + w_distance + w_rating + w_delivery
        
        w_price /= total
        w_distance /= total
        w_rating /= total
        w_delivery /= total
        
        return (w_price, w_distance, w_rating, w_delivery)
    
    def normalize(
        self,
        values: List[float],
        invert: bool = False
    ) -> List[float]:
        """
        Normalize values to [0.0, 1.0] range.
        
        Rules:
        - If min == max: return [1.0] * len(values) (all equal → all perfect)
        - If invert=True: 1.0 - (value - min) / (max - min)
          (Lower values score higher, e.g., price, distance)
        - If invert=False: (value - min) / (max - min)
          (Higher values score higher, e.g., rating)
        
        Args:
            values: List of numeric values
            invert: Whether to invert scoring (default: False)
            
        Returns:
            List of normalized scores [0.0, 1.0]
            
        Example:
            # Rating: higher is better
            normalize([4.0, 4.5, 5.0], invert=False)
            # [0.0, 0.5, 1.0]
            
            # Price: lower is better
            normalize([200, 250, 300], invert=True)
            # [1.0, 0.5, 0.0]
        """
        if not values:
            return []
        
        min_val = min(values)
        max_val = max(values)
        
        # All values equal → all score 1.0
        if min_val == max_val:
            return [1.0] * len(values)
        
        # Normalize each value
        normalized = []
        
        for value in values:
            if invert:
                # Lower is better
                score = 1.0 - (value - min_val) / (max_val - min_val)
            else:
                # Higher is better
                score = (value - min_val) / (max_val - min_val)
            
            normalized.append(score)
        
        return normalized


__all__ = ["ScoringPolicy"]