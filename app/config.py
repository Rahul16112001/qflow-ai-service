"""
app/config.py
Application Config — Phase 17.

Single source of truth for all environment variables.
Required config raises EnvironmentError at startup — never silently misconfigured.
Optional config uses safe defaults — logged at startup.

All app code imports from here:
    from app.config import config

Config is startup-fixed. No runtime mutation. Restart required for changes.
"""

import os
import logging
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("config")


def _require(key: str) -> str:
    """Read required env var. Raises EnvironmentError if missing or empty."""
    value = os.getenv(key, "").strip()
    if not value:
        raise EnvironmentError(
            f"Required environment variable '{key}' is not set. "
            f"Application cannot start."
        )
    return value


def _optional(key: str, default: str = "") -> str:
    """Read optional env var with safe default."""
    return os.getenv(key, default)


def _bool(key: str, default: str = "false") -> bool:
    """Parse boolean env var. Accepts: 'true', '1', 'yes' (case-insensitive)."""
    return os.getenv(key, default).strip().lower() in {"1", "true", "yes"}


class AppConfig:
    """
    Validated application configuration.

    Instantiated once at import time.
    All values resolved at startup — no lazy reads.
    Config is startup-fixed — changes require restart.
    """

    def __init__(self) -> None:
        # ===== Environment =====
        self.ENV: str = _optional("ENV", "development")

        # ===== Auth =====
        # JWT_SECRET required in production only — preserves existing behavior
        self.JWT_SECRET: str = _optional(
            "JWT_SECRET", _optional("JWT_SECRET", "dev-secret-change-in-production!")
        )
        if self.ENV == "production" and not os.getenv("JWT_SECRET"):
            raise EnvironmentError(
                "JWT_SECRET must be set in production. "
                "Application cannot start."
            )

        # ===== Internal API =====
        # Startup-fixed. Change requires restart.
        self.INTERNAL_API_KEY: str = _optional("INTERNAL_API_KEY", "")

        # ===== Database =====
        self.DATABASE_URL: str = _optional(
            "DATABASE_URL", "sqlite:///qflow_context.db"
        )

        # ===== AI / ML =====
        self.ENABLE_LLM: bool = _bool("ENABLE_LLM", "false")
        self.INTENT_MODEL_PATH: str = _optional(
            "INTENT_MODEL_PATH", "app/ai/models/intent_model.pkl"
        )

        # ===== Event Bus =====
        self.ENABLE_EVENT_BUS: bool = _bool("ENABLE_EVENT_BUS", "false")

        # ===== Execution =====
        self.CRASH_TIMEOUT_SECONDS: int = int(
            _optional("CRASH_TIMEOUT_SECONDS", "300")
        )

        # ===== Backend Services =====
        # NOTE: EXPRESS_BACKEND_URL and BACKEND_URL may point to same service.
        # Confirm with team before merging. Do not merge silently.
        self.EXPRESS_BACKEND_URL: str = _optional(
            "EXPRESS_BACKEND_URL", "http://localhost:4000"
        )
        self.BACKEND_URL: str = _optional(
            "BACKEND_URL", "http://localhost:4000"
        )

        # ===== Catalog =====
        self.USE_HTTP_CATALOG: bool = _bool("USE_HTTP_CATALOG", "false")

        # ===== Discovery =====
        self.DISCOVERY_MAX_SHOPS: int = int(_optional("DISCOVERY_MAX_SHOPS", "3"))
        self.DISCOVERY_ETA_WEIGHT: float = float(_optional("DISCOVERY_ETA_WEIGHT", "0.6"))
        self.DISCOVERY_PRICE_WEIGHT: float = float(_optional("DISCOVERY_PRICE_WEIGHT", "0.4"))

        # ===== Recovery =====
        self.RECOVERY_MAX_ATTEMPTS: int = int(_optional("RECOVERY_MAX_ATTEMPTS", "2"))

        # ===== Scheduler =====
        self.SCHEDULER_QUEUE_LIMIT: int = int(_optional("SCHEDULER_QUEUE_LIMIT", "50"))
        self.QUEUE_WARN_THRESHOLD: float = float(_optional("QUEUE_WARN_THRESHOLD", "0.7"))
        self.ETA_DELAY_THRESHOLD_MINUTES: int = int(_optional("ETA_DELAY_THRESHOLD_MINUTES", "3"))
        self.DEFAULT_RIDER_TRAVEL_TIME: int = int(_optional("DEFAULT_RIDER_TRAVEL_TIME", "12"))
        
        # ===== Shop Capability Defaults =====
        self.DEFAULT_PARALLEL_CAPACITY: int = int(_optional("DEFAULT_PARALLEL_CAPACITY", "1"))
        self.DEFAULT_PREP_TIME_MULTIPLIER: float = float(_optional("DEFAULT_PREP_TIME_MULTIPLIER", "1.0"))

        # ===== Circuit Breaker =====
        self.CIRCUIT_BREAKER_THRESHOLD: int = int(_optional("CIRCUIT_BREAKER_THRESHOLD", "5"))
        self.CIRCUIT_BREAKER_OPEN_DURATION: float = float(_optional("CIRCUIT_BREAKER_OPEN_DURATION", "30.0"))

        # ===== Feature Flags =====
        self.FEATURE_DISCOVERY_ENABLED: bool = _bool("FEATURE_DISCOVERY_ENABLED", "true")
        self.FEATURE_MEMORY_REPLAY: bool = _bool("FEATURE_MEMORY_REPLAY", "true")
        self.FEATURE_RECOVERY_ENGINE: bool = _bool("FEATURE_RECOVERY_ENGINE", "true")
        self.FEATURE_DELIVERY_AI: bool = _bool("FEATURE_DELIVERY_AI", "false")

        # ===== Delivery =====
        self.DELIVERY_AVG_SPEED_KMH: float = float(_optional("DELIVERY_AVG_SPEED_KMH", "25"))
        self.DELIVERY_DISPATCH_BUFFER_MINUTES: int = int(_optional("DELIVERY_DISPATCH_BUFFER_MINUTES", "2"))
        self.DELIVERY_MAX_WAIT_MINUTES: int = int(_optional("DELIVERY_MAX_WAIT_MINUTES", "5"))
        self.RIDER_MAX_LOAD: int = int(_optional("RIDER_MAX_LOAD", "2"))
        self.RIDER_HEARTBEAT_TIMEOUT: int = int(_optional("RIDER_HEARTBEAT_TIMEOUT", "120"))
        self.DELIVERY_COST_WEIGHT: float = float(_optional("DELIVERY_COST_WEIGHT", "0.4"))
        self.DELIVERY_ETA_WEIGHT: float = float(_optional("DELIVERY_ETA_WEIGHT", "0.6"))
        self.DELIVERY_MAX_WAIT_BEFORE_DISPATCH: int = int(_optional("DELIVERY_MAX_WAIT_BEFORE_DISPATCH", "5"))
        self.DISPATCH_SAFETY_WINDOW_SECONDS: int = int(_optional("DISPATCH_SAFETY_WINDOW_SECONDS", "120"))
        self.RIDER_MAX_ASSIGNMENT_ATTEMPTS: int = int(_optional("RIDER_MAX_ASSIGNMENT_ATTEMPTS", "5"))
        self.DELIVERY_RADIUS_DEFAULT_KM: float = float(_optional("DELIVERY_RADIUS_DEFAULT_KM", "5.0"))
        self.SHOP_RIDER_DEFAULT_PRICE: float = float(_optional("SHOP_RIDER_DEFAULT_PRICE", "30"))
        self.QFLOW_RIDER_DEFAULT_PRICE: float = float(_optional("QFLOW_RIDER_DEFAULT_PRICE", "50"))

        # ===== Dispatch Worker =====
        self.DISPATCH_WORKER_INTERVAL_SECONDS: int = int(_optional("DISPATCH_WORKER_INTERVAL_SECONDS", "30"))
        self.DISPATCH_WORKER_LOOKAHEAD_SECONDS: int = int(_optional("DISPATCH_WORKER_LOOKAHEAD_SECONDS", "60"))
        self.MAX_CONVERSATION_HISTORY: int = int(_optional("MAX_CONVERSATION_HISTORY", "50"))
        self.CONVERSATION_MAX_TURNS: int = int(_optional("CONVERSATION_MAX_TURNS", "10"))
        self.OLLAMA_BASE_URL: str = _optional("OLLAMA_BASE_URL", "http://localhost:11434")
        self.OLLAMA_MODEL: str = _optional("OLLAMA_MODEL", "llama3.1:8b")
        self.MAX_REASONING_STEPS: int = int(_optional("MAX_REASONING_STEPS", "5"))
        self.AI_ENABLED: bool = _optional("AI_ENABLED", "true").lower() == "true"
        self.QDRANT_HOST: str = _optional("QDRANT_HOST", "localhost")
        self.QDRANT_PORT: int = int(_optional("QDRANT_PORT", "6333"))
        self.QDRANT_COLLECTION: str = _optional("QDRANT_COLLECTION", "qflow_memory")
        self.EMBEDDING_MODEL: str = _optional("EMBEDDING_MODEL", "nomic-embed-text")
        self.MEMORY_TOP_K: int = int(_optional("MEMORY_TOP_K", "5"))
        self.SESSION_MEMORY_TTL: int = int(_optional("SESSION_MEMORY_TTL", "3600"))
        self.MODEL_REASONING: str = _optional("MODEL_REASONING", "llama3.1:8b")
        self.MODEL_FAST: str      = _optional("MODEL_FAST", "mistral")
        self.MODEL_CHEAP: str     = _optional("MODEL_CHEAP", "phi3")
        self.MODEL_FALLBACK: str  = _optional("MODEL_FALLBACK", "llama3.1:8b")
        self.LEARNING_ENABLED: bool = _optional("LEARNING_ENABLED", "true").lower() == "true"
        self.LEARNING_DB_PATH: str  = _optional("LEARNING_DB_PATH", "learning.db")
        self.DATASET_OUTPUT_PATH: str = _optional("DATASET_OUTPUT_PATH", "datasets/")
        self.BEHAVIOR_CACHE_TTL: int = int(_optional("BEHAVIOR_CACHE_TTL", "300"))
        self.MIN_BEHAVIOR_INTERACTIONS: int = int(_optional("MIN_BEHAVIOR_INTERACTIONS", "5"))
        self.DEFAULT_IDENTITY_TYPE: str = _optional("DEFAULT_IDENTITY_TYPE", "user")
        self.LOOP_GUARD_MAX_TOOL_REPEATS: int = int(_optional("LOOP_GUARD_MAX_TOOL_REPEATS", "3"))
        self.LOOP_GUARD_MAX_TOOL_FAILURES: int = int(_optional("LOOP_GUARD_MAX_TOOL_FAILURES", "2"))
        self.LOOP_GUARD_MAX_EXECUTION_TIME: int = int(_optional("LOOP_GUARD_MAX_EXECUTION_TIME", "30"))
        self.PROMPT_MAX_HISTORY_TURNS: int = int(_optional("PROMPT_MAX_HISTORY_TURNS", "20"))
        self.RATE_LIMIT_REQUESTS: int = int(_optional("RATE_LIMIT_REQUESTS", "100"))
        self.RATE_LIMIT_WINDOW:   int = int(_optional("RATE_LIMIT_WINDOW", "60"))
        
        self._log_startup()

    def _log_startup(self) -> None:
        """Log active config at startup — operators see what is live."""
        logger.info(
            "config.loaded",
            extra={
                "ENV": self.ENV,
                "DATABASE_URL": self.DATABASE_URL,
                "ENABLE_LLM": self.ENABLE_LLM,
                "ENABLE_EVENT_BUS": self.ENABLE_EVENT_BUS,
                "USE_HTTP_CATALOG": self.USE_HTTP_CATALOG,
                "CRASH_TIMEOUT_SECONDS": self.CRASH_TIMEOUT_SECONDS,
                "INTERNAL_API_KEY_SET": bool(self.INTERNAL_API_KEY),
                "JWT_SECRET_SET": bool(os.getenv("JWT_SECRET")),
                "EXPRESS_BACKEND_URL": self.EXPRESS_BACKEND_URL,
                "BACKEND_URL": self.BACKEND_URL,
                "DISCOVERY_MAX_SHOPS": self.DISCOVERY_MAX_SHOPS,
                "FEATURE_DISCOVERY_ENABLED": self.FEATURE_DISCOVERY_ENABLED,
                "FEATURE_MEMORY_REPLAY": self.FEATURE_MEMORY_REPLAY,
                "FEATURE_RECOVERY_ENGINE": self.FEATURE_RECOVERY_ENGINE,
            }
        )


# Single instance — imported everywhere
config = AppConfig()