import os
import django
import pytest
from django.core.cache import cache

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.test_settings')
django.setup()


@pytest.fixture(autouse=True)
def clear_default_cache():
    cache.clear()
