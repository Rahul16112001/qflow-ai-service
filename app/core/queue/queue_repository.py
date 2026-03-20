"""
QueueRepository — Phase 8.1

Owns all SQLite persistence for queue entries.
ResourceQueue depends on this — never accesses DB directly.

🔒 RULES:
- Uses get_engine() — never direct sqlite3
- Never raises — all failures logged, return safe defaults
- INSERT only — never replace (preserves scheduler state)
- Separate update methods — preserve start_time/expected_finish

Table: queue_entries
    execution_id     TEXT PRIMARY KEY
    shop_id          TEXT NOT NULL
    position         INTEGER
    status           TEXT
    start_time       REAL
    expected_finish  REAL
    created_at       REAL NOT NULL
"""

import logging
import time
from typing import Optional

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db.engine import get_engine

logger = logging.getLogger("queue_repository")


def _ensure_table() -> None:
    """Create table and indexes if not exists. Called once at module load."""
    try:
        with get_engine().begin() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS queue_entries (
                    execution_id     TEXT PRIMARY KEY,
                    shop_id          TEXT NOT NULL,
                    position         INTEGER,
                    status           TEXT,
                    start_time       REAL,
                    expected_finish  REAL,
                    created_at       REAL NOT NULL,
                    queue_type       TEXT DEFAULT 'COOKING',
                    target_ready_time REAL,
                    show_order_time   REAL
                )
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_queue_entries_shop
                ON queue_entries (shop_id)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_queue_entries_position
                ON queue_entries (shop_id, position)
            """))
            # Phase 9.9 migration — add queue_type for existing DBs
            try:
                conn.execute(text("""
                    ALTER TABLE queue_entries
                    ADD COLUMN queue_type TEXT DEFAULT 'COOKING'
                """))
            except Exception:
                pass  # Column already exists — safe to ignore

            # Phase 10 migration — add target_ready_time + show_order_time
            # Must run BEFORE indexes — columns must exist before indexing
            try:
                conn.execute(text("""
                    ALTER TABLE queue_entries
                    ADD COLUMN target_ready_time REAL
                """))
            except Exception:
                pass  # Column already exists — safe to ignore

            try:
                conn.execute(text("""
                    ALTER TABLE queue_entries
                    ADD COLUMN show_order_time REAL
                """))
            except Exception:
                pass  # Column already exists — safe to ignore

            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_queue_entries_status
                ON queue_entries (status)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_queue_entries_type
                ON queue_entries (queue_type)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_queue_entries_target_ready_time
                ON queue_entries (target_ready_time)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_queue_entries_show_order_time
                ON queue_entries (show_order_time)
            """))
    except Exception as e:
        logger.warning("queue_repository: table creation failed: %s", str(e))


class QueueRepository:
    """
    SQLAlchemy-backed persistence for queue entries.

    Called by ResourceQueue — never by orchestrator directly.
    All methods return safe defaults on failure.
    Separate update methods preserve scheduler-computed state.
    """

    def insert(self, execution_id: str, shop_id: str) -> bool:
        """
        Insert new queue entry. Never replaces existing.

        Args:
            execution_id: Python execution ID (primary key)
            shop_id: Shop identifier

        Returns:
            True on success, False on failure or duplicate
        """
        try:
            with get_engine().begin() as conn:
                conn.execute(
                    text("""
                        INSERT INTO queue_entries
                        (execution_id, shop_id, created_at)
                        VALUES (:execution_id, :shop_id, :created_at)
                    """),
                    {
                        "execution_id": execution_id,
                        "shop_id": shop_id,
                        "created_at": time.time()
                    }
                )
            return True
        except IntegrityError:
            # duplicate entry — safe ignore
            return False
        except Exception as e:
            logger.warning(
                "queue_repository: insert failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False

    def update_position(self, execution_id: str, position: int) -> bool:
        """
        Update queue position for an entry.

        Args:
            execution_id: Entry to update
            position: New position in queue

        Returns:
            True on success, False on failure
        """
        if position < 0:
            return False
        try:
            with get_engine().begin() as conn:
                conn.execute(
                    text("""
                        UPDATE queue_entries
                        SET position = :position
                        WHERE execution_id = :execution_id
                    """),
                    {"execution_id": execution_id, "position": position}
                )
            return True
        except Exception as e:
            logger.warning(
                "queue_repository: update_position failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False

    def update_status(self, execution_id: str, status: str) -> bool:
        """
        Update status for an entry.

        Args:
            execution_id: Entry to update
            status: New status string

        Returns:
            True on success, False on failure
        """
        try:
            with get_engine().begin() as conn:
                conn.execute(
                    text("""
                        UPDATE queue_entries
                        SET status = :status
                        WHERE execution_id = :execution_id
                    """),
                    {"execution_id": execution_id, "status": status}
                )
            return True
        except Exception as e:
            logger.warning(
                "queue_repository: update_status failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False

    def update_schedule(self, execution_id: str, start_time: float, expected_finish: float) -> bool:
        """
        Update scheduler-computed start and finish times.

        Args:
            execution_id: Entry to update
            start_time: Unix timestamp when order starts
            expected_finish: Unix timestamp when order expected to finish

        Returns:
            True on success, False on failure
        """
        try:
            with get_engine().begin() as conn:
                conn.execute(
                    text("""
                        UPDATE queue_entries
                        SET start_time = :start_time,
                            expected_finish = :expected_finish
                        WHERE execution_id = :execution_id
                    """),
                    {
                        "execution_id": execution_id,
                        "start_time": start_time,
                        "expected_finish": expected_finish
                    }
                )
            return True
        except Exception as e:
            logger.warning(
                "queue_repository: update_schedule failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False

    def delete(self, execution_id: str) -> bool:
        """
        Remove entry by execution_id.

        Args:
            execution_id: Entry to remove

        Returns:
            True on success, False on failure
        """
        try:
            with get_engine().begin() as conn:
                conn.execute(
                    text("DELETE FROM queue_entries WHERE execution_id = :execution_id"),
                    {"execution_id": execution_id}
                )
            return True
        except Exception as e:
            logger.warning(
                "queue_repository: delete failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False

    def get(self, execution_id: str) -> Optional[dict]:
        """
        Fetch single queue entry by execution_id.

        Args:
            execution_id: Entry to fetch

        Returns:
            Row dict if found, None if not found or error
        """
        if not execution_id:
            return None
        try:
            with get_engine().connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT execution_id, shop_id, position, status,
                               start_time, expected_finish, created_at
                        FROM queue_entries
                        WHERE execution_id = :execution_id
                    """),
                    {"execution_id": execution_id}
                )
                row = result.fetchone()
                if row is None:
                    return None
                return dict(row._mapping)
        except Exception as e:
            logger.warning(
                "queue_repository: get failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return None    

    def load_by_shop(self, shop_id: str) -> list:
        """
        Fetch all entries for one shop ordered by position ASC.

        Args:
            shop_id: Shop identifier

        Returns:
            List of row dicts ordered by position ascending.
            Empty list on failure.
        """
        try:
            with get_engine().connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT execution_id, shop_id, position, status,
                               start_time, expected_finish, created_at,
                               target_ready_time, show_order_time
                        FROM queue_entries
                        WHERE shop_id = :shop_id
                        ORDER BY position ASC,
                                 COALESCE(target_ready_time, expected_finish) ASC,
                                 created_at ASC
                    """),
                    {"shop_id": shop_id}
                )
                return [dict(row._mapping) for row in result]
        except Exception as e:
            logger.warning(
                "queue_repository: load_by_shop failed shop_id=%s: %s",
                shop_id, str(e)
            )
            return []
        
    def update_target_ready_time(
        self,
        execution_id: str,
        target_ready_time: float,
        show_order_time: float = None,
    ) -> bool:
        """
        Persist target_ready_time and show_order_time for queue ordering.

        Args:
            execution_id:      Entry to update
            target_ready_time: Ordering key — unix timestamp
            show_order_time:   Dashboard visibility time — unix timestamp (optional)
                               NULL-safe — will not overwrite existing value if None

        Returns:
            True on success, False on failure
        """
        try:
            with get_engine().begin() as conn:
                conn.execute(
                    text("""
                        UPDATE queue_entries
                        SET target_ready_time = :target_ready_time,
                            show_order_time   = COALESCE(:show_order_time, show_order_time)
                        WHERE execution_id = :execution_id
                    """),
                    {
                        "execution_id": execution_id,
                        "target_ready_time": target_ready_time,
                        "show_order_time": show_order_time,
                    }
                )
            return True
        except Exception as e:
            logger.warning(
                "queue_repository: update_target_ready_time failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False    

    def load_all(self) -> list:
        """
        Fetch all entries ordered by shop_id, position ASC.
        Used on restart rebuild only.

        Returns:
            List of all row dicts.
            Empty list on failure.
        """
        try:
            with get_engine().connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT execution_id, shop_id, position, status,
                               start_time, expected_finish, created_at
                        FROM queue_entries
                        ORDER BY shop_id ASC, position ASC
                    """)
                )
                return [dict(row._mapping) for row in result]
        except Exception as e:
            logger.warning(
                "queue_repository: load_all failed: %s", str(e)
            )
            return []


# Ensure table exists at import time
_ensure_table()

# Single shared instance
queue_repository = QueueRepository()

__all__ = ["queue_repository", "QueueRepository"]