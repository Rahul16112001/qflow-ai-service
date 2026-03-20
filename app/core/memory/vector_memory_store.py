"""
app/core/memory/vector_memory_store.py

Phase 15 — VectorMemoryStore

Semantic memory storage and retrieval via Qdrant.
Stores long-term memories as vectors.
Retrieves relevant memories by semantic similarity.
SessionMemory NOT stored here — SQLite only.

🔒 RULES:
- Never raises — all methods try/except
- embedding_service injected — not imported directly
- Vector size dynamic: len(embedding_service.embed("test"))
- Distance: Cosine
- Singleton created in bootstrap
"""

import logging
import uuid
import time

logger = logging.getLogger("vector_memory_store")

try:
    from qdrant_client import QdrantClient
    from qdrant_client.models import (
        Distance,
        VectorParams,
        PointStruct,
        Filter,
        FieldCondition,
        MatchValue,
    )
    _QDRANT_AVAILABLE = True
except ImportError:
    _QDRANT_AVAILABLE = False


class VectorMemoryStore:
    """
    Qdrant-backed semantic memory store.
    Singleton created in bootstrap with embedding_service injected.
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6333,
        collection_name: str = "qflow_memory",
        embedding_service=None,
    ) -> None:
        self._host             = host or "localhost"
        self._port             = port if isinstance(port, int) and port > 0 else 6333
        self._collection_name  = collection_name or "qflow_memory"
        self._embedding_service = embedding_service
        self._client           = None
        self._ready            = False
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        """
        Connect to Qdrant and create collection if not exists.
        Vector size determined dynamically from embedding model.
        Never raises.
        """
        try:
            if not _QDRANT_AVAILABLE:
                logger.warning("vector_memory_store: qdrant_client not installed")
                return

            self._client = QdrantClient(host=self._host, port=self._port)

            # Dynamic vector size from embedding model
            if self._embedding_service is not None:
                test_vec = self._embedding_service.embed("test")
                vector_size = len(test_vec) if test_vec else 768
            else:
                vector_size = 768

            existing = self._client.get_collections().collections
            names = [c.name for c in existing]

            if self._collection_name not in names:
                self._client.create_collection(
                    collection_name=self._collection_name,
                    vectors_config=VectorParams(
                        size=vector_size,
                        distance=Distance.COSINE,
                    ),
                )
                logger.info(
                    "vector_memory_store: created collection '%s' size=%d",
                    self._collection_name, vector_size,
                )

            self._ready = True

        except Exception as e:
            logger.warning(
                "vector_memory_store: _ensure_collection failed: %s", str(e)
            )
            self._ready = False

    def store(
        self,
        user_id: str,
        memory_type: str,
        content: str,
        metadata: dict,
    ) -> None:
        """
        Store a memory as a vector in Qdrant.

        Args:
            user_id:     User identifier
            memory_type: Category of memory (preference, order, session)
            content:     Text content to embed and store
            metadata:    Additional payload fields

        Never raises.
        """
        try:
            if not isinstance(user_id, str) or not user_id:
                return
            if not self._ready or self._client is None:
                return
            if self._embedding_service is None:
                return
            if not isinstance(content, str) or not content.strip():
                return

            embedding = self._embedding_service.embed(content)
            if not embedding:
                logger.warning(
                    "vector_memory_store: empty embedding for content, skipping"
                )
                return

            point = PointStruct(
                id=str(uuid.uuid4()),
                vector=embedding,
                payload={
                    "user_id":     user_id,
                    "memory_type": memory_type,
                    "content":     content,
                    "metadata":    metadata if isinstance(metadata, dict) else {},
                    "timestamp":   time.time(),
                },
            )

            self._client.upsert(
                collection_name=self._collection_name,
                points=[point],
            )

        except Exception as e:
            logger.warning("vector_memory_store: store failed: %s", str(e))

    def search(
        self,
        user_id: str,
        query: str,
        top_k: int = 5,
    ) -> list:
        """
        Search for semantically similar memories for a user.

        Args:
            user_id: Filter results to this user
            query:   Search query text
            top_k:   Number of results to return

        Returns list of dicts. Returns [] on any failure.
        Never raises.
        """
        try:
            if not isinstance(user_id, str) or not user_id:
                return []
            if not self._ready or self._client is None:
                return []
            if self._embedding_service is None:
                return []
            if not isinstance(query, str) or not query.strip():
                return []
            top_k = top_k if isinstance(top_k, int) and top_k > 0 else 5

            embedding = self._embedding_service.embed(query)
            if not embedding:
                return []
            
            from qdrant_client.models import QueryResponse
            results = self._client.query_points(
                collection_name=self._collection_name,
                query=embedding,
                query_filter=Filter(
                    must=[
                        FieldCondition(
                            key="user_id",
                            match=MatchValue(value=user_id),
                        )
                    ]
                ),
                limit=top_k,
            ).points

            return [
                {
                    "content":     (r.payload or {}).get("content", ""),
                    "memory_type": (r.payload or {}).get("memory_type", ""),
                    "metadata":    (r.payload or {}).get("metadata", {}),
                    "score":       r.score,
                }
                for r in results
            ]

        except Exception as e:
            logger.warning("vector_memory_store: search failed: %s", str(e))
            return []

    def delete_user_memory(self, user_id: str) -> None:
        """
        Delete all vectors for a user.
        Never raises.
        """
        try:
            if not self._ready or self._client is None:
                return

            self._client.delete(
                collection_name=self._collection_name,
                points_selector=Filter(
                    must=[
                        FieldCondition(
                            key="user_id",
                            match=MatchValue(value=user_id),
                        )
                    ]
                ),
            )

        except Exception as e:
            logger.warning(
                "vector_memory_store: delete_user_memory failed: %s", str(e)
            )