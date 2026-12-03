"""
Phase 4.1: Hold Cancellation Tests

Tests for cancelling session holds, releasing seats, and email notifications.
"""

import pytest
from decimal import Decimal
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch

from bookings.models import SessionHold, SessionSeat, Booking, OutboxEvent
from bookings.services import cancel_session_hold, create_session_seat_hold
from bookings.outbox import SESSION_HOLD_CANCELLATION_EVENT
from events.models import Event, EventSession, Venue, VenueSpace, Seat, TicketTier, Organizer
from users.models import User
from rest_framework.exceptions import PermissionDenied
from django.core.exceptions import ValidationError


@pytest.fixture
def organizer(db):
    """Create an organizer user."""
    user = User.objects.create_user(
        username='organizer1',
        email='organizer@test.com',
        password='testpass123',
        role=User.Role.ORGANIZER
    )
    return Organizer.objects.create(
        user=user,
        organization_name='Test Org',
        verified=True
    )


@pytest.fixture
def venue(db):
    """Create a test venue."""
    return Venue.objects.create(
        name='Test Arena',
        address='123 Test St',
        city='Test City'
    )


@pytest.fixture
def venue_space(db, venue):
    """Create a venue space."""
    return VenueSpace.objects.create(
        venue=venue,
        name='Main Hall',
        capacity=100,
        is_active=True
    )


@pytest.fixture
def seats(db, venue, venue_space):
    """Create multiple physical seats."""
    return [
        Seat.objects.create(
            venue=venue,
            space=venue_space,
            row='A',
            number=i
        )
        for i in range(1, 6)
    ]


@pytest.fixture
def event(db, venue, organizer):
    """Create a test event."""
    now = timezone.now()
    return Event.objects.create(
        name='Test Concert',
        status=Event.Status.PUBLISHED,
        organizer=organizer,
        venue=venue,
        starts_at=now + timedelta(days=7),
        ends_at=now + timedelta(days=7, hours=3),
        description='Test event description'
    )


@pytest.fixture
def session(db, event, venue_space):
    """Create a test event session."""
    now = timezone.now()
    return EventSession.objects.create(
        event=event,
        space=venue_space,
        starts_at=now + timedelta(days=7),
        ends_at=now + timedelta(days=7, hours=3),
        status='scheduled',
        seating_mode='reserved'
    )


@pytest.fixture
def tier(db, event):
    """Create a pricing tier."""
    return TicketTier.objects.create(
        event=event,
        name='Standard',
        price=Decimal('500.00'),
        quantity_available=100
    )


@pytest.fixture
def session_seats(db, session, seats, tier):
    """Create session seats for the test session."""
    return [
        SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier,
            status=SessionSeat.Status.AVAILABLE,
            price=None
        )
        for seat in seats
    ]


@pytest.fixture
def customer(db):
    """Create a customer user."""
    return User.objects.create_user(
        username='customer1',
        email='customer@test.com',
        password='testpass123',
        role=User.Role.CUSTOMER
    )


@pytest.fixture
def staff_user(db):
    """Create a staff user."""
    return User.objects.create_user(
        username='staff1',
        email='staff@test.com',
        password='testpass123',
        is_staff=True
    )


# ============================================================================
# HOLD CANCELLATION SERVICE TESTS
# ============================================================================

class TestCancelSessionHoldService:
    """Test cancel_session_hold() service function."""
    
    def test_cancel_active_hold(self, session, session_seats, customer):
        """Cancel an active hold: mark CANCELLED, release seat."""
        # Create active hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        assert hold.status == SessionHold.Status.ACTIVE
        
        session_seats[0].refresh_from_db()
        assert session_seats[0].status == SessionSeat.Status.HELD
        
        # Cancel hold
        cancelled_hold = cancel_session_hold(
            hold_id=hold.id,
            user=customer,
            reason="Changed my mind"
        )
        
        # Verify cancellation
        assert cancelled_hold.status == SessionHold.Status.CANCELLED
        assert cancelled_hold.cancelled_at is not None
        assert cancelled_hold.cancellation_reason == "Changed my mind"
        
        # Verify seat released
        session_seats[0].refresh_from_db()
        assert session_seats[0].status == SessionSeat.Status.AVAILABLE
        
        # Verify booking cancelled
        booking.refresh_from_db()
        assert booking.status == Booking.Status.CANCELLED
    
    def test_cancel_hold_non_owner_denied(self, session, session_seats, customer):
        """Non-owner cannot cancel hold (403)."""
        # Create hold for customer1
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        
        # Try to cancel as different user
        customer2 = User.objects.create_user(
            username='customer2',
            email='customer2@test.com',
            password='pass',
            role=User.Role.CUSTOMER
        )
        
        with pytest.raises(PermissionDenied):
            cancel_session_hold(
                hold_id=hold.id,
                user=customer2,
                reason="Not authorized"
            )
    
    def test_staff_can_cancel_any_hold(self, session, session_seats, customer, staff_user):
        """Staff can cancel any hold."""
        # Create hold for customer
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        
        # Staff cancels hold
        cancelled_hold = cancel_session_hold(
            hold_id=hold.id,
            user=staff_user,
            reason="Staff cancellation"
        )
        
        assert cancelled_hold.status == SessionHold.Status.CANCELLED
        assert cancelled_hold.cancelled_at is not None
    
    def test_cannot_cancel_expired_hold(self, session, session_seats, customer):
        """Cannot cancel an already expired hold (400)."""
        # Create and expire a hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        
        # Manually mark as EXPIRED
        hold.status = SessionHold.Status.EXPIRED
        hold.save()
        
        # Try to cancel
        with pytest.raises(ValidationError):
            cancel_session_hold(
                hold_id=hold.id,
                user=customer,
                reason="Too late"
            )
    
    def test_cannot_cancel_converted_hold(self, session, session_seats, customer):
        """Cannot cancel a hold already converted to booking (400)."""
        # Create and convert a hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        
        # Manually mark as CONVERTED (payment confirmed)
        hold.status = SessionHold.Status.CONVERTED
        hold.save()
        
        # Try to cancel
        with pytest.raises(ValidationError):
            cancel_session_hold(
                hold_id=hold.id,
                user=customer,
                reason="Too late"
            )
    
    def test_outbox_event_created_for_cancellation(self, session, session_seats, customer):
        """OutboxEvent created when hold cancelled (triggers email)."""
        # Create hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        
        # Cancel hold
        cancel_session_hold(
            hold_id=hold.id,
            user=customer,
            reason="Changed my mind"
        )
        
        # OutboxEvent should be created
        events = OutboxEvent.objects.filter(
            event_type=SESSION_HOLD_CANCELLATION_EVENT,
            aggregate_id=hold.id
        )
        assert events.count() == 1
        
        event = events[0]
        assert event.status == OutboxEvent.Status.PENDING
        assert event.payload.get('session_hold_id') == hold.id
        assert event.payload.get('reason') == "Changed my mind"
    
    def test_cancel_multiple_holds_one_booking(self, session, session_seats, customer):
        """Cancel all holds → booking is cancelled."""
        # Create 3-seat hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id, session_seats[1].id, session_seats[2].id]
        )
        
        holds = SessionHold.objects.filter(booking=booking)
        assert holds.count() == 3
        
        # Cancel each hold
        for hold in holds:
            cancel_session_hold(
                hold_id=hold.id,
                user=customer,
                reason="Cancelled"
            )
        
        # Booking should be cancelled
        booking.refresh_from_db()
        assert booking.status == Booking.Status.CANCELLED
        
        # All seats released
        for i in range(3):
            session_seats[i].refresh_from_db()
            assert session_seats[i].status == SessionSeat.Status.AVAILABLE


# ============================================================================
# EMAIL NOTIFICATION TESTS
# ============================================================================

class TestHoldCancellationEmailNotification:
    """Test hold cancellation email notifications."""
    
    @patch('bookings.email_services.EmailMultiAlternatives')
    def test_cancellation_email_sent(self, mock_email, session, session_seats, customer):
        """Cancellation email sent when hold cancelled."""
        from bookings.email_services import send_hold_cancellation_email
        
        # Create and cancel a hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        
        cancel_session_hold(
            hold_id=hold.id,
            user=customer,
            reason="Changed my mind"
        )
        
        hold.refresh_from_db()
        assert hold.status == SessionHold.Status.CANCELLED
        
        # Send email
        result = send_hold_cancellation_email(hold.id)
        
        # Should send email
        assert result > 0
        
        # Email should mention cancellation
        call_args = mock_email.call_args
        assert 'cancelled' in call_args[1]['subject'].lower()
        assert 'cancelled' in call_args[1]['body'].lower()


# ============================================================================
# API ENDPOINT TESTS
# ============================================================================

class TestCancelSessionHoldAPI:
    """Test cancellation via API endpoint."""
    
    def test_cancel_hold_api_endpoint(self, client, session, session_seats, customer):
        """Test PUT /api/bookings/session-holds/{id}/cancel/ endpoint."""
        # Create hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        
        # Authenticate as customer
        from rest_framework.test import APIClient
        client = APIClient()
        client.force_authenticate(user=customer)
        
        # Cancel via API
        response = client.put(
            f'/api/bookings/session-holds/{hold.id}/cancel/',
            {
                "reason": "Changed my mind"
            },
            format='json'
        )
        
        assert response.status_code == 200
        
        # Verify cancellation
        hold.refresh_from_db()
        assert hold.status == SessionHold.Status.CANCELLED
        assert hold.cancelled_at is not None
