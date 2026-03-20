"""
QueueManager — Phase 8.1

Per-shop queue manager. Single entry point for all queue operations.

🔒 RULES:
- One ResourceQueue per shop_id
- get_queue() creates queue on first access
- rebuild_all() called at startup — loads all entries from repository
- Never raises — failures logged, return safe defaults
- Thread-safe via per-shop queue isolation
"""

import logging
from typing import Optional

from app.core.queue.resource_queue import ResourceQueue
from app.core.queue.queue_repository import queue_repository

logger = logging.getLogger("queue_manager")


class QueueManager:
    """
    Manages per-shop ResourceQueue instances.

    Single shared instance — injected into scheduler at bootstrap.
    rebuild_all() must be called once at startup.
    """

    def __init__(self):
        self._queues: dict[str, ResourceQueue] = {}

    def get_queue(self, shop_id: str) -> ResourceQueue:
        """
        Get existing queue or create new one for shop.

        Args:
            shop_id: Shop identifier

        Returns:
            ResourceQueue for this shop
        """
        if shop_id not in self._queues:
            self._queues[shop_id] = ResourceQueue(shop_id)
        return self._queues[shop_id]

    def enqueue(self, shop_id: str, execution_id: str, position: int) -> bool:
        """
        Add entry to shop queue.

        Args:
            shop_id: Shop identifier
            execution_id: Execution identifier
            position: Queue position

        Returns:
            True on success, False on failure
        """
        if not shop_id:
            return False
        try:
            queue = self.get_queue(shop_id)
            return queue.enqueue(execution_id, position)
        except Exception as e:
            logger.warning(
                "queue_manager: enqueue failed shop_id=%s execution_id=%s: %s",
                shop_id, execution_id, str(e)
            )
            return False

    def dequeue(self, shop_id: str) -> Optional[dict]:
        """
        Pop next entry from shop queue.

        Args:
            shop_id: Shop identifier

        Returns:
            Entry dict or None if empty
        """
        if not shop_id:
            return None
        try:
            queue = self.get_queue(shop_id)
            return queue.dequeue()
        except Exception as e:
            logger.warning(
                "queue_manager: dequeue failed shop_id=%s: %s",
                shop_id, str(e)
            )
            return None

    def peek(self, shop_id: str) -> Optional[dict]:
        """
        View next entry without removing.

        Args:
            shop_id: Shop identifier

        Returns:
            Entry dict or None if empty
        """
        if not shop_id:
            return None
        try:
            queue = self.get_queue(shop_id)
            return queue.peek()
        except Exception as e:
            logger.warning(
                "queue_manager: peek failed shop_id=%s: %s",
                shop_id, str(e)
            )
            return None

    def remove(self, shop_id: str, execution_id: str) -> bool:
        """
        Remove specific entry from shop queue.
        Used for ORDER_REJECTED and ORDER_CANCELLED events.

        Returns:
            True on success, False on failure
        """
        if not shop_id or not execution_id:
            return False
        try:
            queue = self.get_queue(shop_id)
            return queue.remove(execution_id)
        except Exception as e:
            logger.warning(
                "queue_manager: remove failed shop_id=%s execution_id=%s: %s",
                shop_id, execution_id, str(e)
            )
            return False

    def complete(self, shop_id: str, execution_id: str) -> bool:
        """
        Mark entry complete and remove from shop queue.
        Used for ORDER_READY event.

        Returns:
            True on success, False on failure
        """
        if not shop_id or not execution_id:
            return False
        try:
            queue = self.get_queue(shop_id)
            return queue.complete(execution_id)
        except Exception as e:
            logger.warning(
                "queue_manager: complete failed shop_id=%s execution_id=%s: %s",
                shop_id, execution_id, str(e)
            )
            return False    

    def rebuild_all(self) -> None:
        """
        Rebuild all shop queues from repository on startup.

        Loads all entries, groups by shop_id, rebuilds each queue.
        Called once at app startup — never during normal operation.
        """
        try:
            self._queues = {}
            entries = queue_repository.load_all()

            if not entries:
                logger.info("queue_manager: no entries to rebuild")
                return

            # Group by shop_id
            by_shop: dict[str, list] = {}
            for entry in entries:
                shop_id = entry.get("shop_id")
                if not shop_id:
                    continue
                if shop_id not in by_shop:
                    by_shop[shop_id] = []
                by_shop[shop_id].append(entry)

            # Rebuild each shop queue
            for shop_id, shop_entries in by_shop.items():
                queue = self.get_queue(shop_id)
                queue.rebuild(shop_entries)

            logger.info(
                "queue_manager: rebuilt %d shops, %d total entries",
                len(by_shop), len(entries)
            )

        except Exception as e:
            logger.warning(
                "queue_manager: rebuild_all failed: %s", str(e)
            )


# Single shared instance
queue_manager = QueueManager()

__all__ = ["queue_manager", "QueueManager"]