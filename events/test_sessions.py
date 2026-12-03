from datetime import timedelta

import pytest
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from events.models import Event, EventSession, Venue, VenueSpace
from users.models import User


@pytest.fixture
def venue_space_event(db):
    venue = Venue.objects.create(
        name="Session Test Venue",
        address="1 Session Way",
        city="Test City",
    )
    space = VenueSpace.objects.create(
        venue=venue,
        name="Main Hall",
        capacity=250,
    )
    event = Event.objects.create(
        name="Session Test Event",
        venue=venue,
        status=Event.Status.PUBLISHED,
        starts_at=timezone.now() + timedelta(days=1),
        ends_at=timezone.now() + timedelta(days=1, hours=4),
    )
    return venue, space, event


def create_user(role):
    return User.objects.create_user(
        username=f"phase1_{role}_{User.objects.count()}",
        role=role,
    )


@pytest.mark.django_db
def test_session_time_order_is_validated(venue_space_event):
    _, space, event = venue_space_event
    starts_at = timezone.now() + timedelta(days=2)

    with pytest.raises(ValidationError, match="after its start time"):
        EventSession.objects.create(
            event=event,
            space=space,
            starts_at=starts_at,
            ends_at=starts_at,
        )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            EventSession.objects.bulk_create(
                [
                    EventSession(
                        event=event,
                        space=space,
                        starts_at=starts_at,
                        ends_at=starts_at,
                    )
                ]
            )


@pytest.mark.django_db(transaction=True)
def test_sessions_cannot_overlap_in_a_space_but_cancelled_sessions_do_not_block(
    venue_space_event,
):
    _, space, event = venue_space_event
    starts_at = timezone.now() + timedelta(days=2)
    EventSession.objects.create(
        event=event,
        space=space,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(hours=2),
    )

    with pytest.raises(ValidationError, match="overlapping session"):
        EventSession.objects.create(
            event=event,
            space=space,
            starts_at=starts_at + timedelta(minutes=30),
            ends_at=starts_at + timedelta(hours=3),
        )

    cancelled = EventSession.objects.create(
        event=event,
        space=space,
        starts_at=starts_at + timedelta(minutes=30),
        ends_at=starts_at + timedelta(hours=3),
        status=EventSession.Status.CANCELLED,
    )
    cancelled.status = EventSession.Status.ON_SALE
    with pytest.raises(ValidationError, match="overlapping session"):
        cancelled.save()

    adjacent = EventSession.objects.create(
        event=event,
        space=space,
        starts_at=starts_at + timedelta(hours=2),
        ends_at=starts_at + timedelta(hours=3),
    )
    assert adjacent.pk


@pytest.mark.django_db
def test_venue_and_space_writes_are_admin_only(venue_space_event):
    venue, space, _ = venue_space_event
    client = APIClient()

    for role in (User.Role.ORGANIZER, User.Role.CUSTOMER):
        user = create_user(role)
        client.force_authenticate(user=user)
        assert client.post(
            "/api/venues/",
            {"name": f"{role} Venue", "address": "Address", "city": "City"},
            format="json",
        ).status_code == 403
        assert client.patch(
            f"/api/venues/{venue.pk}/",
            {"name": "Changed Venue"},
            format="json",
        ).status_code == 403
        assert client.delete(
            f"/api/venues/{venue.pk}/",
        ).status_code == 403
        space_list = client.get(
            f"/api/venue-spaces/?venue={venue.pk}",
        )
        if role == User.Role.ORGANIZER:
            assert space_list.status_code == 200
            assert [item["id"] for item in space_list.data["results"]] == [space.pk]
        else:
            assert space_list.status_code == 403
        assert client.post(
            "/api/venue-spaces/",
            {
                "venue": venue.pk,
                "name": f"{role} Space",
                "capacity": 10,
            },
            format="json",
        ).status_code == 403
        assert client.patch(
            f"/api/venue-spaces/{space.pk}/",
            {"capacity": 300},
            format="json",
        ).status_code == 403
        assert client.delete(
            f"/api/venue-spaces/{space.pk}/",
        ).status_code == 403


@pytest.mark.django_db
def test_admin_can_manage_venues_and_spaces(venue_space_event):
    venue, space, _ = venue_space_event
    admin = create_user(User.Role.ADMIN)
    client = APIClient()
    client.force_authenticate(user=admin)

    updated_space = client.patch(
        f"/api/venue-spaces/{space.pk}/",
        {"capacity": 300},
        format="json",
    )
    assert updated_space.status_code == 200
    assert updated_space.data["capacity"] == 300

    created_space = client.post(
        "/api/venue-spaces/",
        {
            "venue": venue.pk,
            "name": "Admin Created Space",
            "capacity": 40,
        },
        format="json",
    )
    assert created_space.status_code == 201
    assert client.delete(
        f"/api/venue-spaces/{created_space.data['id']}/",
    ).status_code == 204

    created_venue = client.post(
        "/api/venues/",
        {"name": "Admin Venue", "address": "Address", "city": "City"},
        format="json",
    )
    assert created_venue.status_code == 201
    assert client.delete(f"/api/venues/{created_venue.data['id']}/").status_code == 204
    assert client.get(f"/api/venues/{venue.pk}/").status_code == 200


@pytest.mark.django_db
def test_public_sessions_are_nested_and_not_returned_for_unpublished_events(
    venue_space_event,
):
    _, space, event = venue_space_event
    starts_at = timezone.now() + timedelta(days=2)
    sessions = [
        EventSession.objects.create(
            event=event,
            space=space,
            starts_at=starts_at + timedelta(days=index),
            ends_at=starts_at + timedelta(days=index, hours=2),
        )
        for index in range(3)
    ]
    client = APIClient()

    detail = client.get(f"/api/events/{event.pk}/")
    assert detail.status_code == 200
    assert [item["id"] for item in detail.data["sessions"]] == [
        session.pk for session in sessions
    ]
    assert detail.data["sessions"][0]["space"]["name"] == space.name

    session_response = client.get(f"/api/events/{event.pk}/sessions/")
    assert session_response.status_code == 200
    assert len(session_response.data) == 3

    event.status = Event.Status.DRAFT
    event.save()
    assert client.get(f"/api/events/{event.pk}/sessions/").status_code == 404


@pytest.mark.django_db(transaction=True)
def test_new_session_invalidates_cached_public_event_detail(venue_space_event):
    _, space, event = venue_space_event
    client = APIClient()

    first_response = client.get(f"/api/events/{event.pk}/")
    assert first_response.status_code == 200
    assert first_response.data["sessions"] == []

    starts_at = timezone.now() + timedelta(days=2)
    EventSession.objects.create(
        event=event,
        space=space,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(hours=1),
    )

    refreshed_response = client.get(f"/api/events/{event.pk}/")
    assert refreshed_response.status_code == 200
    assert len(refreshed_response.data["sessions"]) == 1


@pytest.mark.django_db
def test_event_detail_and_session_lists_have_bounded_query_counts(
    venue_space_event,
    django_assert_num_queries,
):
    _, space, event = venue_space_event
    starts_at = timezone.now() + timedelta(days=2)
    for index in range(5):
        EventSession.objects.create(
            event=event,
            space=space,
            starts_at=starts_at + timedelta(days=index),
            ends_at=starts_at + timedelta(days=index, hours=1),
        )

    client = APIClient()
    cache.clear()
    with django_assert_num_queries(2):
        detail = client.get(f"/api/events/{event.pk}/")
    assert detail.status_code == 200
    assert len(detail.data["sessions"]) == 5

    with django_assert_num_queries(2):
        response = client.get(f"/api/events/{event.pk}/sessions/")
    assert response.status_code == 200
    assert len(response.data) == 5
