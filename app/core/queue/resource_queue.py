"""
ResourceQueue — Phase 8.1

Single shop queue backed by heapq (min-heap by position).
Persists via QueueRepository — never accesses DB directly.

🔒 RULES:
- heapq internally — min-heap, lowest position = next to process
- All mutations persist via repository
- rebuild() called on restart — loads from repository
- Never raises — failures logged, return safe defaults
- size property — read only
"""

import heapq
import logging
from typing import Optional

from app.core.queue.queue_repository import queue_repository

logger = logging.getLogger("resource_queue")


class ResourceQueue:
    """
    Per-shop queue using heapq min-heap.

    Persists all mutations via QueueRepository.
    Rebuilt from repository on restart via rebuild().
    """

    def __init__(self, shop_id: str):
        """
        Args:
            shop_id: Shop this queue belongs to
        """
        self.shop_id = shop_id
        self._heap = []  # min-heap of (position, execution_id)
        self._entries = {}  # execution_id → entry dict

    def enqueue(self, execution_id: str, position: int) -> bool:
        """
        Add entry to queue and persist.

        Args:
            execution_id: Execution identifier
            position: Queue position (lower = higher priority)

        Returns:
            True on success, False on failure
        """
        if execution_id in self._entries:
            logger.warning("resource_queue: duplicate enqueue execution_id=%s", execution_id)
            return False

        try:
            # Persist first — if DB fails, don't add to heap
            success = queue_repository.insert(execution_id, self.shop_id)
            if not success:
                return False

            if not queue_repository.update_position(execution_id, position):
                queue_repository.delete(execution_id)
                return False

            # Add to heap and entries
            heapq.heappush(self._heap, (position, execution_id))
            self._entries[execution_id] = {
                "execution_id": execution_id,
                "shop_id": self.shop_id,
                "position": position
            }
            return True

        except Exception as e:
            logger.warning(
                "resource_queue: enqueue failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False

    def dequeue(self) -> Optional[dict]:
        """
        Pop next entry from queue and delete from repository.

        Returns:
            Entry dict if queue not empty, None if empty or error
        """
        try:
            while self._heap:
                position, execution_id = heapq.heappop(self._heap)

                # Skip stale heap entries (already removed)
                if execution_id not in self._entries:
                    continue

                entry = self._entries.pop(execution_id)
                queue_repository.delete(execution_id)
                return entry

            return None

        except Exception as e:
            logger.warning(
                "resource_queue: dequeue failed shop_id=%s: %s",
                self.shop_id, str(e)
            )
            return None

    def peek(self) -> Optional[dict]:
        """
        View next entry without removing.

        Returns:
            Entry dict if queue not empty, None if empty
        """
        try:
            while self._heap:
                position, execution_id = self._heap[0]

                # Skip stale entries
                if execution_id not in self._entries:
                    heapq.heappop(self._heap)
                    continue

                return self._entries[execution_id]

            return None

        except Exception as e:
            logger.warning(
                "resource_queue: peek failed shop_id=%s: %s",
                self.shop_id, str(e)
            )
            return None
        
    def remove(self, execution_id: str) -> bool:
        """
        Remove specific entry by execution_id without dequeuing.
        Used for rejection and cancellation events.

        Returns:
            True if removed, False if not found or error
        """
        try:
            if execution_id not in self._entries:
                return False
            if not queue_repository.delete(execution_id):
                return False
            del self._entries[execution_id]
            return True
        except Exception as e:
            logger.warning(
                "resource_queue: remove failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False

    def complete(self, execution_id: str) -> bool:
        """
        Mark entry as complete and remove from queue.
        Used for ORDER_READY event.

        Returns:
            True if completed, False if not found or error
        """
        try:
            if execution_id not in self._entries:
                return False
            if not queue_repository.update_status(execution_id, "COMPLETED"):
                return False
            queue_repository.delete(execution_id)
            del self._entries[execution_id]
            return True
        except Exception as e:
            logger.warning(
                "resource_queue: complete failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False    

    def rebuild(self, entries: list) -> None:
        """
        Rebuild heap from repository entries on restart.

        Args:
            entries: List of entry dicts from queue_repository.load_by_shop()
        """
        self._heap = []
        self._entries = {}

        for entry in entries:
            execution_id = entry.get("execution_id")
            position = entry.get("position") or 0

            if not execution_id:
                continue

            heapq.heappush(self._heap, (position, execution_id))
            self._entries[execution_id] = entry

        logger.info(
            "resource_queue: rebuilt shop_id=%s entries=%d",
            self.shop_id, len(self._entries)
        )

    @property
    def size(self) -> int:
        """Current number of entries in queue."""
        return len(self._entries)


__all__ = ["ResourceQueue"]