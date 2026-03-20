"""
app/core/models/model_client_factory.py

Phase 16 — ModelClientFactory

Creates configured LLMClient for a given model name.
Separates client creation from routing decision.
Future: supports OpenAI, Claude, Gemini providers.

🔒 RULES:
- Never raises — fallback client returned on any failure
- OllamaAdapter and LLMClient imported locally — avoids circular imports
- Client cache — one client per model name
- Singleton created in bootstrap
"""

import logging

logger = logging.getLogger("model_client_factory")


class ModelClientFactory:
    """
    Creates and caches LLMClient instances per model.
    Singleton created in bootstrap.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model_registry=None,
    ) -> None:
        self._base_url       = (base_url or "http://localhost:11434").rstrip("/")
        self._model_registry = model_registry
        self._clients        = {}
        self._fallback       = None

    def create_client(self, model_name: str):
        """
        Return a cached or new LLMClient for model_name.

        Args:
            model_name: Ollama model identifier string

        Returns LLMClient always. Never raises.
        """
        try:
            from app.core.llm.ollama_adapter import OllamaAdapter
            from app.core.llm.llm_client import LLMClient

            # Validate model_name
            if not isinstance(model_name, str) or not model_name.strip():
                logger.warning(
                    "model_client_factory: invalid model_name — using fallback"
                )
                return self._fallback_client()

            model_name = model_name.strip()

            # Return cached client if exists
            if model_name in self._clients:
                return self._clients[model_name]

            # Warn if not registered
            if (
                self._model_registry is not None
                and not self._model_registry.is_registered(model_name)
            ):
                logger.warning(
                    "model_client_factory: model not registered: %s", model_name
                )

            # Create and cache
            adapter = OllamaAdapter(
                base_url=self._base_url,
                model=model_name,
            )
            client = LLMClient(adapter=adapter)
            self._clients[model_name] = client
            return client

        except Exception as e:
            logger.warning(
                "model_client_factory: create_client failed: %s", str(e)
            )
            return self._fallback_client()

    def _fallback_client(self):
        """
        Return a safe fallback LLMClient. Never raises.
        """
        try:
            if self._fallback:
                return self._fallback

            from app.config import config
            from app.core.llm.ollama_adapter import OllamaAdapter
            from app.core.llm.llm_client import LLMClient

            adapter = OllamaAdapter(
                base_url=self._base_url,
                model=config.MODEL_FALLBACK,
            )

            self._fallback = LLMClient(adapter=adapter)
            return self._fallback

        except Exception:
            from app.core.llm.llm_client import LLMClient
            return LLMClient(adapter=None)