"""
Database Engine — Phase 13A/13D.

Single SQLAlchemy engine instance for the entire application.
All repositories and modules must use get_engine() — not module-level import.

🔒 DESIGN:
    - DATABASE_URL env var controls backend — SQLite for dev/test, Postgres for production
    - connect_args only applied for SQLite — Postgres does not support check_same_thread
    - WAL mode enabled for SQLite via event listener
    - Single engine instance — get_engine() returns current engine
    - set_engine() allows test isolation via temp DB
    - dispose_engine() cleans up connection pool

🔒 KNOWN DEBT:
    - Phases 13C-13F replace raw sqlite3 connections with this engine
    - Phase 13G removes all sqlite3 imports
"""

import os
import logging
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)

from app.config import config
DATABASE_URL = config.DATABASE_URL

_is_sqlite = DATABASE_URL.startswith("sqlite")

_connect_args = {"check_same_thread": False} if _is_sqlite else {}

# Default engine — module-level for backward compatibility
engine: Engine = create_engine(
    DATABASE_URL,
    connect_args=_connect_args,
    pool_pre_ping=True,
)


@event.listens_for(engine, "connect")
def _on_connect(dbapi_connection, connection_record):
    """Enable WAL mode for SQLite connections."""
    if _is_sqlite:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()


# Private current engine — repositories use get_engine()
_engine: Engine = engine


def get_engine() -> Engine:
    """Return current engine. Use this in all repositories — not module-level import."""
    return _engine


def set_engine(new_engine: Engine) -> None:
    """Replace current engine. Used for test isolation via temp DB."""
    global _engine
    _engine = new_engine


def dispose_engine() -> None:
    """Dispose current engine connection pool."""
    _engine.dispose()


def verify_connection() -> bool:
    """
    Verify database connection.
    Returns True if connection successful, False otherwise.
    Never raises.
    """
    try:
        with _engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("db_engine: connection verified url=%s", DATABASE_URL)
        return True
    except Exception as e:
        logger.error("db_engine: connection failed — %s", e)
        return False