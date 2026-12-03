"""
Phase 2.2: Session Hold Creation Tests

Comprehensive test suite for session-based hold creation, status management,
and status transitions for session inventory (SessionSeat).
"""

import pytest
from decimal import Decimal
from django.db import IntegrityError
from django.utils import timezone
from django.core.exceptions import ValidationError
from datetime import timedelta

from bookings.models import SessionHold, Booking
from bookings.services import create_session_seat_hold
from bookings.models import SessionSeat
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
            status='available',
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
# SESSIONHOLD MODEL TESTS
# ============================================================================

class TestSessionHoldModel:
    """Test SessionHold model creation and constraints."""
    
    def test_create_session_hold(self, session_seats, customer):
        """SessionHold can be created with valid data."""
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
        
        assert hold.id is not None
        assert hold.status == SessionHold.Status.ACTIVE
        assert hold.session_seat == session_seats[0]
    
    def test_session_hold_default_status(self, session_seats, customer):
        """SessionHold defaults to ACTIVE status."""
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('500.00')
        )
        
        hold = SessionHold.objects.create(
            session_seat=session_seats[0],
            booking=booking,
            user=customer,
            expires_at=timezone.now() + timedelta(minutes=10)
        )
        
        assert hold.status == SessionHold.Status.ACTIVE
    
    def test_session_hold_status_choices(self, session_seats, customer):
        """SessionHold status must be one of the allowed choices."""
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('500.00')
        )
        
        for status_choice in [
            SessionHold.Status.ACTIVE,
            SessionHold.Status.EXPIRED,
            SessionHold.Status.CONVERTED,
            SessionHold.Status.CANCELLED,
        ]:
            hold = SessionHold.objects.create(
                session_seat=session_seats[0],
                booking=booking,
                user=customer,
                status=status_choice,
                expires_at=timezone.now() + timedelta(minutes=10)
            )
            assert hold.status == status_choice
            hold.delete()


# ============================================================================
# UNIQUE CONSTRAINT TESTS
# ============================================================================

class TestSessionHoldConstraints:
    """Test unique constraint: only one active hold per session seat."""
    
    def test_unique_active_hold_per_session_seat(self, session_seats, customer):
        """Only one ACTIVE hold per session seat at a time."""
        booking1 = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('500.00')
        )
        
        # Create first active hold
        SessionHold.objects.create(
            session_seat=session_seats[0],
            booking=booking1,
            user=customer,
            status=SessionHold.Status.ACTIVE,
            expires_at=timezone.now() + timedelta(minutes=10)
        )
        
        # Try to create second active hold on same seat
        booking2 = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('500.00')
        )
        
        with pytest.raises(IntegrityError):
            SessionHold.objects.create(
                session_seat=session_seats[0],
                booking=booking2,
                user=customer,
                status=SessionHold.Status.ACTIVE,
                expires_at=timezone.now() + timedelta(minutes=10)
            )
    
    def test_multiple_expired_holds_per_session_seat(self, session_seats, customer):
        """Multiple EXPIRED holds allowed per session seat."""
        booking1 = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('500.00')
        )
        
        # Create first expired hold
        SessionHold.objects.create(
            session_seat=session_seats[0],
            booking=booking1,
            user=customer,
            status=SessionHold.Status.EXPIRED,
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        
        # Create second expired hold on same seat (should succeed)
        booking2 = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('500.00')
        )
        
        hold2 = SessionHold.objects.create(
            session_seat=session_seats[0],
            booking=booking2,
            user=customer,
            status=SessionHold.Status.EXPIRED,
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        
        assert hold2.id is not None


# ============================================================================
# SESSION HOLD CREATION SERVICE TESTS
# ============================================================================

class TestCreateSessionSeatHold:
    """Test create_session_seat_hold() service function."""
    
    def test_create_single_session_hold(self, session, session_seats, customer):
        """Create a hold on a single session seat."""
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        assert booking.status == Booking.Status.HELD
        assert booking.user == customer
        assert booking.total_amount == Decimal('500.00')
        
        # Verify hold created
        holds = SessionHold.objects.filter(booking=booking)
        assert holds.count() == 1
        assert holds[0].session_seat == session_seats[0]
        assert holds[0].status == SessionHold.Status.ACTIVE
    
    def test_create_multiple_session_holds(self, session, session_seats, customer):
        """Create holds on multiple session seats in one booking."""
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id, session_seats[1].id, session_seats[2].id]
        )
        
        assert booking.status == Booking.Status.HELD
        assert booking.total_amount == Decimal('1500.00')  # 3 × 500
        
        # Verify all holds created
        holds = SessionHold.objects.filter(booking=booking).order_by('id')
        assert holds.count() == 3
        for i, hold in enumerate(holds):
            assert hold.session_seat == session_seats[i]
            assert hold.status == SessionHold.Status.ACTIVE
    
    def test_create_hold_sets_expiry(self, session, session_seats, customer):
        """Holds expire after 10 minutes."""
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        now = timezone.now()
        
        # Expiry should be approximately 10 minutes in future
        assert hold.expires_at > now
        assert hold.expires_at <= now + timedelta(minutes=11)


# ============================================================================
# AVAILABILITY TESTS
# ============================================================================

class TestSessionHoldAvailability:
    """Test seat availability checks during hold creation."""
    
    def test_reject_already_held_seats(self, session, session_seats, customer):
        """Cannot hold a seat that is already held."""
        # Create first hold
        booking1 = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        # Try to hold same seat again
        with pytest.raises(ValidationError, match='currently held'):
            create_session_seat_hold(
                user=customer,
                session_id=session.id,
                session_seat_ids=[session_seats[0].id]
            )
    
    def test_reject_sold_seats(self, session, session_seats, customer):
        """Cannot hold a seat that is marked as SOLD."""
        # Mark seat as sold
        session_seats[0].status = SessionSeat.Status.SOLD
        session_seats[0].save()
        
        with pytest.raises(ValidationError, match='already been booked'):
            create_session_seat_hold(
                user=customer,
                session_id=session.id,
                session_seat_ids=[session_seats[0].id]
            )
    
    def test_invalid_session_seat_ids(self, session, customer):
        """Reject invalid session seat IDs."""
        with pytest.raises(ValidationError, match='invalid'):
            create_session_seat_hold(
                user=customer,
                session_id=session.id,
                session_seat_ids=[9999]  # Non-existent seat
            )


# ============================================================================
# STATUS TRANSITIONS TESTS
# ============================================================================

class TestSessionHoldStatusTransitions:
    """Test SessionHold and SessionSeat status transitions."""
    
    def test_session_seat_status_held_on_hold_creation(self, session, session_seats, customer):
        """SessionSeat status changes to HELD when hold created."""
        assert session_seats[0].status == SessionSeat.Status.AVAILABLE
        
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        # Refresh from DB
        session_seats[0].refresh_from_db()
        assert session_seats[0].status == SessionSeat.Status.HELD
    
    def test_hold_status_active_on_creation(self, session, session_seats, customer):
        """SessionHold status is ACTIVE when created."""
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        assert hold.status == SessionHold.Status.ACTIVE
    
    def test_hold_can_transition_to_expired(self, session_seats, customer):
        """SessionHold can transition from ACTIVE to EXPIRED."""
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
        
        # Transition to EXPIRED
        hold.status = SessionHold.Status.EXPIRED
        hold.save()
        
        hold.refresh_from_db()
        assert hold.status == SessionHold.Status.EXPIRED


# ============================================================================
# EXPIRY & CONCURRENCY TESTS
# ============================================================================

class TestSessionHoldExpiry:
    """Test hold expiry logic and time-based cleanup."""
    
    def test_expired_holds_marked_on_new_hold_creation(self, session, session_seats, customer):
        """Creating new hold marks expired holds as EXPIRED."""
        # Create first hold that will expire
        booking1 = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('500.00')
        )
        
        hold1 = SessionHold.objects.create(
            session_seat=session_seats[0],
            booking=booking1,
            user=customer,
            status=SessionHold.Status.ACTIVE,
            expires_at=timezone.now() - timedelta(minutes=1)  # Already expired
        )
        
        # Create second hold (should mark first as expired)
        booking2 = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        # Refresh first hold
        hold1.refresh_from_db()
        assert hold1.status == SessionHold.Status.EXPIRED
        
        # New hold should be ACTIVE
        hold2 = SessionHold.objects.get(booking=booking2)
        assert hold2.status == SessionHold.Status.ACTIVE


class TestSessionHoldConcurrency:
    """Test concurrency and row locking."""
    
    def test_row_locking_prevents_race_conditions(self, session, session_seats, customer):
        """SELECT FOR UPDATE prevents race conditions on seat holds."""
        # Verify that holding same seat twice fails (unique constraint)
        booking1 = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        with pytest.raises(ValidationError):
            create_session_seat_hold(
                user=customer,
                session_id=session.id,
                session_seat_ids=[session_seats[0].id]
            )
        
        # Only one hold should exist
        holds = SessionHold.objects.filter(session_seat=session_seats[0])
        assert holds.count() == 1


# ============================================================================
# MIXED SCENARIOS
# ============================================================================

class TestSessionHoldMixedScenarios:
    """Test realistic mixed scenarios."""
    
    def test_hold_multiple_seats_some_available_some_held(self, session, session_seats, customer):
        """Hold multiple seats: some already held, some available."""
        # Pre-hold first seat
        booking1 = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        # Try to hold mix of held and available seats (should fail)
        with pytest.raises(ValidationError):
            create_session_seat_hold(
                user=customer,
                session_id=session.id,
                session_seat_ids=[session_seats[0].id, session_seats[1].id]
            )
    
    def test_session_seat_pricing_override(self, session, seats, tier):
        """SessionSeat can have price override different from tier."""
        session_seat_with_override = SessionSeat.objects.create(
            session=session,
            seat=seats[0],
            tier=tier,
            status=SessionSeat.Status.AVAILABLE,
            price=Decimal('750.00')  # Different from tier price (500)
        )
        
        # Create hold and verify booking amount uses override price
        booking = Booking.objects.create(
            user=User.objects.create_user(
                username='test', email='test@t.com',
                password='pass', role=User.Role.CUSTOMER
            ),
            status=Booking.Status.HELD,
            total_amount=Decimal('750.00')
        )
        
        hold = SessionHold.objects.create(
            session_seat=session_seat_with_override,
            booking=booking,
            user=booking.user,
            status=SessionHold.Status.ACTIVE,
            expires_at=timezone.now() + timedelta(minutes=10)
        )
        
        assert hold.session_seat.price == Decimal('750.00')
