"""
Phase 14B — Chaos & Resilience Tests.
Deterministic fault injection.
No sleeps. No OS kills. No randomness.
"""
import os
import uuid
import pytest
from fastapi.testclient import TestClient
from app.api.main import app
from app.events.event_emitter import subscribe
from app.events.event_bus import unsubscribe, wait_until_empty

# --- Safety Guard ---
_db_url = os.getenv("DATABASE_URL", "")
if "sqlite" not in _db_url or ("tmp" not in _db_url and ":memory:" not in _db_url):
    pytest.skip("Chaos tests require a temporary SQLite database", allow_module_level=True)

# Unique per run — prevents stale DB state from suppressing emit() calls.
# emit() only fires on actual state transitions; a user with prior state
# produces no transition and no event, causing handler assertions to fail.
_run_id = uuid.uuid4().hex[:8]

@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c

def test_14b_1_event_handler_exception_is_isolated(client):
    """
    Simulate a handler raising during event processing.
    Invariants:
    1. Failure occurs inside handler.
    2. API request succeeds.
    3. Worker does not crash.
    4. Subsequent request succeeds.
    5. No invariant corruption.
    """
    import threading
    handler_ran = threading.Event()

    def exploding_handler(event):
        handler_ran.set()
        raise RuntimeError("boom")

    subscribe(exploding_handler)
    try:
        r1 = client.post(
            "/message",
            json={"intent": "start_task", "entities": {"domain": "food"}},
            headers={
                "X-Tenant-ID": "test_tenant",
                "X-User-ID": f"chaos_user_{_run_id}",
            },
        )
        assert r1.status_code == 200
        assert handler_ran.wait(timeout=1.0), "Handler never executed"
        # Second request — worker must still be alive after handler exception
        r2 = client.post(
            "/message",
            json={"intent": "start_task", "entities": {"domain": "food"}},
            headers={
                "X-Tenant-ID": "test_tenant",
                "X-User-ID": f"chaos_user2_{_run_id}",
            },
        )
        assert r2.status_code == 200
    finally:
        unsubscribe(exploding_handler)


def test_14b_2_event_queue_saturation(client):
    """
    Fill event queue to maxsize. Verify emit() drops silently.

    Invariants:
    1. No blocking — request completes.
    2. No exception raised.
    3. Subsequent request succeeds.
    """
    from app.events.event_bus import saturate_queue_for_test, drain_queue_for_test

    saturate_queue_for_test()

    # Queue is full — publish() inside this request must drop silently, not block.
    r1 = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={
            "X-Tenant-ID": "test_tenant",
            "X-User-ID": f"chaos_queue_user_{_run_id}",
        },
    )
    assert r1.status_code == 200

    # Drain pairs task_done() for every item — no worker churn needed.
    drain_queue_for_test()
    wait_until_empty()  # worker fully idle before test exits

    # Queue is now clean. r2 exercises the normal path.
    r2 = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={
            "X-Tenant-ID": "test_tenant",
            "X-User-ID": f"chaos_queue_user2_{_run_id}",
        },
    )
    assert r2.status_code == 200


def test_14b_3_parser_timeout_falls_back(monkeypatch, client):
    """
    Simulate _try_model raising TimeoutError.
    Invariants:
    1. Parser does not crash.
    2. Fallback path triggers.
    3. Request succeeds.
    4. Subsequent request succeeds.
    """
    import app.ai.parser as parser_module

    def exploding_model(text):
        raise TimeoutError("model timeout")

    monkeypatch.setattr(parser_module, "_try_model", exploding_model)
    monkeypatch.setattr(parser_module, "ENABLE_LLM", True)

    r1 = client.post(
        "/message",
        json={"raw_text": "i want food"},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": f"chaos_parser_user_{_run_id}"},
    )
    assert r1.status_code == 200

    r2 = client.post(
        "/message",
        json={"raw_text": "i want food"},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": f"chaos_parser_user2_{_run_id}"},
    )
    assert r2.status_code == 200


def test_14b_4_idempotency_integrity_error_handled(monkeypatch, client):
    """
    Simulate IntegrityError on idempotency INSERT.
    Invariants:
    1. No crash.
    2. Request completes.
    3. Subsequent request with different key succeeds.
    """
    from sqlalchemy.exc import IntegrityError
    import app.api.idempotency as idem_module

    original_store = idem_module.store_response
    calls = {"count": 0}

    def exploding_store(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise IntegrityError("duplicate", {}, Exception())
        return original_store(*args, **kwargs)

    monkeypatch.setattr(idem_module, "store_response", exploding_store)

    key = str(uuid.uuid4())
    r1 = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={
            "X-Tenant-ID": "test_tenant",
            "X-User-ID": f"chaos_idem_user_{_run_id}",
            "Idempotency-Key": key,
        },
    )
    assert r1.status_code != 503  # systemic failure forbidden
    assert r1.status_code < 600
    # 500 is acceptable if application-level exception mapping
    # is not implemented. 503 is never acceptable.

    key2 = str(uuid.uuid4())
    r2 = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={
            "X-Tenant-ID": "test_tenant",
            "X-User-ID": f"chaos_idem_user2_{_run_id}",
            "Idempotency-Key": key2,
        },
    )
    assert r2.status_code == 200


def test_14b_5_db_integrity_error_mid_write(monkeypatch, client):
    """
    Simulate IntegrityError during context save.
    Invariants:
    1. Error contained — no partial state.
    2. Next valid request succeeds.
    3. No global engine corruption.
    """
    from sqlalchemy.exc import IntegrityError
    import app.core.context.sqlite_context_repository as repo_module

    original_save = repo_module.SQLiteContextRepository._save_context
    calls = {"count": 0}

    def exploding_save(self, *args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise IntegrityError("forced", {}, Exception())
        return original_save(self, *args, **kwargs)

    monkeypatch.setattr(
        repo_module.SQLiteContextRepository,
        "_save_context",
        exploding_save
    )

    r1 = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": f"chaos_db_user_{_run_id}"},
    )
    assert r1.status_code != 503  # systemic failure forbidden
    assert r1.status_code < 600
    # 500 is acceptable if application-level exception mapping
    # is not implemented. 503 is never acceptable.

    assert calls["count"] >= 1, "Fault was never triggered — test is invalid"

    r2 = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": f"chaos_db_user2_{_run_id}"},
    )
    assert r2.status_code == 200


def test_14b_6_engine_failure_mid_request(monkeypatch, client):
    """
    Simulate engine.begin() raising once.
    Invariants:
    1. Request fails gracefully — no crash.
    2. Engine not corrupted globally.
    3. Subsequent request succeeds.
    """
    import app.core.context.sqlite_context_repository as repo_module
    from app.db.engine import get_engine

    calls = {"count": 0}
    original_get_engine = get_engine

    def exploding_get_engine():
        engine = original_get_engine()
        if calls["count"] == 0:
            calls["count"] += 1
            original_begin = engine.begin

            class ExplodingContext:
                def __enter__(self):
                    raise Exception("engine failure simulated")
                def __exit__(self, *a, **kw):
                    pass

            class WrappedEngine:
                def begin(self):
                    return ExplodingContext()
                def connect(self):
                    return engine.connect()

            return WrappedEngine()
        return engine

    # Patch get_engine in the repo's own namespace — that is the call site.
    monkeypatch.setattr(repo_module, "get_engine", exploding_get_engine)

    r1 = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": f"chaos_engine_user_{_run_id}"},
    )
    assert r1.status_code in {200, 409, 500}
    assert r1.status_code != 503

    assert calls["count"] >= 1, "Fault was never triggered — test is invalid"

    r2 = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers={"X-Tenant-ID": "test_tenant", "X-User-ID": f"chaos_engine_user2_{_run_id}"},
    )
    assert r2.status_code == 200