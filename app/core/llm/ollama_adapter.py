"""
app/core/llm/ollama_adapter.py

Phase 12.95 — OllamaAdapter

Sends prompt to Ollama HTTP API.
Parses response via output_parser.

Endpoint: POST {base_url}/api/chat
Streaming: disabled (stream: false)

🔒 RULES:
- Never raises — all failures return valid structured dict
- Uses httpx — consistent with existing adapters
- No circuit breaker yet — Phase 14
"""

import logging
import httpx
from app.core.llm.output_parser import parse_ollama_output

logger = logging.getLogger("ollama_adapter")

def _text_error(message: str) -> dict:
    return {
        "type":      "text",
        "tool_name": None,
        "params":    None,
        "text":      message,
    }

class OllamaAdapter:
    """
    HTTP adapter for Ollama LLM API.

    Sends prompt packet to Ollama and returns parsed output dict.
    Consistent result format regardless of success or failure.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "llama3.1:8b",
    ) -> None:
        self._base_url = (base_url or "http://localhost:11434").rstrip("/")
        self._model = model or "llama3.1:8b"

    def generate(self, prompt: dict) -> dict:
        """
        Send prompt to Ollama and return parsed output dict.

        Args:
            prompt: Prompt packet from PromptBuilder
                    {messages, tools, context}

        Returns parsed output dict. Never raises.
        """
        try:
            prompt = prompt if isinstance(prompt, dict) else {}

            messages = prompt.get("messages")
            tools = prompt.get("tools")
            messages = messages if isinstance(messages, list) else []
            tools = tools if isinstance(tools, list) else []

            payload = {
                "model":    self._model,
                "messages": messages,
                "tools":    tools,
                "stream":   False,
            }

            url = f"{self._base_url}/api/chat"
            logger.debug("ollama_adapter: POST %s model=%s", url, self._model)

            with httpx.Client(timeout=60.0) as client:
                response = client.post(
                    url,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                )

            if response.status_code != 200:
                logger.warning(
                    "ollama_adapter: bad status %s model=%s",
                    response.status_code, self._model,
                )
                return _text_error("LLM service unavailable")

            try:
                data = response.json()
            except Exception:
                logger.warning("ollama_adapter: invalid JSON response")
                return _text_error("Invalid LLM response")

            return parse_ollama_output(data)

        except httpx.TimeoutException:
            logger.warning("ollama_adapter: request timed out model=%s", self._model)
            return {
                "type":      "text",
                "tool_name": None,
                "params":    None,
                "text":      "Request timed out",
            }

        except httpx.ConnectError:
            logger.warning("ollama_adapter: connection error model=%s", self._model)
            return {
                "type":      "text",
                "tool_name": None,
                "params":    None,
                "text":      "LLM service unavailable",
            }

        except Exception as e:
            logger.warning("ollama_adapter: generate failed: %s", str(e))
            return {
                "type":      "text",
                "tool_name": None,
                "params":    None,
                "text":      "LLM service unavailable",
            }