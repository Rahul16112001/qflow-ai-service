#app/api/tests/conftest.py

import pytest

@pytest.fixture(autouse=True, scope="session")
def provision_test_tenants(isolated_test_database):
    from app.api.tenant_store import provision_tenant

    provision_tenant("test_tenant", max_requests_per_minute=30, allowed_domains=["food", "shoes"])
    provision_tenant("tenant_a", max_requests_per_minute=30, allowed_domains=["food", "shoes"])
    provision_tenant("tenant_b", max_requests_per_minute=30, allowed_domains=["food", "shoes"])
    provision_tenant("tenant_idem", max_requests_per_minute=60, allowed_domains=["food", "shoes"])
    provision_tenant("rl_tenant", max_requests_per_minute=60, allowed_domains=["food", "shoes"])
    provision_tenant("rl_user_over", max_requests_per_minute=60, allowed_domains=["food", "shoes"])
    provision_tenant("rl_tenant_strict", max_requests_per_minute=30, allowed_domains=["food", "shoes"])
    provision_tenant("fallback_tenant", max_requests_per_minute=30, allowed_domains=["food", "shoes"])
    provision_tenant("jwt_tenant", max_requests_per_minute=30, allowed_domains=["food", "shoes"])
    provision_tenant("tenant_read_a", max_requests_per_minute=30, allowed_domains=["food", "shoes"])
    provision_tenant("tenant_read_b", max_requests_per_minute=30, allowed_domains=["food", "shoes"])
    provision_tenant("tenant_alpha", max_requests_per_minute=60, allowed_domains=["food", "shoes"])
    provision_tenant("tenant_beta", max_requests_per_minute=60, allowed_domains=["food", "shoes"])
    provision_tenant("tenant_18b", max_requests_per_minute=100, allowed_domains=["food", "shoes"])
    provision_tenant("tenant_18d", max_requests_per_minute=100, allowed_domains=["food", "shoes"])
    yield


@pytest.fixture(autouse=True)
def reset_rate_limit_state(provision_test_tenants):
    from app.api.rate_limit import reset_rate_limits
    from app.api.tenant_store import _cache

    reset_rate_limits()
    _cache.clear()
    yield