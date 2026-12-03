import logging

from django.conf import settings
from redis.exceptions import RedisError
from rest_framework.throttling import ScopedRateThrottle

from config.redis_circuit import mark_redis_unavailable, redis_calls_allowed


logger = logging.getLogger("ticketflow")


class SafeScopedRateThrottle(ScopedRateThrottle):
    def allow_request(self, request, view):
        if not settings.THROTTLE_ENABLED:
            return True

        if not redis_calls_allowed():
            return True

        try:
            return super().allow_request(request, view)
        except (RedisError, ConnectionError, TimeoutError, OSError) as exc:
            mark_redis_unavailable()
            logger.warning("Rate-limit cache unavailable: %s", exc)
            return True
