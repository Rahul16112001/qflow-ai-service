"""
app/core/delivery/delivery_failure_handler.py
Phase 9.14 — DeliveryFailureHandler
Handles delivery failures — marks record FAILED,
releases rider, logs reason.
Input:  execution_id, reason
Output: None (fire and forget)
🔒 RULES:
- Never raises
- Always attempts to mark delivery FAILED
- Always attempts to release rider
- Logs all failures with execution_id and reason
"""
import logging

import httpx

from app.config import config
from app.core.delivery.delivery_state_adapter import DeliveryStateAdapter
from app.core.resilience.circuit_breaker import CircuitBreaker

logger = logging.getLogger("delivery_failure_handler")


class DeliveryFailureHandler:
    def __init__(self, backend_url: str, internal_api_key: str):
        self._state_adapter = DeliveryStateAdapter(backend_url, internal_api_key)
        self._backend_url = backend_url
        self.internal_api_key = internal_api_key
        # Dedicated circuit breaker for the rider-release call.
        # Shared name means it tracks Node availability independently of
        # DeliveryStateAdapter's own breaker — intentional, so a flaky
        # state-update path doesn't prematurely open the rider-release path
        # and vice versa.
        self._circuit_breaker = CircuitBreaker(
            name="delivery_failure_rider_release",
            failure_threshold=config.CIRCUIT_BREAKER_THRESHOLD,
            open_duration=config.CIRCUIT_BREAKER_OPEN_DURATION,
        )

    # ── Public API ────────────────────────────────────────────────────────────

    def handle(
        self,
        execution_id: str,
        reason: str = "unknown",
    ) -> None:
        """
        Handle delivery failure.

        Marks delivery FAILED in Node DB.
        Releases assigned rider if one exists (decrements activeOrders via
        the Node status endpoint, which now floors at 0).

        Args:
            execution_id: Python execution ID
            reason:       Failure reason for logging

        Never raises.
        """
        if not execution_id:
          return
        logger.warning(
            "delivery_failure: execution_id=%s reason=%s",
            execution_id,
            reason,
        )

        # ── 1. Fetch current delivery record ──────────────────────────────────
        record = self._state_adapter.get(execution_id)
        if not record:
            logger.warning(
                "delivery_failure: no record found execution_id=%s",
                execution_id,
            )
            return

        delivery_id = record.get("delivery_id") or record.get("id")
        rider_id = record.get("rider_id")

        # ── 2. Mark delivery FAILED ───────────────────────────────────────────
        if delivery_id:
            self._state_adapter.update_status(
                delivery_id=delivery_id,
                status="FAILED",
            )

        # ── 3. Release rider if assigned ──────────────────────────────────────
        if rider_id:
            self._release_rider(rider_id)

    # ── Private helpers ───────────────────────────────────────────────────────

    def _release_rider(self, rider_id: str) -> None:
        """
        Release rider back to AVAILABLE status via Node API.

        Routes through the circuit breaker so that if Node is down the call
        fails fast (open circuit) rather than blocking for the full httpx
        timeout on every failure-handling attempt.

        The Node endpoint (PUT /internal/riders/:id/status) decrements
        activeOrders when transitioning to AVAILABLE and clamps to 0, so
        counter integrity is maintained server-side.

        Never raises — all exceptions are caught and logged.
        """
        try:
            self._circuit_breaker.call(self._do_release_rider, rider_id)
        except Exception as exc:
            # Circuit open, network error, or Node returned non-2xx.
            # Log and continue — handle() must never raise.
            logger.warning(
                "delivery_failure: release rider failed rider_id=%s: %s",
                rider_id,
                str(exc),
            )

    def _do_release_rider(self, rider_id: str) -> None:
        """
        Raw HTTP call — called exclusively through the circuit breaker.
        Raises on any transport or HTTP error so the breaker can record
        the failure.
        """
        url = f"{self._backend_url}/internal/riders/{rider_id}/status"
        with httpx.Client(timeout=5.0) as client:
          response = client.put(
            url,
            json={"status": "AVAILABLE"},
            headers={"x-internal-key": self.internal_api_key},
          )
          response.raise_for_status()