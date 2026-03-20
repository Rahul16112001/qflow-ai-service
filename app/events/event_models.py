"""
Event Models — Phase 14.

Typed event dataclass. Foundation for all event bus consumers.

🔒 DESIGN:
    - Immutable dataclass — frozen=True
    - schema_version=1 — handlers can branch on version without breaking existing consumers
    - Payload is delta only — no full context dump
    - timestamp is float (time.time()) — no datetime dependency
    - event_id is UUID4 string — unique per event, safe for dedup and tracing
"""

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4
import time


@dataclass(frozen=True)
class Event:
    tenant_id: str
    user_id: str
    event_type: str
    payload: dict[str, Any] = field(default_factory=dict)
    event_id: str = field(default_factory=lambda: str(uuid4()))
    schema_version: int = 1
    timestamp: float = field(default_factory=time.time)