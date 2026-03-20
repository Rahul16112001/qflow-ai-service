"""
app/core/memory/memory_repository.py

Phase 15 — MemoryRepository

Structured SQLite storage for all memory types.
Source of truth for AI memory layer.
Fast reads — no embedding needed.

Tables:
  preference_memory  — dietary, cuisine, price preferences
  behavior_memory    — shop visits, search patterns
  order_memory       — past orders with items
  session_memory     — short-lived context with TTL

🔒 RULES:
- Never raises — all methods try/except
- _ensure_tables() called in __init__
- clear_expired_sessions() called inside get_session() before SELECT
- Uses same SQLite pattern as existing services
- Singleton: memory_repository
"""

import json
import logging
import sqlite3
import time
from app.config import config


logger = logging.getLogger("memory_repository")

DB_PATH = getattr(config, "MEMORY_DB_PATH", "memory.db")



class MemoryRepository:
    """
    SQLite-backed storage for all memory types.
    Singleton created at module level.
    """

    def __init__(self, db_path: str = DB_PATH) -> None:
        self._db_path = db_path
        self._ensure_tables()

    # ── Table setup ───────────────────────────────────────────────────────────

    def _ensure_tables(self) -> None:
        try:
            with sqlite3.connect(self._db_path, timeout=5) as conn:
             conn.execute("PRAGMA journal_mode=WAL;")
             conn.execute("PRAGMA synchronous=NORMAL;")
             conn.executescript("""
                    CREATE TABLE IF NOT EXISTS preference_memory (
                        id          INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id     TEXT NOT NULL,
                        memory_type TEXT NOT NULL,
                        key         TEXT NOT NULL,
                        value       TEXT NOT NULL,
                        updated_at  REAL NOT NULL,
                        UNIQUE(user_id, memory_type, key)
                    );

                    CREATE TABLE IF NOT EXISTS behavior_memory (
                        id          INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id     TEXT NOT NULL,
                        event_type  TEXT NOT NULL,
                        data        TEXT NOT NULL DEFAULT '{}',
                        created_at  REAL NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS order_memory (
                        id          INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id     TEXT NOT NULL,
                        order_id    TEXT NOT NULL UNIQUE,
                        shop_id     TEXT NOT NULL,
                        items       TEXT NOT NULL DEFAULT '[]',
                        total       REAL NOT NULL DEFAULT 0.0,
                        created_at  REAL NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS session_memory (
                        id          INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id     TEXT NOT NULL,
                        key         TEXT NOT NULL,
                        value       TEXT NOT NULL DEFAULT '{}',
                        expires_at  REAL NOT NULL,
                        UNIQUE(user_id, key)
                    );

                    CREATE INDEX IF NOT EXISTS idx_preference_user
                        ON preference_memory(user_id);
                    CREATE INDEX IF NOT EXISTS idx_behavior_user
                        ON behavior_memory(user_id);
                    CREATE INDEX IF NOT EXISTS idx_behavior_user_event
                        ON behavior_memory(user_id, event_type);            
                    CREATE INDEX IF NOT EXISTS idx_order_user
                        ON order_memory(user_id);
                    CREATE INDEX IF NOT EXISTS idx_session_user_key
                        ON session_memory(user_id, key);
                    CREATE INDEX IF NOT EXISTS idx_session_expires
                        ON session_memory(expires_at);      
                """)
        except Exception as e:
            logger.warning("memory_repository: _ensure_tables failed: %s", str(e))

    # ── Preference memory ─────────────────────────────────────────────────────

    def save_preference(
        self, user_id: str, memory_type: str, key: str, value: str
    ) -> None:
        if not isinstance(user_id, str) or not user_id:
          return
        try:
            now = time.time()
            with sqlite3.connect(self._db_path) as conn:
                conn.execute("""
                    INSERT INTO preference_memory
                        (user_id, memory_type, key, value, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, memory_type, key)
                    DO UPDATE SET value=excluded.value,
                                  updated_at=excluded.updated_at
                """, (user_id, memory_type, key, value, now))
        except Exception as e:
            logger.warning("memory_repository: save_preference failed: %s", str(e))

    def get_preferences(self, user_id: str) -> list:
        try:
            with sqlite3.connect(self._db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute("""
                    SELECT memory_type, key, value, updated_at
                    FROM preference_memory
                    WHERE user_id = ?
                    ORDER BY updated_at DESC
                """, (user_id,)).fetchall()
                return [dict(r) for r in rows]
        except Exception as e:
            logger.warning("memory_repository: get_preferences failed: %s", str(e))
            return []

    # ── Behavior memory ───────────────────────────────────────────────────────

    def save_behavior(
        self, user_id: str, event_type: str, data: dict
    ) -> None:
        if not isinstance(user_id, str) or not user_id:
          return
        try:
            now = time.time()
            with sqlite3.connect(self._db_path) as conn:
                conn.execute("""
                    INSERT INTO behavior_memory
                        (user_id, event_type, data, created_at)
                    VALUES (?, ?, ?, ?)
                """, (user_id, event_type, json.dumps(data if isinstance(data, dict) else {}, default=str), now))
        except Exception as e:
            logger.warning("memory_repository: save_behavior failed: %s", str(e))

    def get_behaviors(
        self, user_id: str, event_type: str = None
    ) -> list:
        try:
            with sqlite3.connect(self._db_path) as conn:
                conn.row_factory = sqlite3.Row
                if event_type:
                    rows = conn.execute("""
                        SELECT event_type, data, created_at
                        FROM behavior_memory
                        WHERE user_id = ? AND event_type = ?
                        ORDER BY created_at DESC
                    """, (user_id, event_type)).fetchall()
                else:
                    rows = conn.execute("""
                        SELECT event_type, data, created_at
                        FROM behavior_memory
                        WHERE user_id = ?
                        ORDER BY created_at DESC
                    """, (user_id,)).fetchall()
                result = []
                for r in rows:
                    row = dict(r)
                    try:
                        row["data"] = json.loads(row["data"])
                    except Exception:
                        row["data"] = {}
                    result.append(row)
                return result
        except Exception as e:
            logger.warning("memory_repository: get_behaviors failed: %s", str(e))
            return []

    # ── Order memory ──────────────────────────────────────────────────────────

    def save_order(
        self,
        user_id: str,
        order_id: str,
        shop_id: str,
        items: list,
        total: float,
    ) -> None:
        if not isinstance(user_id, str) or not user_id:
          return
        try:
            now = time.time()
            with sqlite3.connect(self._db_path) as conn:
                conn.execute("""
                    INSERT OR IGNORE INTO order_memory
                        (user_id, order_id, shop_id, items, total, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    user_id, order_id, shop_id,
                    json.dumps(items),
                    total if isinstance(total, (int, float)) else 0.0,
                    now,
                ))
        except Exception as e:
            logger.warning("memory_repository: save_order failed: %s", str(e))

    def get_orders(self, user_id: str, limit: int = 10) -> list:
        try:
            limit = limit if isinstance(limit, int) and limit > 0 else 10
            with sqlite3.connect(self._db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute("""
                    SELECT order_id, shop_id, items, total, created_at
                    FROM order_memory
                    WHERE user_id = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                """, (user_id, limit)).fetchall()
                result = []
                for r in rows:
                    row = dict(r)
                    try:
                        row["items"] = json.loads(row["items"])
                    except Exception:
                        row["items"] = []
                    result.append(row)
                return result
        except Exception as e:
            logger.warning("memory_repository: get_orders failed: %s", str(e))
            return []

    # ── Session memory ────────────────────────────────────────────────────────

    def save_session(
        self, user_id: str, key: str, value, ttl_seconds: int
    ) -> None:
        if not isinstance(user_id, str) or not user_id:
          return
        try:
            expires_at = time.time() + (
                ttl_seconds if isinstance(ttl_seconds, int) and ttl_seconds > 0
                else 3600
            )
            with sqlite3.connect(self._db_path) as conn:
                conn.execute("""
                    INSERT INTO session_memory
                        (user_id, key, value, expires_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(user_id, key)
                    DO UPDATE SET value=excluded.value,
                                  expires_at=excluded.expires_at
                """, (user_id, key, json.dumps(value, default=str), expires_at))
        except Exception as e:
            logger.warning("memory_repository: save_session failed: %s", str(e))

    def get_session(self, user_id: str, key: str):
        try:
            # Prune expired sessions before reading
            #line removed will added into bootstrap at step 8
            with sqlite3.connect(self._db_path) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute("""
                    SELECT value FROM session_memory
                    WHERE user_id = ? AND key = ?
                    AND expires_at > ?
                """, (user_id, key, time.time())).fetchone()
                if row is None:
                    return None
                try:
                    return json.loads(row["value"])
                except Exception:
                    return None
        except Exception as e:
            logger.warning("memory_repository: get_session failed: %s", str(e))
            return None

    def clear_expired_sessions(self) -> None:
        try:
            with sqlite3.connect(self._db_path) as conn:
                conn.execute("""
                    DELETE FROM session_memory
                    WHERE expires_at <= ?
                """, (time.time(),))
        except Exception as e:
            logger.warning(
                "memory_repository: clear_expired_sessions failed: %s", str(e)
            )

memory_repository = MemoryRepository()