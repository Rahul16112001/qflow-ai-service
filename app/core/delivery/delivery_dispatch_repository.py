"""
app/core/delivery/delivery_dispatch_repository.py

Phase 11 — DeliveryDispatchRepository

SQLite-backed persistence for delivery dispatch jobs.
Same pattern as queue_repository.py.

Table: delivery_dispatch_jobs
  execution_id    TEXT PRIMARY KEY
  shop_id         TEXT NOT NULL
  dispatch_time   REAL NOT NULL
  delivery_options TEXT         — JSON serialized
  selected_type   TEXT
  attempt_count   INTEGER DEFAULT 0
  status          TEXT DEFAULT 'WAITING'
  created_at      REAL

🔒 RULES:
- Never raises — returns safe defaults on failure
- _ensure_table() called once at module load
- claim() is atomic — WAITING → PROCESSING only if rowcount == 1
- load_due() uses lookahead window — returns WAITING jobs only
"""

import time
import logging
from sqlalchemy import text
from app.db.engine import get_engine

logger = logging.getLogger("delivery_dispatch_repository")


def _ensure_table() -> None:
    """Create table and index if not exists. Called once at module load."""
    try:
        with get_engine().begin() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS delivery_dispatch_jobs (
                    execution_id     TEXT PRIMARY KEY,
                    shop_id          TEXT NOT NULL,
                    dispatch_time    REAL NOT NULL,
                    delivery_options TEXT,
                    selected_type    TEXT,
                    attempt_count    INTEGER DEFAULT 0,
                    status           TEXT DEFAULT 'WAITING',
                    created_at       REAL
                )
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_dispatch_jobs_status_time
                ON delivery_dispatch_jobs (status, dispatch_time)
            """))
    except Exception as e:
        logger.warning("delivery_dispatch_repository: table creation failed: %s", str(e))


_ensure_table()


class DeliveryDispatchRepository:
    """
    Persistence layer for delivery dispatch jobs.

    Called by DeliveryScheduler and DispatchWorker.
    Never called directly by Scheduler or Orchestrator.
    """

    def enqueue(
        self,
        execution_id: str,
        shop_id: str,
        dispatch_time: float,
        delivery_options_json: str,
        selected_type: str,
    ) -> bool:
        """
        Insert new dispatch job. Never replaces existing.

        Returns True on success, False on failure or duplicate.
        """
        try:
            with get_engine().begin() as conn:
                conn.execute(
                    text("""
                        INSERT INTO delivery_dispatch_jobs
                        (execution_id, shop_id, dispatch_time,
                         delivery_options, selected_type, created_at)
                        VALUES
                        (:execution_id, :shop_id, :dispatch_time,
                         :delivery_options, :selected_type, :created_at)
                    """),
                    {
                        "execution_id": execution_id,
                        "shop_id": shop_id,
                        "dispatch_time": dispatch_time,
                        "delivery_options": delivery_options_json,
                        "selected_type": selected_type,
                        "created_at": time.time(),
                    }
                )
            return True
        except Exception as e:
            # Expected failure: duplicate execution_id (PRIMARY KEY violation)
            # Also catches real DB errors — both return False correctly
            logger.warning(
                "delivery_dispatch_repository: enqueue failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False

    def load_due(self, now: float, lookahead_seconds: float) -> list:
        """
        Load WAITING jobs due within lookahead window.

        Args:
            now:               Current unix timestamp
            lookahead_seconds: How far ahead to look

        Returns:
            List of row dicts. Empty list on failure.
        """
        try:
            with get_engine().connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT execution_id, shop_id, dispatch_time,
                               delivery_options, selected_type,
                               attempt_count, status, created_at
                        FROM delivery_dispatch_jobs
                        WHERE status = 'WAITING'
                        AND dispatch_time <= :cutoff
                        ORDER BY dispatch_time ASC
                    """),
                    {"cutoff": now + lookahead_seconds}
                )
                return [dict(row._mapping) for row in result]
        except Exception as e:
            logger.warning(
                "delivery_dispatch_repository: load_due failed: %s", str(e)
            )
            return []

    def claim(self, execution_id: str) -> bool:
        """
        Atomically claim job: WAITING → PROCESSING.

        Returns True only if this caller claimed it.
        Returns False if already claimed by another worker.
        """
        try:
            with get_engine().begin() as conn:
                result = conn.execute(
                    text("""
                        UPDATE delivery_dispatch_jobs
                        SET status = 'PROCESSING'
                        WHERE execution_id = :execution_id
                        AND status = 'WAITING'
                    """),
                    {"execution_id": execution_id}
                )
                return result.rowcount == 1
        except Exception as e:
            logger.warning(
                "delivery_dispatch_repository: claim failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False

    def update_status(self, execution_id: str, status: str) -> bool:
        """
        Update job status.

        Returns True on success, False on failure.
        """
        try:
            with get_engine().begin() as conn:
                conn.execute(
                    text("""
                        UPDATE delivery_dispatch_jobs
                        SET status = :status
                        WHERE execution_id = :execution_id
                    """),
                    {"execution_id": execution_id, "status": status}
                )
            return True
        except Exception as e:
            logger.warning(
                "delivery_dispatch_repository: update_status failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False

    def update_attempt(
        self,
        execution_id: str,
        attempt_count: int,
        next_dispatch_time: float,
    ) -> bool:
        """
        Update attempt count and reschedule dispatch time for retry.
        Resets status to WAITING so load_due() picks it up again.

        Returns True on success, False on failure.
        """
        try:
            with get_engine().begin() as conn:
                conn.execute(
                    text("""
                        UPDATE delivery_dispatch_jobs
                        SET attempt_count  = :attempt_count,
                            dispatch_time  = :next_dispatch_time,
                            status         = 'WAITING'
                        WHERE execution_id = :execution_id
                    """),
                    {
                        "execution_id": execution_id,
                        "attempt_count": attempt_count,
                        "next_dispatch_time": next_dispatch_time,
                    }
                )
            return True
        except Exception as e:
            logger.warning(
                "delivery_dispatch_repository: update_attempt failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False


delivery_dispatch_repository = DeliveryDispatchRepository()