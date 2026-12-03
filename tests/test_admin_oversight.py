"""
Tests for Admin Dashboard Oversight APIs (events, bookings, tickets,
staff assignments, role promotion -> organizer profile, analytics, refunds).
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from bookings.models import (
    Booking,
    BookingItem,
    ConfirmedSeat,
    Payment,
    Refund,
    Ticket,
)
from core.models import AuditLog
from events.models import (
    Event,
    EventSeat,
    EventStaff,
    Organizer,
    Seat,
    TicketTier,
    Venue,
)

User = get_user_model()


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        username='oversight_admin',
        email='oversight_admin@example.com',
        password='admin-password',
        role=User.Role.ADMIN,
    )


@pytest.fixture
def organizer_user(db):
    user = User.objects.create_user(
        username='oversight_org',
        email='oversight_org@example.com',
        password='org-password',
        role=User.Role.ORGANIZER,
    )
    Organizer.objects.create(
        user=user,
        organization_name='Oversight Events Co',
        verified=True,
    )
    return user


@pytest.fixture
def staff_user(db):
    return User.objects.create_user(
        username='oversight_staff',
        email='oversight_staff@example.com',
        password='staff-password',
        role=User.Role.STAFF,
    )


@pytest.fixture
def customer_user(db):
    return User.objects.create_user(
        username='oversight_customer',
        email='oversight_customer@example.com',
        password='customer-password',
        role=User.Role.CUSTOMER,
    )


@pytest.fixture
def event_bundle(db, organizer_user, customer_user):
    venue = Venue.objects.create(
        name='Grand Arena',
        address='100 Main Rd',
        city='Bengaluru',
    )
    event = Event.objects.create(
        name='Tech Summit 2027',
        organizer=organizer_user.organizer_profile,
        venue=venue,
        description='Annual technology conference',
        starts_at=timezone.now() + timedelta(days=10),
        ends_at=timezone.now() + timedelta(days=10, hours=6),
    )
    tier = TicketTier.objects.create(event=event, name='VIP', price=Decimal('500.00'))
    seat = Seat.objects.create(venue=venue, row='A', number=1)
    event_seat = EventSeat.objects.create(event=event, seat=seat, ticket_tier=tier)

    booking = Booking.objects.create(
        user=customer_user,
        status=Booking.Status.CONFIRMED,
        total_amount=Decimal('500.00'),
    )
    item = BookingItem.objects.create(
        booking=booking,
        event_seat=event_seat,
        price=Decimal('500.00'),
    )
    ConfirmedSeat.objects.create(event_seat=event_seat, booking_item=item)
    payment = Payment.objects.create(
        booking=booking,
        amount=Decimal('500.00'),
        status=Payment.Status.SUCCEEDED,
        idempotency_key='oversight-pay-1',
    )
    ticket = Ticket.objects.create(
        booking_item=item,
        ticket_number='TKT-OVERSIGHT-1',
        status=Ticket.Status.ISSUED,
    )
    return {
        'venue': venue,
        'event': event,
        'tier': tier,
        'booking': booking,
        'payment': payment,
        'ticket': ticket,
    }


@pytest.mark.django_db
def test_admin_events_list_and_detail(admin_user, customer_user, event_bundle):
    client = APIClient()

    client.force_authenticate(user=customer_user)
    assert client.get('/api/admin/events/').status_code == status.HTTP_403_FORBIDDEN

    client.force_authenticate(user=admin_user)
    res = client.get('/api/admin/events/')
    assert res.status_code == status.HTTP_200_OK
    results = res.data['results']
    assert len(results) == 1
    assert results[0]['name'] == 'Tech Summit 2027'
    assert results[0]['seat_stats']['sold'] == 1
    assert results[0]['booking_stats']['revenue'] == '500.00'

    detail = client.get(f"/api/admin/events/{event_bundle['event'].id}/")
    assert detail.status_code == status.HTTP_200_OK
    assert detail.data['organizer']['organization_name'] == 'Oversight Events Co'
    assert len(detail.data['ticket_tiers']) == 1
    assert len(detail.data['recent_bookings']) == 1


@pytest.mark.django_db
def test_admin_bookings_and_tickets_list(admin_user, customer_user, event_bundle):
    client = APIClient()

    client.force_authenticate(user=customer_user)
    assert client.get('/api/admin/bookings/').status_code == status.HTTP_403_FORBIDDEN
    assert client.get('/api/admin/tickets/').status_code == status.HTTP_403_FORBIDDEN

    client.force_authenticate(user=admin_user)
    bookings_res = client.get('/api/admin/bookings/')
    assert bookings_res.status_code == status.HTTP_200_OK
    assert bookings_res.data['results'][0]['customer']['username'] == 'oversight_customer'

    tickets_res = client.get('/api/admin/tickets/')
    assert tickets_res.status_code == status.HTTP_200_OK
    ticket_row = tickets_res.data['results'][0]
    assert ticket_row['ticket_number'] == 'TKT-OVERSIGHT-1'
    assert 'verification_token' not in ticket_row
    assert 'signed_token' not in ticket_row


@pytest.mark.django_db
def test_admin_staff_assignment_list_create_and_revoke(admin_user, staff_user, event_bundle):
    client = APIClient()
    client.force_authenticate(user=admin_user)
    event = event_bundle['event']

    create_res = client.post(
        '/api/admin/staff-assignments/',
        {'user_id': staff_user.id, 'event_id': event.id, 'role': EventStaff.Role.GATE_STAFF},
        format='json',
    )
    assert create_res.status_code == status.HTTP_201_CREATED
    assignment_id = create_res.data['id']
    assert create_res.data['status'] == EventStaff.Status.ACTIVE

    list_res = client.get('/api/admin/staff-assignments/')
    assert list_res.status_code == status.HTTP_200_OK
    assert len(list_res.data['results']) == 1

    del_res = client.delete(f'/api/admin/staff-assignments/{assignment_id}/')
    assert del_res.status_code == status.HTTP_204_NO_CONTENT

    assignment = EventStaff.objects.get(id=assignment_id)
    assert assignment.status == EventStaff.Status.REVOKED


@pytest.mark.django_db
def test_promoting_customer_to_organizer_creates_profile(admin_user, customer_user):
    client = APIClient()
    client.force_authenticate(user=admin_user)

    res = client.patch(
        f'/api/admin/users/{customer_user.id}/role/',
        {'role': User.Role.ORGANIZER, 'reason': 'Approved directly'},
        format='json',
    )
    assert res.status_code == status.HTTP_200_OK
    customer_user.refresh_from_db()
    assert customer_user.role == User.Role.ORGANIZER
    assert hasattr(customer_user, 'organizer_profile')
    assert AuditLog.objects.filter(target_id=customer_user.id, target_type='user').exists()


@pytest.mark.django_db
def test_admin_payment_analytics_and_refund_tracking(admin_user, event_bundle):
    Refund.objects.create(
        booking=event_bundle['booking'],
        payment=event_bundle['payment'],
        amount=Decimal('250.00'),
        status=Refund.Status.PENDING,
        idempotency_key='oversight-ref-1',
    )

    client = APIClient()
    client.force_authenticate(user=admin_user)

    analytics_res = client.get('/api/admin/analytics/payments/')
    assert analytics_res.status_code == status.HTTP_200_OK
    assert analytics_res.data['summary']['total_revenue'] == '500.00'

    refund_res = client.get('/api/admin/tracking/refunds/')
    assert refund_res.status_code == status.HTTP_200_OK
    assert refund_res.data['summary']['pending_refunds'] == 1
    assert isinstance(refund_res.data['refunds'], list)
