"""
Test utilities for Layer 9 and beyond.

Provides helpers for creating test identities and common test fixtures.
"""

from app.core.identity.user_identity import UserIdentity


def make_identity(user: str = "user1", tenant: str = "test") -> UserIdentity:
    """
    Create a test UserIdentity.
    
    Simplifies test code by providing a factory function.
    
    Args:
        user: User ID (default: "user1")
        tenant: Tenant/shop ID (default: "test")
        
    Returns:
        UserIdentity(tenant_id, user_id)
        
    Example:
        identity = make_identity("user_007")
        orchestrator.handle_message(identity, "start_task", {...})
    """
    return UserIdentity(tenant_id=tenant, user_id=user)


__all__ = ["make_identity"]