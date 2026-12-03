import os

from .settings import *


THROTTLE_ENABLED = False
TICKET_TOKEN_SECRET_KEY = SECRET_KEY
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "ticketflow-test-cache",
    },
}
DATABASES = {
    **DATABASES,
    "default": {
        **DATABASES["default"],
        "NAME": os.getenv("TEST_DB_NAME", DATABASES["default"]["NAME"]),
        "USER": os.getenv("TEST_DB_USER", "postgres"),
        "PASSWORD": os.getenv(
            "TEST_DB_PASSWORD",
            DATABASES["default"]["PASSWORD"],
        ),
        "HOST": os.getenv("TEST_DB_HOST", DATABASES["default"]["HOST"]),
        "PORT": os.getenv("TEST_DB_PORT", DATABASES["default"]["PORT"]),
    },
}

REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_THROTTLE_CLASSES": [
        "config.throttling.SafeScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        **REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
        "registration": "5/minute",
    },
}
