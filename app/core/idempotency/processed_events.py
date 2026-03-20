"""
ProcessedEventsRepository — Phase 7.3

Idempotency guard for order update events.
Prevents duplicate processing when Node retries or sends duplicate events.

🔒 RULES:
- INSERT OR IGNORE via IntegrityError — atomic, race-condition safe
- True  → new event, safe to process
- False → duplicate event or error, skip processing
- TTL cleanup on every insert — keeps table small
- Never raises — all failures return False
- Uses shared engine from app.db.engine — test isolation guaranteed

Table: processed_events
    event_id      TEXT PRIMARY KEY
    execution_id  TEXT
    processed_at  REAL  (unix timestamp)
"""

import logging
import time
from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db.engine import get_engine

logger = logging.getLogger("processed_events")

TTL_SECONDS = 86400  # 24 hours


def _ensure_table() -> None:
    """Create table and index if not exists. Called once at module load."""
    try:
        with get_engine().begin() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS processed_events (
                    event_id      TEXT PRIMARY KEY,
                    execution_id  TEXT,
                    processed_at  REAL NOT NULL
                )
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_processed_events_at
                ON processed_events (processed_at)
            """))
    except Exception as e:
        logger.warning("processed_events: table creation failed: %s", str(e))


class ProcessedEventsRepository:
    """
    SQLAlchemy-backed idempotency store for order update events.

    IntegrityError pattern — atomic deduplication.
    TTL cleanup on every insert — no background job needed.
    Uses shared engine — test isolation via set_engine() guaranteed.
    """

    def insert(self, event_id: str, execution_id: str) -> bool:
        """
        Insert event. Returns True if new, False if duplicate or error.

        Args:
            event_id: Unique event identifier from Node
            execution_id: Python execution ID for correlation

        Returns:
            True  — new event, safe to process
            False — duplicate event OR error, skip processing
        """
        if not event_id or not execution_id:
            logger.warning(
                "processed_events: missing event_id or execution_id — skipping"
            )
            return False

        try:
            with get_engine().begin() as conn:
                # TTL cleanup — delete records older than 24 hours
                cutoff = time.time() - TTL_SECONDS
                conn.execute(
                    text("DELETE FROM processed_events WHERE processed_at < :cutoff"),
                    {"cutoff": cutoff}
                )

                # INSERT — IntegrityError on duplicate PRIMARY KEY
                conn.execute(
                    text(
                        "INSERT INTO processed_events (event_id, execution_id, processed_at) "
                        "VALUES (:event_id, :execution_id, :now)"
                    ),
                    {
                        "event_id": event_id,
                        "execution_id": execution_id,
                        "now": time.time()
                    }
                )
            return True

        except IntegrityError:
            logger.info(
                "processed_events: duplicate event_id=%s skipped", event_id
            )
            return False

        except Exception as e:
            logger.warning(
                "processed_events: insert failed event_id=%s: %s",
                event_id, str(e)
            )
            return False


# Ensure table exists at import time
_ensure_table()

# Single shared instance
processed_events = ProcessedEventsRepository()

__all__ = ["processed_events", "ProcessedEventsRepository"]