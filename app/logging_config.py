"""
Structured Log Formatter — Phase 16B.

JSON log output for all application loggers.
Every record includes correlation_id, tenant_id, timestamp, level.
"""

import json
import logging
import time
import logging
from app.context_vars import correlation_id_var, tenant_id_var, request_id_var, execution_id_var, user_id_var


class StructuredFormatter(logging.Formatter):
    STANDARD_FIELDS = {
        "timestamp", "level", "logger", "message",
        "correlation_id", "tenant_id",
        "request_id", "execution_id", "user_id"
    }

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)
            ),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "correlation_id": getattr(record, "correlation_id", "_unknown"),
            "tenant_id": getattr(record, "tenant_id", "_unknown"),
            "request_id": getattr(record, "request_id", None),
            "execution_id": getattr(record, "execution_id", None),
            "user_id": getattr(record, "user_id", None),
        }

        # Include any extra fields passed via logger.info("msg", extra={...})
        for key, value in record.__dict__.items():
            if key not in self.STANDARD_FIELDS and not key.startswith("_") and \
               key not in vars(logging.makeLogRecord({})) and \
               key not in {"message", "asctime", "msg", "args", "exc_info",
                           "exc_text", "stack_info", "lineno", "funcName",
                           "created", "msecs", "relativeCreated", "thread",
                           "threadName", "processName", "process",
                           "pathname", "filename", "module", "levelno",
                           "levelname", "name", "taskName"}:
                payload[key] = value

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload)


def configure_logging() -> None:
    formatter = StructuredFormatter()
    context_filter = ContextFilter()
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(logging.INFO)

    if not root.handlers:
        handler.addFilter(context_filter)
        root.addHandler(handler)
    else:
        for h in root.handlers:
            h.setFormatter(formatter)
            if not any(isinstance(f, ContextFilter) for f in h.filters):
                h.addFilter(context_filter)

class ContextFilter(logging.Filter):
    """Injects correlation_id and tenant_id from contextvars into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = correlation_id_var.get()
        record.tenant_id = tenant_id_var.get()
        record.request_id = request_id_var.get(None)
        record.execution_id = execution_id_var.get(None)
        record.user_id = user_id_var.get(None)
        return True