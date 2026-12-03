import threading
import time


_COOLDOWN_SECONDS = 30
_lock = threading.Lock()
_unavailable_until = 0.0


def redis_calls_allowed():
    with _lock:
        return time.monotonic() >= _unavailable_until


def mark_redis_unavailable():
    global _unavailable_until
    with _lock:
        _unavailable_until = time.monotonic() + _COOLDOWN_SECONDS
