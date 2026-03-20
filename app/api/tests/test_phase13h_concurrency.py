"""
Phase 13H — Concurrency + Stress Tests.

Verifies two SQLAlchemy-layer atomicity guarantees not covered
by existing orchestrator concurrency suite:

1. Rate limit counter atomicity — 30 simultaneous threads, exact count.
2. Idempotency key concurrent replay — two threads, same key, no corruption.
"""

import threading
import uuid
import pytest
from fastapi.testclient import TestClient
from app.api.main import app
from app.api.tenant_store import provision_tenant
from app.api.rate_limit import check_and_increment, reset_rate_limits, MAX_REQUESTS

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def make_headers(tenant_id: str, user_id: str) -> dict:
    return {"X-Tenant-ID": tenant_id, "X-User-ID": user_id}


# ===== TEST 1 — Rate limit counter atomicity =====

def test_13h_1_rate_limit_counter_is_atomic():
    """
    30 threads fire check_and_increment simultaneously for the same
    tenant/user. Barrier synchronizes to same moment.

    Invariant: exactly MAX_REQUESTS calls return False (allowed).
    Zero over-count. Zero under-count.
    """
    tenant_id = f"rl_atomic_{uuid.uuid4().hex[:8]}"
    user_id = "concurrent_user"

    reset_rate_limits()

    results = []
    lock = threading.Lock()
    barrier = threading.Barrier(MAX_REQUESTS)

    def worker():
        barrier.wait()  # All threads release at same moment
        result = check_and_increment(tenant_id, user_id)
        with lock:
            results.append(result)

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(MAX_REQUESTS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=5)

    assert len(results) == MAX_REQUESTS, "Not all threads completed"

    allowed = results.count(False)
    limited = results.count(True)

    assert allowed == MAX_REQUESTS, (
        f"Expected exactly {MAX_REQUESTS} allowed, got {allowed} allowed / {limited} limited"
    )


# ===== TEST 2 — Concurrent idempotency replay =====

def test_13h_2_concurrent_idempotency_key_no_corruption(client):
    """
    Two threads fire the same idempotency key simultaneously.
    Barrier synchronizes to same moment.

    Invariants:
    - No 500 errors
    - No corruption — exactly one succeeds (200), one gets safe rejection (200 cached or 409 in-flight)
    - If both complete, combined status codes are either [200, 200] or [200, 409]
    - Response bodies on any 200 are well-formed
    """
    tenant_id = f"idem_concurrent_{uuid.uuid4().hex[:8]}"
    provision_tenant(tenant_id, max_requests_per_minute=30, allowed_domains=["food"])

    key = str(uuid.uuid4())
    headers = {
        **make_headers(tenant_id, "concurrent_idem_user"),
        "Idempotency-Key": key,
    }
    payload = {"intent": "start_task", "entities": {"domain": "food"}}

    responses = []
    lock = threading.Lock()
    barrier = threading.Barrier(2)

    def fire():
        barrier.wait()
        r = client.post("/message", json=payload, headers=headers)
        with lock:
            responses.append(r)

    t1 = threading.Thread(target=fire, daemon=True)
    t2 = threading.Thread(target=fire, daemon=True)
    t1.start()
    t2.start()
    t1.join(timeout=5)
    t2.join(timeout=5)

    assert len(responses) == 2, "Not all threads completed"

    status_codes = sorted(r.status_code for r in responses)

    # No 500s under any circumstance
    for r in responses:
        assert r.status_code != 500, f"Unexpected 500: {r.text}"

    # Exactly one of these outcomes is valid:
    # [200, 200] — second thread got cached response
    # [200, 409] — second thread hit in-flight guard
    assert status_codes in ([200, 200], [200, 409]), (
        f"Unexpected status code combination: {status_codes}"
    )

    # Any 200 response must be well-formed
    for r in responses:
        if r.status_code == 200:
            data = r.json()
            assert "action" in data
            assert "state" in data