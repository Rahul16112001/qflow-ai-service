"""
app/core/context/identity_context_resolver.py

Phase 19 — Multi-Context Identity

Resolves WHO is interacting from identity object.
Returns identity metadata only.
No tool knowledge. No permission decisions. No DB access.
"""

import logging
from app.core.context.identity_types import IdentityType

logger = logging.getLogger("identity_context_resolver")


class IdentityContextResolver:
    """
    Resolves identity context from UserIdentity.
    Pure resolver — no DB access, no tool knowledge.
    Singleton created in bootstrap.
    """

    # Safe fallback returned on any failure
    _FALLBACK: dict = {
        "identity_type": "user",
        "role":          "user_assistant",
    }

    _ROLE_MAP: dict = {
        IdentityType.USER:  "user_assistant",
        IdentityType.SHOP:  "shop_assistant",
        IdentityType.OWNER: "owner_assistant",
    }

    def resolve(self, identity) -> dict:
        """
        Resolve identity context from identity object.

        Args:
            identity: UserIdentity — provides identity_type field

        Returns:
            {
                "identity_type": "user" | "shop" | "owner",
                "role":          "user_assistant" | "shop_assistant" | "owner_assistant",
            }
            Returns safe fallback on any failure.
            Never raises.
        """
        try:
            # Step 1 — extract identity_type — safe on missing field
            identity_type = getattr(identity, "identity_type", "user")

            # Step 2 — normalize to IdentityType enum
            if isinstance(identity_type, IdentityType):
                pass
            elif isinstance(identity_type, str):
                try:
                    identity_type = IdentityType(identity_type)
                except ValueError:
                    logger.warning(
                        "identity_context_resolver: unknown identity_type=%r "
                        "— falling back to USER",
                        identity_type,
                    )
                    identity_type = IdentityType.USER
            else:
                identity_type = IdentityType.USER

            # Step 3 — map to role
            role = self._ROLE_MAP.get(identity_type, "user_assistant")

            # Step 4 — return
            tenant_id = getattr(identity, "tenant_id", None)
            return {
                "identity_type": identity_type.value,
                "role":          role,
                "tenant_id":     tenant_id,
            }

        except Exception as e:
            logger.warning(
                "identity_context_resolver: resolve failed: %s", str(e)
            )
            return dict(self._FALLBACK)


__all__ = ["IdentityContextResolver"]