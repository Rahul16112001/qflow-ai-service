"""
app/core/models/model_capabilities.py

Phase 16 — ModelCapabilities

Static properties of each model.
Used by ModelRegistry to register models.

🔒 RULES:
- Pure data — no logic
- ModelType enum used — no hardcoded strings
- tool_use: False means router will NOT select
  this model for tool-heavy tasks
- Never raises
"""

from app.core.models.model_types import ModelType


MODEL_CAPABILITIES = {
    "llama3.1:8b": {
        "type":          ModelType.REASONING,
        "supports_tools": True,
        "max_tokens":    8192,
    },
    "mistral": {
        "type":          ModelType.FAST,
        "supports_tools": True,
        "max_tokens":    4096,
    },
    "phi3": {
        "type":          ModelType.CHEAP,
        "supports_tools": False,
        "max_tokens":    4096,
    },
}