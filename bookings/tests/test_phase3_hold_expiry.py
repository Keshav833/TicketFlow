"""
Phase 3: Session Hold Expiry & Email Notifications Tests

Tests for automatic 10-minute hold expiry, seat release, and email notifications.
"""

import pytest
from decimal import Decimal
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch, MagicMock

from bookings.models import SessionHold, SessionSeat, Booking, OutboxEvent
from bookings.services import expire_session_holds
from bookings.email_services import (
    send_hold_expiry_email,
    send_hold_confirmation_email,
)
from bookings.outbox import SESSION_HOLD_EXPIRY_EVENT
from events.models import Event, EventSession, Venue, VenueSpace, Seat, TicketTier, Organizer
from users.models import User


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


# ============================================================================
# HOLD EXPIRY SERVICE TESTS
# ============================================================================

class TestExpireSessionHoldsService:
    """Test expire_session_holds() service function."""
    
    def test_no_expired_holds(self, session_seats, customer):
        """No expired holds → returns 0."""
        # Create a hold that's not expired yet
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('500.00')
        )
        
        hold = SessionHold.objects.create(
            session_seat=session_seats[0],
            booking=booking,
            user=customer,
            status=SessionHold.Status.ACTIVE,
            expires_at=timezone.now() + timedelta(minutes=5)  # Still valid
        )
        
        # Update status to HELD
        session_seats[0].status = SessionSeat.Status.HELD
        session_seats[0].save()
        
        count = expire_session_holds()
        
        assert count == 0
        
        # Hold should still be ACTIVE
        hold.refresh_from_db()
        assert hold.status == SessionHold.Status.ACTIVE
    
    def test_expire_single_hold(self, session_seats, customer):
        """Expire a single hold: mark EXPIRED, release seat, mark booking EXPIRED."""
        # Create expired hold (expires_at in the past)
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('500.00')
        )
        
        hold = SessionHold.objects.create(
            session_seat=session_seats[0],
            booking=booking,
            user=customer,
            status=SessionHold.Status.ACTIVE,
            expires_at=timezone.now() - timedelta(minutes=1)  # Expired
        )
        
        # Mark seat as HELD
        session_seats[0].status = SessionSeat.Status.HELD
        session_seats[0].save()
        
        # Expire holds
        count = expire_session_holds()
        
        assert count == 1
        
        # Hold should be EXPIRED
        hold.refresh_from_db()
        assert hold.status == SessionHold.Status.EXPIRED
        
        # Seat should be AVAILABLE again
        session_seats[0].refresh_from_db()
        assert session_seats[0].status == SessionSeat.Status.AVAILABLE
        
        # Booking should be EXPIRED
        booking.refresh_from_db()
        assert booking.status == Booking.Status.EXPIRED
    
    def test_expire_multiple_holds(self, session_seats, customer):
        """Expire multiple holds from the same booking."""
        # Create 3 expired holds
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('1500.00')
        )
        
        holds = []
        for i in range(3):
            hold = SessionHold.objects.create(
                session_seat=session_seats[i],
                booking=booking,
                user=customer,
                status=SessionHold.Status.ACTIVE,
                expires_at=timezone.now() - timedelta(minutes=1)
            )
            holds.append(hold)
            
            session_seats[i].status = SessionSeat.Status.HELD
            session_seats[i].save()
        
        count = expire_session_holds()
        
        assert count == 3
        
        # All holds should be EXPIRED
        for hold in holds:
            hold.refresh_from_db()
            assert hold.status == SessionHold.Status.EXPIRED
        
        # All seats should be AVAILABLE
        for i in range(3):
            session_seats[i].refresh_from_db()
            assert session_seats[i].status == SessionSeat.Status.AVAILABLE
        
        # Booking should be EXPIRED
        booking.refresh_from_db()
        assert booking.status == Booking.Status.EXPIRED
    
    def test_outbox_event_created_for_expiry(self, session_seats, customer):
        """OutboxEvent created for each expired hold (triggers email)."""
        # Create expired hold
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('500.00')
        )
        
        hold = SessionHold.objects.create(
            session_seat=session_seats[0],
            booking=booking,
            user=customer,
            status=SessionHold.Status.ACTIVE,
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        
        session_seats[0].status = SessionSeat.Status.HELD
        session_seats[0].save()
        
        # Expire holds
        count = expire_session_holds()
        
        assert count == 1
        
        # OutboxEvent should be created for this hold
        events = OutboxEvent.objects.filter(
            event_type=SESSION_HOLD_EXPIRY_EVENT,
            aggregate_id=hold.id
        )
        assert events.count() == 1
        
        event = events[0]
        assert event.status == OutboxEvent.Status.PENDING
        assert event.payload.get('session_hold_id') == hold.id
    
    def test_only_held_bookings_marked_expired(self, session_seats, customer):
        """Only HELD bookings are marked EXPIRED; others unaffected."""
        # Create a HELD booking (should be marked EXPIRED)
        held_booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('500.00')
        )
        
        hold1 = SessionHold.objects.create(
            session_seat=session_seats[0],
            booking=held_booking,
            user=customer,
            status=SessionHold.Status.ACTIVE,
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        
        session_seats[0].status = SessionSeat.Status.HELD
        session_seats[0].save()
        
        # Create a CONFIRMED booking with same hold (should NOT be marked EXPIRED)
        confirmed_booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('500.00')
        )
        
        hold2 = SessionHold.objects.create(
            session_seat=session_seats[1],
            booking=confirmed_booking,
            user=customer,
            status=SessionHold.Status.ACTIVE,
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        
        session_seats[1].status = SessionSeat.Status.HELD
        session_seats[1].save()
        
        # Expire holds
        count = expire_session_holds()
        
        assert count == 2
        
        # HELD booking should be EXPIRED
        held_booking.refresh_from_db()
        assert held_booking.status == Booking.Status.EXPIRED
        
        # CONFIRMED booking should still be CONFIRMED
        confirmed_booking.refresh_from_db()
        assert confirmed_booking.status == Booking.Status.CONFIRMED


# ============================================================================
# EMAIL NOTIFICATION TESTS
# ============================================================================

class TestHoldExpiryEmailNotification:
    """Test send_hold_expiry_email() notification."""
    
    @patch('bookings.email_services.EmailMultiAlternatives')
    def test_send_hold_expiry_email(self, mock_email, session_seats, customer):
        """Send hold expiry email notification."""
        # Create expired hold
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.EXPIRED,
            total_amount=Decimal('500.00')
        )
        
        hold = SessionHold.objects.create(
            session_seat=session_seats[0],
            booking=booking,
            user=customer,
            status=SessionHold.Status.EXPIRED,
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        
        # Send email
        result = send_hold_expiry_email(hold.id)
        
        # Should send email
        assert result > 0
        
        # Email should be created with correct subject
        call_args = mock_email.call_args
        assert 'hold has expired' in call_args[1]['subject'].lower()
    
    @patch('bookings.email_services.EmailMultiAlternatives')
    def test_hold_confirmation_email(self, mock_email, session_seats, customer):
        """Send hold confirmation email when hold created."""
        # Create active hold
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('500.00')
        )
        
        hold = SessionHold.objects.create(
            session_seat=session_seats[0],
            booking=booking,
            user=customer,
            status=SessionHold.Status.ACTIVE,
            expires_at=timezone.now() + timedelta(minutes=10)
        )
        
        # Send hold confirmation email
        result = send_hold_confirmation_email(booking.id)
        
        # Should send email
        assert result > 0
        
        # Email should mention 10 minutes
        call_args = mock_email.call_args
        assert '10' in call_args[1]['body'] or '10' in call_args[1]['subject']


# ============================================================================
# MIXED SCENARIOS
# ============================================================================

class TestPhase3ExpireScenarios:
    """Test realistic Phase 3 expiry scenarios."""
    
    def test_full_hold_lifecycle_to_expiry(self, session, session_seats, customer):
        """Full lifecycle: create hold → 10 min passes → auto-expire."""
        from bookings.services import create_session_seat_hold
        
        # 1. Create hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        assert booking.status == Booking.Status.HELD
        
        # Verify hold created with 10-min expiry
        hold = SessionHold.objects.get(booking=booking)
        assert hold.status == SessionHold.Status.ACTIVE
        assert (hold.expires_at - timezone.now()).total_seconds() <= 600
        
        # Verify seat marked HELD
        session_seats[0].refresh_from_db()
        assert session_seats[0].status == SessionSeat.Status.HELD
        
        # 2. Simulate 10 minutes passing (manually update expires_at)
        old_expiry = hold.expires_at
        SessionHold.objects.filter(id=hold.id).update(
            expires_at=timezone.now() - timedelta(seconds=1)  # Expire it
        )
        hold.refresh_from_db()
        assert hold.expires_at < timezone.now()
        
        # 3. Run expiry job
        count = expire_session_holds()
        
        assert count == 1
        
        # 4. Verify results
        hold.refresh_from_db()
        assert hold.status == SessionHold.Status.EXPIRED
        
        session_seats[0].refresh_from_db()
        assert session_seats[0].status == SessionSeat.Status.AVAILABLE
        
        booking.refresh_from_db()
        assert booking.status == Booking.Status.EXPIRED
    
    def test_concurrent_expires_dont_conflict(self, session_seats, customer):
        """Multiple holds from different bookings expire simultaneously."""
        # Create 3 different bookings with expired holds
        for i in range(3):
            booking = Booking.objects.create(
                user=customer,
                status=Booking.Status.HELD,
                total_amount=Decimal('500.00')
            )
            
            hold = SessionHold.objects.create(
                session_seat=session_seats[i],
                booking=booking,
                user=customer,
                status=SessionHold.Status.ACTIVE,
                expires_at=timezone.now() - timedelta(minutes=1)
            )
            
            session_seats[i].status = SessionSeat.Status.HELD
            session_seats[i].save()
        
        # Expire all holds at once
        count = expire_session_holds()
        
        assert count == 3
        
        # All should be properly expired
        for i in range(3):
            session_seats[i].refresh_from_db()
            assert session_seats[i].status == SessionSeat.Status.AVAILABLE
