"""
app/core/behavior/behavior_types.py

Phase 18 — Behavioral Intelligence

Immutable behavior profile structure.
Pure data — no logic.
"""

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class UserBehaviorProfile:
    favorite_shop:        str | None       = None
    favorite_items:       Tuple[str, ...]  = ()
    cuisine_preferences:  Tuple[str, ...]  = ()
    price_preference:     str | None       = None
    preferred_order_time: str | None       = None