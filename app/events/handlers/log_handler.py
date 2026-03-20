"""
Log Handler — Phase 14.

Structured JSON log line per event.

🔒 DESIGN:
    - One log line per event — guaranteed regardless of formatter
    - Full JSON string logged directly — no extra= dependency
    - Payload included as-is — no double serialization
    - try/except — logging never breaks the worker
    - stdlib only
"""

import json
import logging
from app.events.event_models import Event

logger = logging.getLogger(__name__)


def log_handler(event: Event) -> None:
    try:
        log_record = {
            "event_id": event.event_id,
            "event_type": event.event_type,
            "tenant_id": event.tenant_id,
            "user_id": event.user_id,
            "schema_version": event.schema_version,
            "timestamp": event.timestamp,
            "payload": event.payload,
        }
        logger.info(json.dumps(log_record, separators=(",", ":")))
    except Exception:
        logger.warning("Failed to serialize event for logging")