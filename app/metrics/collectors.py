"""
Metrics Collectors — Phase 14.

Thread-safe in-process counters and timing storage.

🔒 DESIGN:
    - increment() — counter increment, thread-safe
    - record_timing() — stores latest + running average
    - get_snapshot() — returns full metrics dict, snapshot copy
    - reset() — test isolation only
    - stdlib only, no external dependencies
"""

import threading
from typing import Any

_lock = threading.Lock()
_counters: dict[str, int] = {}
_timings: dict[str, dict[str, float]] = {}


def increment(metric_name: str, value: int = 1) -> None:
    """Thread-safe counter increment."""
    with _lock:
        _counters[metric_name] = _counters.get(metric_name, 0) + value


def record_timing(metric_name: str, ms: float) -> None:
    """Store latest and running average for a timing metric."""
    if ms < 0:
        return
    with _lock:
        existing = _timings.get(metric_name)
        if existing is None:
            _timings[metric_name] = {"latest_ms": ms, "avg_ms": ms, "count": 1}
        else:
            count = existing["count"] + 1
            avg = ((existing["avg_ms"] * existing["count"]) + ms) / count
            _timings[metric_name] = {"latest_ms": ms, "avg_ms": avg, "count": count}


def get_snapshot() -> dict[str, Any]:
    """Return full metrics snapshot. Copy — no live reference exposed."""
    with _lock:
        return {
            "counters": dict(_counters),
            "timings": {k: dict(v) for k, v in _timings.items()},
        }


def reset() -> None:
    """Clear all metrics. Test isolation only."""
    with _lock:
        _counters.clear()
        _timings.clear()