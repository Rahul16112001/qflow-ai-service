"""
app/core/identity/user_identity.py
Layer 9 — User Identity Model

First-class identity boundary for multi-tenant isolation.

Immutable. Hashable. Type-safe.
No validation (belongs at API boundary).
Pure data object.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class UserIdentity:
    """
    Multi-tenant user identity.
    
    Attributes:
        tenant_id: Shop/tenant identifier (e.g., "shop_pizza_palace", "default")
        user_id: User identifier within tenant (e.g., "123456789")
    
    Properties:
        - Immutable (frozen=True)
        - Hashable (can be dict key, set member)
        - Type-safe (not string concatenation)
    
    Example:
        identity = UserIdentity(tenant_id="shop_001", user_id="user_123")
        context_repository.get_context(identity)  # Type-safe access
    
    🔒 RULES:
    - No validation logic (validation at API boundary)
    - No methods (pure data)
    - No __repr__ customization (use default)
    """
    
    tenant_id:     str
    user_id:       str
    identity_type: str = "user"


__all__ = ["UserIdentity"]