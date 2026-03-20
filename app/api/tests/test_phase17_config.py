"""
Phase 17 — Config Consolidation Tests.
Invariant: All env vars read from single source. Missing required config fails loud.
"""
import pytest


def test_17_1_config_loads_without_error():
    from app.config import config
    assert config is not None


def test_17_2_enable_llm_is_bool():
    from app.config import config
    assert isinstance(config.ENABLE_LLM, bool)


def test_17_3_enable_event_bus_is_bool():
    from app.config import config
    assert isinstance(config.ENABLE_EVENT_BUS, bool)


def test_17_4_use_http_catalog_is_bool():
    from app.config import config
    assert isinstance(config.USE_HTTP_CATALOG, bool)


def test_17_5_crash_timeout_is_int():
    from app.config import config
    assert isinstance(config.CRASH_TIMEOUT_SECONDS, int)
    assert config.CRASH_TIMEOUT_SECONDS > 0


def test_17_6_database_url_has_value():
    from app.config import config
    assert config.DATABASE_URL
    assert len(config.DATABASE_URL) > 0


def test_17_7_production_jwt_secret_enforced(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.delenv("JWT_SECRET", raising=False)

    import importlib
    import app.config as config_module
    with pytest.raises(EnvironmentError, match="JWT_SECRET"):
        importlib.reload(config_module)


def test_17_8_non_production_jwt_secret_optional(monkeypatch):
    monkeypatch.setenv("ENV", "development")
    monkeypatch.delenv("JWT_SECRET", raising=False)

    import importlib
    import app.config as config_module
    reloaded = importlib.reload(config_module)
    assert reloaded.config.JWT_SECRET == "dev-secret-change-in-production!"


def test_17_9_startup_log_emitted(caplog):
    import logging
    import importlib
    import app.config as config_module

    with caplog.at_level(logging.INFO, logger="config"):
        importlib.reload(config_module)

    config_logs = [
        r for r in caplog.records
        if r.name == "config" and r.getMessage() == "config.loaded"
    ]
    assert len(config_logs) >= 1
    assert hasattr(config_logs[0], "ENV")
    assert hasattr(config_logs[0], "DATABASE_URL")


def test_17_10_bool_accepts_true_string(monkeypatch):
    """_bool must accept '1' and 'yes' in addition to 'true'."""
    monkeypatch.setenv("ENABLE_LLM", "1")
    import importlib
    import app.config as config_module
    reloaded = importlib.reload(config_module)
    assert reloaded.config.ENABLE_LLM is True

    monkeypatch.setenv("ENABLE_LLM", "yes")
    reloaded = importlib.reload(config_module)
    assert reloaded.config.ENABLE_LLM is True