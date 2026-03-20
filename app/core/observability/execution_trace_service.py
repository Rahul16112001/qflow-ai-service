"""
app/core/observability/execution_trace_service.py

Phase 12.4 — ExecutionTraceService

Logs every meaningful step inside an execution.
Every AI decision becomes traceable via SQLite.

Table: execution_traces
  id           INTEGER PRIMARY KEY AUTOINCREMENT
  execution_id TEXT NOT NULL
  step         TEXT NOT NULL
  data         TEXT (JSON string)
  timestamp    REAL NOT NULL

🔒 RULES:
- Never raises on any method — log warning and continue
- All failures logged as warnings
- _ensure_table() called in __init__
- Singleton at module level: execution_trace_service
- Same SQLite engine pattern as queue_repository
"""

import time
import json
import logging
from sqlalchemy import text
from app.db.engine import get_engine

logger = logging.getLogger("execution_trace_service")


class ExecutionTraceService:
    """
    Logs execution steps to SQLite for observability.

    Called at key decision points in Orchestrator, Scheduler,
    and DispatchWorker. Never affects business logic.
    """

    def __init__(self) -> None:
        self._ensure_table()

    def _ensure_table(self) -> None:
        """Create table and index if not exists. Called once at init."""
        try:
            with get_engine().begin() as conn:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS execution_traces (
                        id           INTEGER PRIMARY KEY AUTOINCREMENT,
                        execution_id TEXT NOT NULL,
                        step         TEXT NOT NULL,
                        data         TEXT,
                        timestamp    REAL NOT NULL
                    )
                """))
                conn.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_execution_traces_execution_id
                    ON execution_traces (execution_id)
                """))
                conn.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_execution_traces_step
                    ON execution_traces (step)
                """))
        except Exception as e:
            logger.warning(
                "execution_trace_service: table creation failed: %s", str(e)
            )

    def log_step(
        self,
        execution_id: str,
        step: str,
        data: dict = None,
    ) -> None:
        """
        Log one execution step.

        Args:
            execution_id: Execution identifier
            step:         Step name — e.g. "intent_detected", "slot_extracted"
            data:         Optional dict — serialized to JSON

        Never raises.
        """
        try:
            if not execution_id or not step:
                return
            data_json = json.dumps(data) if data is not None else None
            with get_engine().begin() as conn:
                conn.execute(
                    text("""
                        INSERT INTO execution_traces
                        (execution_id, step, data, timestamp)
                        VALUES
                        (:execution_id, :step, :data, :timestamp)
                    """),
                    {
                        "execution_id": execution_id,
                        "step": step,
                        "data": data_json,
                        "timestamp": time.time(),
                    }
                )
        except Exception as e:
            logger.warning(
                "execution_trace_service: log_step failed execution_id=%s step=%s: %s",
                execution_id, step, str(e)
            )

    def get_trace(self, execution_id: str) -> list:
        """
        Fetch all steps for an execution ordered by timestamp.

        Args:
            execution_id: Execution identifier

        Returns:
            List of step dicts ordered by timestamp ASC.
            Empty list on failure.

        Never raises.
        """
        try:
            with get_engine().connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT id, execution_id, step, data, timestamp
                        FROM execution_traces
                        WHERE execution_id = :execution_id
                        ORDER BY timestamp ASC
                    """),
                    {"execution_id": execution_id}
                )
                rows = []
                for row in result:
                    row_dict = dict(row._mapping)
                    if row_dict.get("data"):
                        try:
                            row_dict["data"] = json.loads(row_dict["data"])
                        except Exception:
                            pass
                    rows.append(row_dict)
                return rows
        except Exception as e:
            logger.warning(
                "execution_trace_service: get_trace failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return []

    def clear_trace(self, execution_id: str) -> None:
        """
        Delete all steps for an execution.

        Called after execution completes — cleanup.

        Never raises.
        """
        try:
            with get_engine().begin() as conn:
                conn.execute(
                    text("""
                        DELETE FROM execution_traces
                        WHERE execution_id = :execution_id
                    """),
                    {"execution_id": execution_id}
                )
        except Exception as e:
            logger.warning(
                "execution_trace_service: clear_trace failed execution_id=%s: %s",
                execution_id, str(e)
            )


execution_trace_service = ExecutionTraceService()