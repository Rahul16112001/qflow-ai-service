"""
app/core/context/identity_types.py

Phase 19 — Multi-Context Identity

Identity role enum.
No hardcoded strings anywhere else in the codebase.
"""

from enum import Enum


class IdentityType(str, Enum):
    USER  = "user"
    SHOP  = "shop"
    OWNER = "owner"


__all__ = ["IdentityType"]