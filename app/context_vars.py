"""
Request-scoped context variables — Phase 16C.

Stores correlation_id and tenant_id for the lifetime of a request.
Safe for async and threaded use — no shared mutable state.
"""
from typing import Optional
from contextvars import ContextVar

correlation_id_var: ContextVar[str] = ContextVar("correlation_id", default="_unknown")
tenant_id_var: ContextVar[str] = ContextVar("tenant_id", default="_unknown")

# Phase 7.2 — Trace correlation (None sentinel — not set means not available)
request_id_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
execution_id_var: ContextVar[Optional[str]] = ContextVar("execution_id", default=None)
user_id_var: ContextVar[Optional[str]] = ContextVar("user_id", default=None)