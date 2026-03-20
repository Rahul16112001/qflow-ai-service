"""
Event Emitter — Phase 14.

Public API for emitting events. Thin facade over event_bus.

🔒 DESIGN:
    - emit() is the single call site for all event production
    - Callers pass delta payload only — no full context dump
    - Bus disabled by default — emit() is a no-op when disabled
    - start_bus() called once at app startup
"""

import logging
from app.events.event_models import Event
from app.events.event_bus import publish, register_handler, start_bus

logger = logging.getLogger(__name__)


def emit(
    tenant_id: str,
    user_id: str,
    event_type: str,
    payload: dict,
) -> None:
    """
    Build and publish an Event.
    No-op if bus is disabled.
    """
    event = Event(
        tenant_id=tenant_id,
        user_id=user_id,
        event_type=event_type,
        payload=payload,
    )
    publish(event)


def subscribe(handler) -> None:
    """Register a handler. Duplicate-safe via event_bus guard."""
    register_handler(handler)


def start() -> None:
    """Start the event bus worker. Call once at app startup."""
    start_bus()