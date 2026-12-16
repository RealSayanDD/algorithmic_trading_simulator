import os

if os.name == "nt":
    os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT_RUNTIME", "1")

os.environ.setdefault("DATABASE_URL", "sqlite://")

import pytest

from src.services.pricing_service import PricingService


@pytest.fixture(autouse=True)
def clear_pricing_cache():
    PricingService.price_cache.clear()
    yield
    PricingService.price_cache.clear()