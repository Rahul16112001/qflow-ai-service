"""
Timing Utility — Phase 14.

Context manager for latency capture.

🔒 DESIGN:
    - No shared state — each call is fully independent
    - Never raises — timing failure must never break request path
    - Returns float milliseconds
    - stdlib only
"""

import time
from contextlib import contextmanager
from typing import Generator


@contextmanager
def timed_block(label: str) -> Generator[dict, None, None]:
    """
    Context manager that captures elapsed time in milliseconds.

    Usage:
        with timed_block("parser") as t:
            result = parse(text)
        elapsed = t["ms"]

    Never raises. On failure, t["ms"] is -1.0.
    """
    result = {"label": label, "ms": -1.0}
    start = time.perf_counter()
    try:
        yield result
    finally:
        try:
            result["ms"] = (time.perf_counter() - start) * 1000.0
        except Exception:
            result["ms"] = -1.0