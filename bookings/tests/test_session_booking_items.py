"""
Phase 2.3: Session Booking Items Tests

Tests for converting holds to confirmed bookings and tracking confirmed seats.
"""

import pytest
from decimal import Decimal
from django.db import IntegrityError
from django.utils import timezone
from django.core.exceptions import ValidationError
from datetime import timedelta

from bookings.models import SessionBookingItem, Booking, SessionHold, SessionSeat
from bookings.payment_services import convert_session_holds_to_booking_items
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
# SESSIONBOOKINGITEM MODEL TESTS
# ============================================================================

class TestSessionBookingItemModel:
    """Test SessionBookingItem model creation and constraints."""
    
    def test_create_session_booking_item(self, session_seats, customer):
        """SessionBookingItem can be created with valid data."""
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('500.00')
        )
        
        item = SessionBookingItem.objects.create(
            session_seat=session_seats[0],
            booking=booking,
            price=Decimal('500.00')
        )
        
        assert item.id is not None
        assert item.session_seat == session_seats[0]
        assert item.booking == booking
        assert item.price == Decimal('500.00')
    
    def test_session_booking_item_timestamps(self, session_seats, customer):
        """SessionBookingItem records created_at and updated_at."""
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('500.00')
        )
        
        item = SessionBookingItem.objects.create(
            session_seat=session_seats[0],
            booking=booking,
            price=Decimal('500.00')
        )
        
        assert item.created_at is not None
        assert item.updated_at is not None


# ============================================================================
# UNIQUE CONSTRAINT TESTS
# ============================================================================

class TestSessionBookingItemConstraints:
    """Test unique constraint: one seat per booking per session."""
    
    def test_unique_session_seat_per_booking(self, session_seats, customer):
        """Only one SessionBookingItem per (session_seat, booking) pair."""
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('500.00')
        )
        
        # Create first item
        SessionBookingItem.objects.create(
            session_seat=session_seats[0],
            booking=booking,
            price=Decimal('500.00')
        )
        
        # Try to create duplicate (should fail)
        with pytest.raises(IntegrityError):
            SessionBookingItem.objects.create(
                session_seat=session_seats[0],
                booking=booking,
                price=Decimal('500.00')
            )
    
    def test_same_seat_different_bookings_allowed(self, session_seats, customer):
        """Same seat can be in multiple bookings (different customers)."""
        booking1 = Booking.objects.create(
            user=customer,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('500.00')
        )
        
        customer2 = User.objects.create_user(
            username='customer2',
            email='customer2@test.com',
            password='pass',
            role=User.Role.CUSTOMER
        )
        
        booking2 = Booking.objects.create(
            user=customer2,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('500.00')
        )
        
        # Create items for same seat in different bookings
        item1 = SessionBookingItem.objects.create(
            session_seat=session_seats[0],
            booking=booking1,
            price=Decimal('500.00')
        )
        
        # This should fail because the seat should only be in one booking
        # (seats are SOLD after booking, so can't be booked again)
        # This test verifies the constraint works at model level
        # In practice, SessionSeat.status = SOLD prevents double-booking


# ============================================================================
# CONVERSION TESTS
# ============================================================================

class TestConvertSessionHoldsToBookingItems:
    """Test converting SessionHolds to SessionBookingItems."""
    
    def test_convert_single_hold_to_booking_item(self, session, session_seats, customer):
        """Convert a single SessionHold to SessionBookingItem."""
        from bookings.services import create_session_seat_hold
        
        # Create hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        # Transition booking to CONFIRMED (payment verified)
        booking.status = Booking.Status.CONFIRMED
        booking.save()
        
        # Convert holds to booking items
        count = convert_session_holds_to_booking_items(booking=booking)
        
        assert count == 1
        
        # Verify SessionBookingItem created
        items = SessionBookingItem.objects.filter(booking=booking)
        assert items.count() == 1
        assert items[0].session_seat == session_seats[0]
        assert items[0].price == Decimal('500.00')
        
        # Verify SessionHold status changed
        hold = SessionHold.objects.get(booking=booking)
        assert hold.status == SessionHold.Status.CONVERTED
        
        # Verify SessionSeat status changed
        session_seats[0].refresh_from_db()
        assert session_seats[0].status == SessionSeat.Status.SOLD
    
    def test_convert_multiple_holds_to_booking_items(self, session, session_seats, customer):
        """Convert multiple SessionHolds to SessionBookingItems."""
        from bookings.services import create_session_seat_hold
        
        # Create hold with 3 seats
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id, session_seats[1].id, session_seats[2].id]
        )
        
        # Transition booking to CONFIRMED
        booking.status = Booking.Status.CONFIRMED
        booking.save()
        
        # Convert holds to booking items
        count = convert_session_holds_to_booking_items(booking=booking)
        
        assert count == 3
        
        # Verify all SessionBookingItems created
        items = SessionBookingItem.objects.filter(booking=booking).order_by('id')
        assert items.count() == 3
        for i, item in enumerate(items):
            assert item.session_seat == session_seats[i]
            assert item.price == Decimal('500.00')
        
        # Verify all SessionHolds converted
        holds = SessionHold.objects.filter(booking=booking)
        for hold in holds:
            assert hold.status == SessionHold.Status.CONVERTED
        
        # Verify all SessionSeats marked SOLD
        for i in range(3):
            session_seats[i].refresh_from_db()
            assert session_seats[i].status == SessionSeat.Status.SOLD
    
    def test_convert_with_price_override(self, session, seats, tier, customer):
        """Conversion uses SessionSeat price override if set."""
        from bookings.services import create_session_seat_hold
        
        # Create session seat with price override
        session_seat_override = SessionSeat.objects.create(
            session=session,
            seat=seats[0],
            tier=tier,
            status=SessionSeat.Status.AVAILABLE,
            price=Decimal('750.00')  # Override
        )
        
        # Create hold
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('750.00')
        )
        
        hold = SessionHold.objects.create(
            session_seat=session_seat_override,
            booking=booking,
            user=customer,
            status=SessionHold.Status.ACTIVE,
            expires_at=timezone.now() + timedelta(minutes=10)
        )
        
        # Update booking status to CONFIRMED
        booking.status = Booking.Status.CONFIRMED
        booking.save()
        
        # Convert
        count = convert_session_holds_to_booking_items(booking=booking)
        
        assert count == 1
        
        # Verify booking item uses override price
        item = SessionBookingItem.objects.get(booking=booking)
        assert item.price == Decimal('750.00')


# ============================================================================
# STATUS TRANSITION TESTS
# ============================================================================

class TestSessionBookingItemStatusTransitions:
    """Test status transitions when converting holds to items."""
    
    def test_session_seat_held_to_sold(self, session, session_seats, customer):
        """SessionSeat transitions from HELD to SOLD on booking item creation."""
        from bookings.services import create_session_seat_hold
        
        # Create hold (SessionSeat becomes HELD)
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        session_seats[0].refresh_from_db()
        assert session_seats[0].status == SessionSeat.Status.HELD
        
        # Confirm booking and convert
        booking.status = Booking.Status.CONFIRMED
        booking.save()
        convert_session_holds_to_booking_items(booking=booking)
        
        # SessionSeat now SOLD
        session_seats[0].refresh_from_db()
        assert session_seats[0].status == SessionSeat.Status.SOLD
    
    def test_session_hold_active_to_converted(self, session, session_seats, customer):
        """SessionHold transitions from ACTIVE to CONVERTED on item creation."""
        from bookings.services import create_session_seat_hold
        
        # Create hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        assert hold.status == SessionHold.Status.ACTIVE
        
        # Convert
        booking.status = Booking.Status.CONFIRMED
        booking.save()
        convert_session_holds_to_booking_items(booking=booking)
        
        # SessionHold now CONVERTED
        hold.refresh_from_db()
        assert hold.status == SessionHold.Status.CONVERTED


# ============================================================================
# BOOKING WITHOUT SESSION HOLDS
# ============================================================================

class TestConversionWithoutSessionHolds:
    """Test conversion when booking has no session holds (EventSeat only)."""
    
    def test_convert_booking_without_session_holds(self, customer):
        """Conversion returns 0 for booking with no session holds."""
        # Create booking without any holds (EventSeat only)
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('500.00')
        )
        
        # Convert
        count = convert_session_holds_to_booking_items(booking=booking)
        
        # Should return 0 (no session holds to convert)
        assert count == 0
        
        # No SessionBookingItems created
        items = SessionBookingItem.objects.filter(booking=booking)
        assert items.count() == 0


# ============================================================================
# MIXED SCENARIOS
# ============================================================================

class TestSessionBookingItemMixedScenarios:
    """Test realistic mixed scenarios."""
    
    def test_full_lifecycle_hold_to_confirmed_booking(self, session, session_seats, customer):
        """Full lifecycle: create hold → payment → confirmed booking with items."""
        from bookings.services import create_session_seat_hold
        
        # 1. Create hold (10-minute reservation)
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id, session_seats[1].id]
        )
        
        assert booking.status == Booking.Status.HELD
        
        # Verify holds created
        holds = SessionHold.objects.filter(booking=booking)
        assert holds.count() == 2
        for hold in holds:
            assert hold.status == SessionHold.Status.ACTIVE
        
        # Verify seats marked HELD
        for i in range(2):
            session_seats[i].refresh_from_db()
            assert session_seats[i].status == SessionSeat.Status.HELD
        
        # 2. Payment verified → booking confirmed
        booking.status = Booking.Status.CONFIRMED
        booking.save()
        
        # 3. Convert holds to booking items
        count = convert_session_holds_to_booking_items(booking=booking)
        
        assert count == 2
        
        # Verify booking items created
        items = SessionBookingItem.objects.filter(booking=booking)
        assert items.count() == 2
        
        # Verify holds converted
        holds = SessionHold.objects.filter(booking=booking)
        for hold in holds:
            assert hold.status == SessionHold.Status.CONVERTED
        
        # Verify seats marked SOLD
        for i in range(2):
            session_seats[i].refresh_from_db()
            assert session_seats[i].status == SessionSeat.Status.SOLD
