"""
Layer 11 — Response Formatter

Formats ProductCandidate list into structured response.

Pure formatting. No logic. No side effects.
"""

from typing import List, Dict, Any

from app.core.catalog.models import ProductCandidate


def format_suggestions(candidates: List[ProductCandidate]) -> List[Dict[str, Any]]:
    """
    Format ranked candidates into structured response.
    
    Pure function. No mutations. No side effects.
    
    Args:
        candidates: List[ProductCandidate] from DecisionIntegration.suggest()
        
    Returns:
        List of dicts with structured suggestion data
        
    Example:
        Input:
        [
            ProductCandidate(
                shop_id="shop_01",
                product_id="prod_01",
                product_name="Margherita Pizza",
                price=250.0,
                rating=4.5,
                distance_km=2.5,
                estimated_delivery_time=30.0,
                availability=True
            )
        ]
        
        Output:
        [
            {
                "rank": 1,
                "shop_id": "shop_01",
                "product_id": "prod_01",
                "product_name": "Margherita Pizza",
                "price": 250.0,
                "rating": 4.5,
                "distance_km": 2.5,
                "delivery_time": 30.0,
                "availability": True
            }
        ]
    """
    
    formatted = []
    
    for rank, candidate in enumerate(candidates, start=1):
        formatted.append({
            "rank": rank,
            "shop_id": candidate.shop_id,
            "product_id": candidate.product_id,
            "product_name": candidate.product_name,
            "price": candidate.price,
            "rating": candidate.rating,
            "distance_km": candidate.distance_km,
            "delivery_time": candidate.estimated_delivery_time,
            "availability": candidate.availability
        })
    
    return formatted


__all__ = ["format_suggestions"]