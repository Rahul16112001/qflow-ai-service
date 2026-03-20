"""
Metric Emission Helper — Phase 7.2

Single call site for emitting metrics.
Writes to both event bus (optional) and structured log (always).

🔒 RULES:
- Never raises — metric failure must never affect request path
- Reads correlation vars automatically — no manual passing
- Event bus emission is optional — log emission is always guaranteed
- Never import from orchestrator or domain layer

Usage:
    from app.metrics.emit_metric import emit_metric
    emit_metric("order.confirmed", {"shop_id": "..."})
"""

import logging
from typing import Optional

logger = logging.getLogger("metrics")

# Module-level imports with safe fallback — avoid repeated imports on hot paths
try:
    from app.context_vars import tenant_id_var, user_id_var
except Exception:
    tenant_id_var = None
    user_id_var = None

try:
    from app.metrics.collectors import increment
except Exception:
    increment = None

try:
    from app.events.event_emitter import emit
except Exception:
    emit = None


def emit_metric(
    event_type: str,
    payload: dict = None,
    count: bool = True
) -> None:
    """
    Emit a metric to event bus and structured log.

    Args:
        event_type: Metric name e.g. "order.confirmed", "recovery.triggered"
        payload: Optional extra fields merged into log record
        count: If True, increment in-memory counter (default True)

    Never raises.
    """
    if payload is None:
        payload = {}

    # Read correlation vars — None if not in request context
    try:
        tenant_id = tenant_id_var.get() if tenant_id_var else None
        user_id = user_id_var.get() if user_id_var else None
    except Exception:
        tenant_id = None
        user_id = None

    # Increment in-memory counter
    if count and increment is not None:
        try:
            increment(event_type)
        except Exception:
            pass

    # Emit to event bus (optional — no-op if disabled)
    if emit is not None:
        try:
            emit(
                tenant_id=tenant_id or "_unknown",
                user_id=user_id or "_unknown",
                event_type=event_type,
                payload=payload
            )
        except Exception:
            pass

    # Always write structured log — guaranteed visibility
    # tenant_id and user_id injected automatically by ContextFilter
    # Payload keys protected — cannot overwrite metric fields
    try:
        safe_payload = {
            k: v for k, v in payload.items()
            if k not in {"event_type", "metric_name", "value"}
        }
        logger.info(
            "metric",
            extra={
                "event_type": "METRIC",
                "metric_name": event_type,
                "value": 1,
                **safe_payload
            }
        )
    except Exception:
        pass