"""
app/core/llm/llm_client.py

Phase 12.95 — LLMClient

Unified interface for LLM generation.
Delegates to OllamaAdapter.
Future: ModelRouter will replace direct adapter call in Phase 14.

🔒 RULES:
- Never raises on any method
- Returns safe fallback dict if adapter is None
- Singleton created in bootstrap with OllamaAdapter injected
"""

import logging

logger = logging.getLogger("llm_client")


class LLMClient:
    """
    Unified LLM interface.

    Thin wrapper over OllamaAdapter.
    Phase 14 ModelRouter will replace adapter injection.
    """

    def __init__(self, adapter=None) -> None:
        self._adapter = adapter

    def generate(self, prompt: dict) -> dict:
        """
        Generate LLM response for prompt packet.

        Args:
            prompt: Prompt packet from PromptBuilder
                    {messages, tools, context}

        Returns parsed output dict. Never raises.
        """
        try:
            from app.config import config
            if not config.AI_ENABLED:
                return {
                    "type":      "text",
                    "tool_name": None,
                    "params":    None,
                    "text":      "AI disabled",
                }

            if self._adapter is None or not hasattr(self._adapter, "generate"):

                logger.debug("llm_client: no adapter configured")
                return {
                    "type":      "text",
                    "tool_name": None,
                    "params":    None,
                    "text":      "LLM not available",
                }

            prompt = prompt if isinstance(prompt, dict) else {}
            result = self._adapter.generate(prompt)
            return result if isinstance(result, dict) else {
                "type": "text",
                "tool_name": None,
                "params": None,
                "text": "LLM error",
            }

        except Exception as e:
            logger.warning("llm_client: generate failed: %s", str(e))
            return {
                "type":      "text",
                "tool_name": None,
                "params":    None,
                "text":      "LLM not available",
            }