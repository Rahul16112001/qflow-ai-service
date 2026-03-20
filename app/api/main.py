"""
app/api/main.py
"""
import signal
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.api.routes import context, execution, message
from app.api.routes import v1_context, v1_execution, v1_timeline
from app.ai.model_loader import load_model
from app.events.event_emitter import start, subscribe
from app.events.handlers.log_handler import log_handler
from app.events.handlers.metrics_handler import metrics_handler
from app.api.middleware.metrics_middleware import MetricsMiddleware
from app.api.middleware.tenant_middleware import TenantMiddleware
from app.api.middleware.audit_middleware import AuditMiddleware
from app.api.routes import internal_metrics
from app.api.dependencies import run_crash_recovery
from app.api.middleware.correlation_middleware import CorrelationMiddleware
from app.api.middleware.rate_limit_middleware import RateLimitMiddleware
from app.logging_config import configure_logging
from app.config import config
from app.api.routes import internal_tenants, internal_memory

logger = logging.getLogger("api.main")


def _handle_shutdown(signum, frame):
    """
    Handle SIGTERM and SIGINT gracefully.
    FastAPI lifespan handles actual cleanup — this logs the signal.
    Never raises.
    """
    try:
        sig_name = signal.Signals(signum).name
        logger.info("api.main: received signal=%s — initiating shutdown", sig_name)
    except Exception:
        pass


# Register signal handlers
try:
    signal.signal(signal.SIGTERM, _handle_shutdown)
    signal.signal(signal.SIGINT,  _handle_shutdown)
except Exception:
    pass


@asynccontextmanager
async def lifespan(app):
    # ── Startup ───────────────────────────────────────────────────────────────
    configure_logging()
    from app.bootstrap import create_orchestrator
    create_orchestrator()
    load_model()
    run_crash_recovery()
    subscribe(log_handler)
    subscribe(metrics_handler)
    start()
    logger.info("api.main: startup complete")

    yield

    # ── Shutdown ──────────────────────────────────────────────────────────────
    logger.info("api.main: shutdown initiated")
    try:
        from app.core.memory.memory_repository import memory_repository
        memory_repository.clear_expired_sessions()
        logger.info("api.main: memory_repository cleanup complete")
    except Exception as e:
        logger.warning("api.main: memory_repository cleanup failed: %s", str(e))

    try:
        from app.bootstrap import _vector_memory_store
        if _vector_memory_store is not None:
            # VectorMemoryStore has no explicit close — connection managed by Qdrant client
            logger.info("api.main: vector_memory_store shutdown noted")
    except Exception as e:
        logger.warning("api.main: vector_memory_store shutdown failed: %s", str(e))

    logger.info("api.main: shutdown complete")


app = FastAPI(title="Qflow AI Service", version="10.0.0", lifespan=lifespan)


# ── Health endpoint ───────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    """
    Health check endpoint.
    Returns service status and key dependency states.
    Never raises.
    """
    try:
        from app.bootstrap import _memory_retriever, _vector_memory_store
        return JSONResponse(
            status_code=200,
            content={
                "status": "ok",
                "version": "10.0.0",
                "services": {
                    "llm":     "configured",
                    "memory":  "ok" if _memory_retriever is not None else "unavailable",
                    "catalog": "configured",
                    "vector":  "ok" if _vector_memory_store is not None else "unavailable",
                }
            }
        )
    except Exception as e:
        logger.warning("api.main: health check failed: %s", str(e))
        return JSONResponse(
            status_code=503,
            content={"status": "error", "error": str(e)}
        )


app.include_router(message.router)
app.include_router(execution.router)
app.include_router(context.router)
app.include_router(v1_context.router)
app.include_router(v1_execution.router)
app.include_router(v1_timeline.router)
app.include_router(internal_metrics.router)
app.include_router(internal_tenants.router, prefix="/internal")
app.include_router(internal_memory.router, prefix="/internal")

app.add_middleware(MetricsMiddleware)
app.add_middleware(TenantMiddleware)
app.add_middleware(AuditMiddleware)
app.add_middleware(
    RateLimitMiddleware,
    requests_per_window=config.RATE_LIMIT_REQUESTS,
    window_seconds=config.RATE_LIMIT_WINDOW,
)
app.add_middleware(CorrelationMiddleware)