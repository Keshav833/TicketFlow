import pytest
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient

from .models import Event, Venue


@pytest.fixture
def event_data(db):
    venue = Venue.objects.create(
        name="LPU Auditorium",
        address="University Campus",
        city="Phagwara",
    )

    now = timezone.now()

    Event.objects.create(
        name="Django Conference",
        venue=venue,
        status=Event.Status.PUBLISHED,
        description="Backend development",
        starts_at=now + timedelta(days=2),
        ends_at=now + timedelta(days=2, hours=3),
    )

    Event.objects.create(
        name="Music Concert",
        venue=venue,
        status=Event.Status.PUBLISHED,
        description="Live music",
        starts_at=now + timedelta(days=3),
        ends_at=now + timedelta(days=3, hours=2),
    )

    return venue


@pytest.mark.django_db
def test_list_events(event_data):
    client = APIClient()

    response = client.get("/api/events/")

    assert response.status_code == 200
    assert response.data["count"] == 2


@pytest.mark.django_db
def test_search_events(event_data):
    client = APIClient()

    response = client.get(
        "/api/events/?search=Django"
    )

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert (
        response.data["results"][0]["name"]
        == "Django Conference"
    )


@pytest.mark.django_db
def test_filter_events_by_venue(event_data):
    client = APIClient()

    response = client.get(
        f"/api/events/?venue={event_data.id}"
    )

    assert response.status_code == 200
    assert response.data["count"] == 2


@pytest.mark.django_db
def test_public_event_list_and_detail_only_include_published_events(event_data):
    venue = event_data
    now = timezone.now()
    draft = Event.objects.create(
        name="Draft Event",
        venue=venue,
        starts_at=now + timedelta(days=4),
        ends_at=now + timedelta(days=4, hours=2),
    )
    published = Event.objects.filter(status=Event.Status.PUBLISHED).first()
    assert published is not None
    client = APIClient()

    response = client.get("/api/events/")
    detail = client.get(f"/api/events/{published.id}/")

    assert response.status_code == 200
    assert response.data["count"] == 2
    assert all(
        result["id"] != draft.id
        for result in response.data["results"]
    )
    assert client.get(f"/api/events/{draft.id}/").status_code == 404
    assert detail.status_code == 200
    assert detail.data["venue_id"] == venue.id