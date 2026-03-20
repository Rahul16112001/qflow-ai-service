"""
app/core/learning/learning_repository.py

Phase 17 — LearningRepository

Structured SQLite storage for all learning signals.
Source of truth for training data collection.

Tables:
  interaction_events    — full interaction record per request
  tool_events           — per-tool call within an interaction
  conversation_outcomes — high-level outcome labels

🔒 RULES:
- Never raises — all methods try/except
- _ensure_tables() called in __init__
- WAL mode + synchronous=NORMAL
- JSON fields encoded on save, decoded on read
- save_interaction returns lastrowid — 0 on failure
- Singleton: learning_repository
"""

import json
import logging
import sqlite3
import time

logger = logging.getLogger("learning_repository")

from app.config import config
DB_PATH = getattr(config, "LEARNING_DB_PATH", "learning.db")


class LearningRepository:

    def __init__(self, db_path: str = DB_PATH) -> None:
        self._db_path = db_path
        self._ensure_tables()

    def _ensure_tables(self) -> None:
        try:
            with sqlite3.connect(self._db_path, timeout=5) as conn:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute("PRAGMA synchronous=NORMAL;")
                conn.execute("PRAGMA foreign_keys=ON;")
                conn.executescript("""
                    CREATE TABLE IF NOT EXISTS interaction_events (
                        id           INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id      TEXT NOT NULL,
                        message      TEXT NOT NULL,
                        model_used   TEXT NOT NULL,
                        tool_name    TEXT,
                        tools_called TEXT NOT NULL DEFAULT '[]',
                        response     TEXT NOT NULL DEFAULT '',
                        success      INTEGER NOT NULL DEFAULT 1,
                        latency_ms   REAL NOT NULL DEFAULT 0.0,
                        domain       TEXT NOT NULL DEFAULT 'food',
                        created_at   REAL NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS tool_events (
                        id             INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id        TEXT NOT NULL,
                        interaction_id INTEGER NOT NULL
                            REFERENCES interaction_events(id),
                        tool_name      TEXT NOT NULL,
                        params         TEXT NOT NULL DEFAULT '{}',
                        success        INTEGER NOT NULL DEFAULT 1,
                        error          TEXT,
                        created_at     REAL NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS conversation_outcomes (
                        id         INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id    TEXT NOT NULL,
                        outcome    TEXT NOT NULL,
                        metadata   TEXT NOT NULL DEFAULT '{}',
                        created_at REAL NOT NULL
                    );

                    CREATE INDEX IF NOT EXISTS idx_interaction_user
                        ON interaction_events(user_id);
                    CREATE INDEX IF NOT EXISTS idx_interaction_model
                        ON interaction_events(model_used);
                    CREATE INDEX IF NOT EXISTS idx_interaction_success
                        ON interaction_events(success);
                    CREATE INDEX IF NOT EXISTS idx_interaction_created_at
                        ON interaction_events(created_at);
                    CREATE INDEX IF NOT EXISTS idx_tool_interaction
                        ON tool_events(interaction_id);
                    CREATE INDEX IF NOT EXISTS idx_outcome_user
                        ON conversation_outcomes(user_id);
                """)
        except Exception as e:
            logger.warning(
                "learning_repository: _ensure_tables failed: %s", str(e)
            )

    # ── Interaction events ────────────────────────────────────────────────────

    def save_interaction(
        self,
        user_id: str,
        message: str,
        model_used: str,
        tools_called: list,
        response: str,
        success: bool,
        latency_ms: float,
        domain: str,
    ) -> int:
        try:
            tools_called = tools_called if isinstance(tools_called, list) else []
            tool_name = tools_called[0] if tools_called else None
            latency_ms = float(latency_ms) if isinstance(latency_ms, (int, float)) else 0.0
            now = time.time()
            with sqlite3.connect(self._db_path, timeout=5) as conn:
                cursor = conn.execute("""
                    INSERT INTO interaction_events
                        (user_id, message, model_used, tool_name,
                         tools_called, response, success,
                         latency_ms, domain, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    user_id,
                    message,
                    model_used,
                    tool_name,
                    json.dumps(tools_called, default=str),
                    response or "",
                    1 if success else 0,
                    latency_ms,
                    domain or "food",
                    now,
                ))
                return cursor.lastrowid or 0
        except Exception as e:
            logger.warning(
                "learning_repository: save_interaction failed: %s", str(e)
            )
            return 0

    def save_tool_event(
        self,
        user_id: str,
        interaction_id: int,
        tool_name: str,
        params: dict,
        success: bool,
        error: str = None,
    ) -> None:
        try:
            now = time.time()
            with sqlite3.connect(self._db_path, timeout=5) as conn:
                conn.execute("""
                    INSERT INTO tool_events
                        (user_id, interaction_id, tool_name,
                         params, success, error, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    user_id,
                    interaction_id,
                    tool_name,
                    json.dumps(params if isinstance(params, dict) else {}, default=str),
                    1 if success else 0,
                    error,
                    now,
                ))
        except Exception as e:
            logger.warning(
                "learning_repository: save_tool_event failed: %s", str(e)
            )

    def save_outcome(
        self,
        user_id: str,
        outcome: str,
        metadata: dict,
    ) -> None:
        try:
            now = time.time()
            with sqlite3.connect(self._db_path, timeout=5) as conn:
                conn.execute("""
                    INSERT INTO conversation_outcomes
                        (user_id, outcome, metadata, created_at)
                    VALUES (?, ?, ?, ?)
                """, (
                    user_id,
                    outcome,
                    json.dumps(metadata if isinstance(metadata, dict) else {}, default=str),
                    now,
                ))
        except Exception as e:
            logger.warning(
                "learning_repository: save_outcome failed: %s", str(e)
            )

    # ── Read methods ──────────────────────────────────────────────────────────

    def get_interactions(
        self,
        user_id: str = None,
        model_used: str = None,
        success: bool = None,
        limit: int = 100,
    ) -> list:
        try:
            limit = limit if isinstance(limit, int) and limit > 0 else 100
            conditions = []
            params = []

            if user_id is not None:
                conditions.append("user_id = ?")
                params.append(user_id)
            if model_used is not None:
                conditions.append("model_used = ?")
                params.append(model_used)
            if success is not None:
                conditions.append("success = ?")
                params.append(1 if success else 0)

            where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
            params.append(limit)

            with sqlite3.connect(self._db_path, timeout=5) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(f"""
                    SELECT * FROM interaction_events
                    {where}
                    ORDER BY created_at DESC
                    LIMIT ?
                """, params).fetchall()

                result = []
                for r in rows:
                    row = dict(r)
                    try:
                        row["tools_called"] = json.loads(row["tools_called"])
                    except Exception:
                        row["tools_called"] = []
                    result.append(row)
                return result

        except Exception as e:
            logger.warning(
                "learning_repository: get_interactions failed: %s", str(e)
            )
            return []

    def get_stats(self) -> dict:
        try:
            with sqlite3.connect(self._db_path, timeout=5) as conn:
                conn.row_factory = sqlite3.Row

                # Total + success rate
                row = conn.execute("""
                    SELECT
                        COUNT(*) as total,
                        SUM(success) as successes
                    FROM interaction_events
                """).fetchone()
                total = row["total"] or 0
                successes = row["successes"] or 0
                success_rate = round(successes / total, 4) if total > 0 else 0.0

                # Model usage
                model_rows = conn.execute("""
                    SELECT model_used, COUNT(*) as cnt
                    FROM interaction_events
                    GROUP BY model_used
                """).fetchall()
                model_usage = {r["model_used"]: r["cnt"] for r in model_rows}

                # Tool usage
                tool_rows = conn.execute("""
                    SELECT tool_name, COUNT(*) as cnt
                    FROM tool_events
                    WHERE tool_name IS NOT NULL
                    GROUP BY tool_name
                """).fetchall()
                tool_usage = {r["tool_name"]: r["cnt"] for r in tool_rows}

                # Outcome counts
                outcome_rows = conn.execute("""
                    SELECT outcome, COUNT(*) as cnt
                    FROM conversation_outcomes
                    GROUP BY outcome
                """).fetchall()
                outcome_counts = {r["outcome"]: r["cnt"] for r in outcome_rows}

                return {
                    "total_interactions": total,
                    "success_rate":       success_rate,
                    "model_usage":        model_usage,
                    "tool_usage":         tool_usage,
                    "outcome_counts":     outcome_counts,
                }

        except Exception as e:
            logger.warning(
                "learning_repository: get_stats failed: %s", str(e)
            )
            return {
                "total_interactions": 0,
                "success_rate":       0.0,
                "model_usage":        {},
                "tool_usage":         {},
                "outcome_counts":     {},
            }


learning_repository = LearningRepository()