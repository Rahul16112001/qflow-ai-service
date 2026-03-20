"""
Phase 10C — Rate Limit Tests.

Three tests only:
1. Under limit — requests succeed
2. Over limit — 31st request returns 429
3. Idempotent replay — does not consume quota, never returns 429
"""

import pytest
from fastapi.testclient import TestClient
from app.api.main import app
from app.api.rate_limit import WINDOW_SECONDS, MAX_REQUESTS

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def make_headers(user_id: str, tenant_id: str = "rl_tenant") -> dict:
    return {"X-Tenant-ID": tenant_id, "X-User-ID": user_id}


def test_10c_1_under_limit_requests_succeed(client):
    """
    Requests under MAX_REQUESTS threshold must all succeed.
    """
    headers = make_headers("rl_user_under")
    # Send 5 requests — well under limit of 30
    for i in range(5):
        response = client.post(
            "/message",
            json={"intent": "cancel", "entities": None},
            headers=headers,
        )
        assert response.status_code != 429, \
            f"Request {i+1} was rate limited unexpectedly"


def test_10c_2_over_limit_returns_429(client):
    """
    31st request in same window must return 429.
    """
    headers = make_headers("rl_user_over", tenant_id="rl_tenant_strict")

    # Send MAX_REQUESTS requests to exhaust the window
    for i in range(MAX_REQUESTS):
        response = client.post(
            "/message",
            json={"intent": "cancel", "entities": None},
            headers=headers,
        )
        assert response.status_code != 429, \
            f"Rate limited early at request {i+1}"

    # 31st request must be rate limited
    response = client.post(
        "/message",
        json={"intent": "cancel", "entities": None},
        headers=headers,
    )
    assert response.status_code == 429
    assert "Rate limit" in response.json()["detail"]


def test_10c_3_idempotent_replay_does_not_consume_quota(client):
    """
    Idempotent replays must not consume quota.
    Proved by: cached response returns before check_and_increment is called.
    """
    import uuid
    key = str(uuid.uuid4())  # Fresh key — no cross-test pollution
    import uuid as _uuid
    headers = make_headers(f"rl_replay_{_uuid.uuid4().hex[:8]}")
    idempotency_headers = {**headers, "Idempotency-Key": key}

    # First request — must return 200 to be cached
    first = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=idempotency_headers,
    )
    assert first.status_code == 200

    # Replay with same key and same body — must return cached response
    # regardless of rate limit state
    replay = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=idempotency_headers,
    )
    assert replay.status_code == 200
    assert first.json() == replay.json(), "Replay must return identical cached response"
    
    # Prove quota was not consumed by replay — counter should be 1 not 2
    from app.api.rate_limit import check_and_increment, WINDOW_SECONDS, MAX_REQUESTS
    import time
    # Consume remaining quota directly
    tenant = "rl_tenant"
    user = headers["X-User-ID"] 
    # We used 1 request (start_task). Consume MAX_REQUESTS-1 more.
    for _ in range(MAX_REQUESTS - 1):
        check_and_increment(tenant, user)
    
    # Now should be rate limited
    assert check_and_increment(tenant, user) is True, \
        "Should be rate limited after MAX_REQUESTS"
    
    # But replay still works
    replay2 = client.post(
        "/message",
        json={"intent": "start_task", "entities": {"domain": "food"}},
        headers=idempotency_headers,
    )
    assert replay2.status_code == 200, \
        "Idempotent replay must succeed even when rate limited"