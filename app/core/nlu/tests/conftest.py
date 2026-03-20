"""
app/core/nlu/tests/conftest.py
Pytest configuration for NLU tests.
Ensures domains are registered for all tests.
"""

import pytest
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain
from app.core.domains.shoes_domain import ShoesDomain


@pytest.fixture(scope="session", autouse=True)
def register_domains():
    """
    Register domains once per test session.
    
    This ensures all NLU tests have access to domains
    without depending on main.py startup.
    """
    # Register only if not already registered
    if "food" not in domain_registry.list_domains():
        domain_registry.register_domain("food", FoodDomain())
    
    if "shoes" not in domain_registry.list_domains():
        domain_registry.register_domain("shoes", ShoesDomain())
    
    yield