"""
Layer 10 — Decision Policy Models

Pure data structures for ranking decisions.
No logic. Immutable.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class UserPreferenceProfile:
    """
    User preferences for ranking decisions.
    
    Attributes:
        price_sensitive: Prefer cheaper options
        prefers_fast_delivery: Prefer faster delivery times
        prefers_high_rating: Prefer higher rated shops
    
    Properties:
        - Immutable (frozen=True)
        - Optional (all defaults False)
        - No methods
        - No logic
    
    Example:
        profile = UserPreferenceProfile(
            price_sensitive=True,
            prefers_fast_delivery=False,
            prefers_high_rating=False
        )
    
    🔒 RULES:
    - No validation
    - No methods
    - Pure data
    """
    
    price_sensitive: bool = False
    prefers_fast_delivery: bool = False
    prefers_high_rating: bool = False


__all__ = ["UserPreferenceProfile"]