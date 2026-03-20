"""
app/core/models/model_types.py

Phase 16 — ModelType

Model role definitions as enum.
No hardcoded strings anywhere else in the system.

🔒 RULES:
- Pure data — no logic, no imports except Enum
- Never raises
- Used by ModelCapabilities + ModelRouter
"""

from enum import Enum


class ModelType(str, Enum):
    REASONING = "reasoning"
    FAST      = "fast"
    CHEAP     = "cheap"