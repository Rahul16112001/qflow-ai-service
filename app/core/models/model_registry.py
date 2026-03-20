"""
app/core/models/model_registry.py

Phase 16 — ModelRegistry

Dynamic registry of available models.
Source of truth for what models exist and their capabilities.

🔒 RULES:
- Never raises — all methods try/except
- _register_defaults() called in __init__
- Validates entries before registering
- Singleton: model_registry
"""

import logging
from app.core.models.model_capabilities import MODEL_CAPABILITIES
from app.core.models.model_types import ModelType


logger = logging.getLogger("model_registry")


class ModelRegistry:
    """
    Registry of available models and their capabilities.
    Singleton created at module level.
    """

    def __init__(self) -> None:
        self._models = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        """
        Register all models from MODEL_CAPABILITIES.
        Validates each entry before registering.
        Never raises.
        """
        try:
            for name, caps in MODEL_CAPABILITIES.items():
                if isinstance(name, str) and isinstance(caps, dict):
                    self._models[name] = caps
                else:
                    logger.warning(
                        "model_registry: skipping invalid entry name=%s", name
                    )
        except Exception as e:
            logger.warning(
                "model_registry: _register_defaults failed: %s", str(e)
            )

    def register(self, name: str, capabilities: dict) -> None:
        """
        Add or update a model in the registry.
        Never raises.
        """
        try:
            if not isinstance(name, str) or not name.strip():
                logger.warning("model_registry: register called with invalid name")
                return
            if not isinstance(capabilities, dict):
                logger.warning(
                    "model_registry: register called with invalid capabilities"
                )
                return
            self._models[name.strip()] = capabilities
        except Exception as e:
            logger.warning("model_registry: register failed: %s", str(e))

    def get(self, name: str) -> dict:
        """
        Return capabilities dict for model name.
        Returns None if not found. Never raises.
        """
        try:
            if not isinstance(name, str):
                return None
            return self._models.get(name.strip())
        except Exception as e:
            logger.warning("model_registry: get failed: %s", str(e))
            return None

    def list_models(self) -> list:
        """
        Return list of registered model names.
        Never raises.
        """
        try:
            return list(self._models.keys())
        except Exception as e:
            logger.warning("model_registry: list_models failed: %s", str(e))
            return []
        
    def get_by_type(self, model_type) -> list:
        """
        Return all model names matching type.
        Never raises.
        """
        try:
            if not isinstance(model_type, (str, ModelType)):
                return []

            return [
                name for name, caps in self._models.items()
                if isinstance(caps, dict)
                and caps.get("type") == model_type
            ]

        except Exception as e:
            logger.warning("model_registry: get_by_type failed: %s", str(e))
            return []

    def is_registered(self, name: str) -> bool:
        """
        Return True if model is in registry.
        Never raises.
        """
        try:
            if not isinstance(name, str):
                return False
            name = name.strip()
            return name in self._models
        except Exception as e:
            logger.warning("model_registry: is_registered failed: %s", str(e))
            return False


model_registry = ModelRegistry()