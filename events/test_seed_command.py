from io import StringIO

import pytest
from django.core.management import call_command

from events.models import Event, EventSeat, Seat, TicketTier, Venue


@pytest.mark.django_db
def test_seed_benchmark_data_is_repeatable(monkeypatch):
    from events.management.commands import seed_benchmark_data

    monkeypatch.setattr(seed_benchmark_data, "EVENT_COUNT", 2)
    monkeypatch.setattr(seed_benchmark_data, "VENUE_COUNT", 1)
    monkeypatch.setattr(seed_benchmark_data, "SEATS_PER_VENUE", 4)
    monkeypatch.setattr(seed_benchmark_data, "ROWS_PER_VENUE", 2)
    monkeypatch.setattr(seed_benchmark_data, "SEATS_PER_ROW", 2)

    call_command("seed_benchmark_data", stdout=StringIO())
    call_command("seed_benchmark_data", stdout=StringIO())

    events = Event.objects.filter(name__startswith="Phase 0 Benchmark Event ")
    assert events.count() == 2
    assert (
        Venue.objects.filter(
            name__startswith="Phase 0 Benchmark Venue "
        ).count()
        == 1
    )
    assert (
        Seat.objects.filter(
            venue__name__startswith="Phase 0 Benchmark Venue "
        ).count()
        == 4
    )
    assert TicketTier.objects.filter(event__in=events).count() == 2
    assert EventSeat.objects.filter(event__in=events).count() == 8
