"""
Metrics Handler — Phase 14.

In-process counters per event_type. No external libs. No DB.

🔒 DESIGN:
    - Counters keyed by event_type — simple dict
    - Thread-safe increment via threading.Lock
    - get_metrics() returns snapshot copy — no live reference exposure
    - reset_metrics() for test isolation only
    - stdlib only
"""

import logging
import threading
from app.events.event_models import Event

logger = logging.getLogger(__name__)

_counters: dict[str, int] = {}
_lock: threading.Lock = threading.Lock()


def metrics_handler(event: Event) -> None:
    try:
        with _lock:
            _counters[event.event_type] = _counters.get(event.event_type, 0) + 1
    except Exception:
        logger.warning("Failed to increment metric for event: %s", event.event_type)


def get_metrics() -> dict[str, int]:
    """Return snapshot copy of current counters."""
    with _lock:
        return dict(_counters)


def reset_metrics() -> None:
    """Clear all counters. Test isolation only."""
    with _lock:
        _counters.clear()