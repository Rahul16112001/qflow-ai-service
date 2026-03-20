"""
Layer 7 & 8 — NLU Translation & Contextual Resolution

Pure interpretation layers.
No state mutations. No context access. No execution calls.
"""

from app.core.nlu.nlu_adapter import NLUAdapter
from app.core.nlu.contextual_intent_resolver import ContextualIntentResolver

# Single public interfaces
nlu_adapter = NLUAdapter()
contextual_intent_resolver = ContextualIntentResolver()

__all__ = ["nlu_adapter", "contextual_intent_resolver", "NLUAdapter", "ContextualIntentResolver"]