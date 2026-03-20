"""
Context Provider — Abstraction Layer

Phase 13C — SQLAlchemy migration. No db_path argument needed.

Provides repository instance without exposing concrete implementation.
Allows swapping storage backend without changing dependents.
"""

from app.core.context.context_repository import ContextRepository
from app.core.context.sqlite_context_repository import SQLiteContextRepository

# Singleton instance — engine wired via app.db.engine
context_repository: ContextRepository = SQLiteContextRepository()

__all__ = ["context_repository"]