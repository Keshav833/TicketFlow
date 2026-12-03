import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def clear_default_cache():
    cache.clear()
