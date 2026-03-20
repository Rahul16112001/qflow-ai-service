#app/core/conftest.py

import pytest
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain
from app.core.domains.shoes_domain import ShoesDomain

@pytest.fixture(autouse=True)
def auto_register_domains():
    """
    Ensure fresh domain registry per test.
    Does NOT touch DB.
    """
    domain_registry.clear()
    domain_registry.register_domain("food", FoodDomain())
    domain_registry.register_domain("shoes", ShoesDomain())
    yield