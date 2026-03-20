"""
app/core/memory/embedding_service.py

Phase 15 — EmbeddingService

Generate vector embeddings for memory content.
Uses nomic-embed-text via Ollama HTTP API.
Converts text → float list for Qdrant storage.

🔒 RULES:
- Never raises — all failures return []
- Uses httpx — consistent with existing adapters
- Timeout: 30.0 seconds
- Singleton: embedding_service
"""

import logging
import httpx

logger = logging.getLogger("embedding_service")


class EmbeddingService:
    """
    Generates text embeddings via Ollama API.
    Singleton created at module level.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "nomic-embed-text",
    ) -> None:
        self._base_url = (base_url or "http://localhost:11434").rstrip("/")
        self._model = model or "nomic-embed-text"

    def embed(self, text: str) -> list:
        """
        Generate embedding for a single text string.

        Args:
            text: Text to embed

        Returns list of floats. Returns [] on any failure.
        Never raises.
        """
        try:
            if not isinstance(text, str) or not text.strip():
              return []

            text = text.strip()
            url = f"{self._base_url}/api/embeddings"
            payload = {"model": self._model, "prompt": text}

            with httpx.Client(timeout=30.0) as client:
                response = client.post(url, json=payload)

            if response.status_code != 200:
                logger.warning(
                    "embedding_service: bad status %s", response.status_code
                )
                return []

            data = response.json()
            embedding = data.get("embedding")

            if not isinstance(embedding, list) or not embedding:
                logger.warning("embedding_service: empty or invalid embedding returned")
                return []
            if not all(isinstance(x, (int, float)) for x in embedding):
                logger.warning("embedding_service: embedding contains non-numeric values")
                return []

            return embedding

        except httpx.TimeoutException:
            logger.warning("embedding_service: request timed out")
            return []

        except httpx.ConnectError:
            logger.warning("embedding_service: connection error — Ollama not running?")
            return []

        except Exception as e:
            logger.warning("embedding_service: embed failed: %s", str(e))
            return []

    def embed_batch(self, texts: list) -> list:
        """
        Generate embeddings for a list of texts.

        Args:
            texts: List of strings to embed

        Returns list of embeddings ([] for failed items).
        Never raises.
        """
        try:
            if not isinstance(texts, list):
                return []
            results = []
            for text in texts:
                results.append(self.embed(text))
            return results
        except Exception as e:
            logger.warning("embedding_service: embed_batch failed: %s", str(e))
            return []


embedding_service = EmbeddingService()