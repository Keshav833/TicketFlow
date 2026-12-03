from django.test import override_settings
from rest_framework.throttling import ScopedRateThrottle

from config import redis_circuit
from config.throttling import SafeScopedRateThrottle


@override_settings(THROTTLE_ENABLED=True)
def test_throttle_skips_redis_during_shared_circuit_cooldown(monkeypatch, caplog):
    clock = [100.0]
    monkeypatch.setattr(redis_circuit, "_unavailable_until", 0.0)
    monkeypatch.setattr(redis_circuit.time, "monotonic", lambda: clock[0])

    calls = []

    def cache_failure(self, request, view):
        calls.append(None)
        raise ConnectionError("Redis unavailable")

    monkeypatch.setattr(ScopedRateThrottle, "allow_request", cache_failure)
    throttle = SafeScopedRateThrottle()

    assert throttle.allow_request(None, None) is True
    assert throttle.allow_request(None, None) is True
    assert len(calls) == 1
    assert "Rate-limit cache unavailable: Redis unavailable" in caplog.text
    assert all(record.exc_info is None for record in caplog.records)

    clock[0] += 31
    assert throttle.allow_request(None, None) is True
    assert len(calls) == 2
