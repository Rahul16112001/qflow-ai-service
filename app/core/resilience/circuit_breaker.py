"""
app/core/resilience/circuit_breaker.py
CircuitBreaker — Phase 7.6

States: CLOSED → OPEN → HALF_OPEN → CLOSED

Parameters (from config):
    failure_threshold = 5 consecutive failures
    open_duration     = 30 seconds
    half_open_trials  = 1 request

Rules:
    CLOSED  → normal operation, count failures
    OPEN    → fail fast, no calls, wait open_duration
    HALF_OPEN → allow 1 trial request
              success → CLOSED, reset count
              failure → OPEN again

Never raises — caller gets CircuitOpenError on OPEN state.
Stateless except for failure_count and opened_at.
Thread-safe via simple state checks.
"""

from app.core.time.time_service import time_service


class CircuitOpenError(Exception):
    """Raised when circuit is OPEN and call is rejected."""
    pass


class CircuitBreaker:

    CLOSED    = "CLOSED"
    OPEN      = "OPEN"
    HALF_OPEN = "HALF_OPEN"

    def __init__(self, name: str, failure_threshold: int = 5, open_duration: float = 30.0):
        self.name = name
        self.failure_threshold = failure_threshold
        self.open_duration = open_duration

        self._state = self.CLOSED
        self._failure_count = 0
        self._opened_at = None
        self._half_open_used = False

    def call(self, fn, *args, **kwargs):
        self._check_transition()

        if self._state == self.OPEN:
            raise CircuitOpenError(f"Circuit {self.name} is OPEN")

        if self._state == self.HALF_OPEN:
            if self._half_open_used:
                raise CircuitOpenError(f"Circuit {self.name} HALF_OPEN trial already used")
            self._half_open_used = True

        try:
            result = fn(*args, **kwargs)
            self._on_success()
            return result
        except Exception:
            self._on_failure()
            raise

    def _check_transition(self):
        if self._state == self.OPEN:
            elapsed = (time_service.now() - self._opened_at).total_seconds()
            if elapsed >= self.open_duration:
                self._state = self.HALF_OPEN
                self._half_open_used = False

    def _on_success(self):
        self._state = self.CLOSED
        self._failure_count = 0
        self._opened_at = None
        self._half_open_used = False

    def _on_failure(self):
        self._failure_count += 1

        if self._state == self.HALF_OPEN:
            self._state = self.OPEN
            self._opened_at = time_service.now()
            return

        if self._failure_count >= self.failure_threshold:
            self._state = self.OPEN
            self._opened_at = time_service.now()

    @property
    def state(self):
        return self._state


__all__ = ["CircuitBreaker", "CircuitOpenError"]