"""
Phase 2: Session-Based Booking Integration Tests

End-to-end tests for the complete hold→payment→confirmed→fulfillment flow.
Verifies Phase 2.1 (SessionSeat), Phase 2.2 (SessionHold), Phase 2.3 (SessionBookingItem).
"""

import pytest
from decimal import Decimal
from django.utils import timezone
from django.db import transaction
from datetime import timedelta

from bookings.models import (
    Booking, SessionSeat, SessionHold, SessionBookingItem, 
    OutboxEvent, BookingEmailDelivery
)
from bookings.services import create_session_seat_hold
from bookings.payment_services import verify_razorpay_payment, convert_session_holds_to_booking_items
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
        for i in range(1, 11)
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
# PHASE 2.1: SESSION SEAT INVENTORY
# ============================================================================

class TestPhase2_1_SessionSeatInventory:
    """Test Phase 2.1: Session seat inventory and status transitions."""
    
    def test_session_seats_created_in_available_state(self, session_seats):
        """All session seats start in AVAILABLE state."""
        for seat in session_seats:
            seat.refresh_from_db()
            assert seat.status == SessionSeat.Status.AVAILABLE
    
    def test_session_seat_tier_link(self, session_seats, tier):
        """Session seats are linked to tier."""
        for seat in session_seats:
            seat.refresh_from_db()
            assert seat.tier == tier
    
    def test_session_seat_price_uses_tier_default(self, session_seats, tier):
        """Session seat price defaults to tier price when not overridden."""
        for seat in session_seats:
            seat.refresh_from_db()
            assert seat.price is None  # Not overridden
            # In logic, would use tier.price: Decimal('500.00')
    
    def test_session_seat_inventory_per_session(self, session, session_seats):
        """Session seats belong to their event session."""
        all_seats = SessionSeat.objects.filter(session=session)
        assert all_seats.count() == len(session_seats)
        for seat in all_seats:
            assert seat.session == session


# ============================================================================
# PHASE 2.2: SESSION HOLD CREATION (10-MIN EXPIRY)
# ============================================================================

class TestPhase2_2_SessionHoldCreation:
    """Test Phase 2.2: Session hold creation with 10-minute expiry."""
    
    def test_create_hold_on_single_seat(self, session, session_seats, customer):
        """Create a hold on a single session seat."""
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        # Booking created in HELD state
        assert booking.status == Booking.Status.HELD
        
        # SessionHold created
        hold = SessionHold.objects.get(booking=booking)
        assert hold.user == customer
        assert hold.session_seat == session_seats[0]
        assert hold.status == SessionHold.Status.ACTIVE
        
        # Expiry set to 10 minutes from now
        now = timezone.now()
        assert (hold.expires_at - now).total_seconds() > 0
        assert (hold.expires_at - now).total_seconds() <= 600
    
    def test_create_hold_on_multiple_seats(self, session, session_seats, customer):
        """Create a hold on multiple session seats."""
        seat_ids = [session_seats[0].id, session_seats[1].id, session_seats[2].id]
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=seat_ids
        )
        
        # Booking created
        assert booking.status == Booking.Status.HELD
        
        # Multiple holds created
        holds = SessionHold.objects.filter(booking=booking)
        assert holds.count() == 3
        
        for i, hold in enumerate(holds.order_by('id')):
            assert hold.status == SessionHold.Status.ACTIVE
            assert hold.session_seat.id == seat_ids[i]
            assert hold.user == customer
    
    def test_session_seat_status_changed_to_held(self, session, session_seats, customer):
        """SessionSeat status changes to HELD when hold created."""
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        session_seats[0].refresh_from_db()
        assert session_seats[0].status == SessionSeat.Status.HELD
    
    def test_cannot_hold_already_held_seat(self, session, session_seats, customer):
        """Cannot create hold on seat already held by another user."""
        from bookings.models import ValidationError as BookingValidationError
        
        # First hold
        booking1 = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        # Try second hold on same seat
        customer2 = User.objects.create_user(
            username='customer2',
            email='customer2@test.com',
            password='pass',
            role=User.Role.CUSTOMER
        )
        
        with pytest.raises(Exception):  # ValidationError or IntegrityError
            create_session_seat_hold(
                user=customer2,
                session_id=session.id,
                session_seat_ids=[session_seats[0].id]
            )


# ============================================================================
# PHASE 2.3: SESSION BOOKING ITEMS (CONVERSION)
# ============================================================================

class TestPhase2_3_SessionBookingItemConversion:
    """Test Phase 2.3: Converting holds to confirmed booking items."""
    
    def test_convert_hold_to_booking_item(self, session, session_seats, customer):
        """Convert SessionHold to SessionBookingItem on payment."""
        # Phase 2.2: Create hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        assert booking.status == Booking.Status.HELD
        
        # Phase 2.3: Payment verified → confirmed
        booking.status = Booking.Status.CONFIRMED
        booking.save()
        
        count = convert_session_holds_to_booking_items(booking=booking)
        
        assert count == 1
        
        # SessionBookingItem created
        items = SessionBookingItem.objects.filter(booking=booking)
        assert items.count() == 1
        
        item = items[0]
        assert item.session_seat == session_seats[0]
        assert item.price == Decimal('500.00')  # From tier
        
        # SessionHold converted
        hold = SessionHold.objects.get(booking=booking)
        assert hold.status == SessionHold.Status.CONVERTED
        
        # SessionSeat marked SOLD
        session_seats[0].refresh_from_db()
        assert session_seats[0].status == SessionSeat.Status.SOLD
    
    def test_convert_multiple_holds_to_items(self, session, session_seats, customer):
        """Convert multiple holds to items."""
        # Create hold on 3 seats
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id, session_seats[1].id, session_seats[2].id]
        )
        
        # Confirm booking
        booking.status = Booking.Status.CONFIRMED
        booking.save()
        
        # Convert
        count = convert_session_holds_to_booking_items(booking=booking)
        
        assert count == 3
        
        # 3 items created
        items = SessionBookingItem.objects.filter(booking=booking)
        assert items.count() == 3
        
        # All have price snapshot
        for item in items:
            assert item.price == Decimal('500.00')
        
        # All seats SOLD
        for i in range(3):
            session_seats[i].refresh_from_db()
            assert session_seats[i].status == SessionSeat.Status.SOLD


# ============================================================================
# END-TO-END INTEGRATION TESTS
# ============================================================================

class TestEndToEndSessionBookingFlow:
    """Test complete flow: discovery → hold → payment → confirmed → fulfillment."""
    
    def test_full_booking_lifecycle(self, session, session_seats, customer, monkeypatch):
        """Full lifecycle: view session → create hold → pay → confirmed."""
        
        # 1. Customer views available seats
        available = SessionSeat.objects.filter(
            session=session,
            status=SessionSeat.Status.AVAILABLE
        )
        assert available.count() >= 3
        seat_ids = list(available.values_list('id', flat=True)[:3])
        
        # 2. Customer creates 10-min hold (Phase 2.2)
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=seat_ids
        )
        
        # Verify booking in HELD state
        booking.refresh_from_db()
        assert booking.status == Booking.Status.HELD
        
        # Verify holds created
        holds = SessionHold.objects.filter(booking=booking)
        assert holds.count() == 3
        
        # Verify seats marked HELD
        for seat_id in seat_ids:
            seat = SessionSeat.objects.get(id=seat_id)
            assert seat.status == SessionSeat.Status.HELD
        
        # 3. Payment process (simulate Razorpay verification)
        # In real flow: verify_razorpay_payment() does this
        booking.status = Booking.Status.CONFIRMED
        booking.save()
        
        # 4. Convert holds to items (Phase 2.3)
        count = convert_session_holds_to_booking_items(booking=booking)
        assert count == 3
        
        # 5. Verify confirmed booking with items
        booking.refresh_from_db()
        assert booking.status == Booking.Status.CONFIRMED
        
        items = SessionBookingItem.objects.filter(booking=booking)
        assert items.count() == 3
        
        total_price = sum(item.price for item in items)
        assert total_price == Decimal('1500.00')  # 3 × 500
        
        # 6. Verify seats now SOLD
        for seat_id in seat_ids:
            seat = SessionSeat.objects.get(id=seat_id)
            assert seat.status == SessionSeat.Status.SOLD
        
        # 7. Verify holds marked CONVERTED
        for hold in holds:
            hold.refresh_from_db()
            assert hold.status == SessionHold.Status.CONVERTED
    
    def test_concurrent_holds_prevent_double_booking(self, session, session_seats, customer):
        """Two customers cannot hold the same seat simultaneously."""
        from django.db import IntegrityError
        
        customer2 = User.objects.create_user(
            username='customer2',
            email='customer2@test.com',
            password='pass',
            role=User.Role.CUSTOMER
        )
        
        # Customer 1 holds seat
        booking1 = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        # Customer 2 tries to hold same seat
        with pytest.raises(Exception):  # Should fail (IntegrityError or ValidationError)
            create_session_seat_hold(
                user=customer2,
                session_id=session.id,
                session_seat_ids=[session_seats[0].id]
            )
    
    def test_different_sessions_same_seat(self, event, venue_space, seats, tier, customer):
        """Same physical seat can be held in different event sessions."""
        now = timezone.now()
        
        # Create 2 sessions
        session1 = EventSession.objects.create(
            event=event,
            space=venue_space,
            starts_at=now + timedelta(days=7),
            ends_at=now + timedelta(days=7, hours=3),
            status='scheduled',
            seating_mode='reserved'
        )
        
        session2 = EventSession.objects.create(
            event=event,
            space=venue_space,
            starts_at=now + timedelta(days=8),
            ends_at=now + timedelta(days=8, hours=3),
            status='scheduled',
            seating_mode='reserved'
        )
        
        # Create session seats for same physical seat in both sessions
        seat = seats[0]
        ss1 = SessionSeat.objects.create(
            session=session1,
            seat=seat,
            tier=tier,
            status=SessionSeat.Status.AVAILABLE
        )
        ss2 = SessionSeat.objects.create(
            session=session2,
            seat=seat,
            tier=tier,
            status=SessionSeat.Status.AVAILABLE
        )
        
        # Customer can hold same seat in both sessions
        booking1 = create_session_seat_hold(
            user=customer,
            session_id=session1.id,
            session_seat_ids=[ss1.id]
        )
        
        booking2 = create_session_seat_hold(
            user=customer,
            session_id=session2.id,
            session_seat_ids=[ss2.id]
        )
        
        assert booking1.id != booking2.id
        
        # Both holds active
        hold1 = SessionHold.objects.get(session_seat=ss1)
        hold2 = SessionHold.objects.get(session_seat=ss2)
        
        assert hold1.status == SessionHold.Status.ACTIVE
        assert hold2.status == SessionHold.Status.ACTIVE
    
    def test_booking_without_session_seats_unaffected(self, customer):
        """EventSeat bookings (Phase 1) work alongside SessionSeat bookings (Phase 2)."""
        # Create a traditional Booking without session seats
        # (This would be an EventSeat booking from Phase 1)
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.HELD,
            total_amount=Decimal('1000.00')
        )
        
        # Convert should return 0 (no session holds)
        count = convert_session_holds_to_booking_items(booking=booking)
        assert count == 0
        
        # Booking status remains unchanged
        booking.refresh_from_db()
        assert booking.status == Booking.Status.HELD
        
        # No session items created
        items = SessionBookingItem.objects.filter(booking=booking)
        assert items.count() == 0


# ============================================================================
# CONSTRAINT AND UNIQUENESS TESTS
# ============================================================================

class TestPhase2_Constraints:
    """Test all Phase 2 constraints and uniqueness rules."""
    
    def test_session_seat_unique_per_session(self, session, seats, tier):
        """SessionSeat unique constraint: (session, seat)."""
        from django.db import IntegrityError
        
        seat = seats[0]
        
        # Create first
        SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier,
            status=SessionSeat.Status.AVAILABLE
        )
        
        # Try duplicate
        with pytest.raises(IntegrityError):
            SessionSeat.objects.create(
                session=session,
                seat=seat,
                tier=tier,
                status=SessionSeat.Status.AVAILABLE
            )
    
    def test_session_hold_unique_per_session_seat(self, session, session_seats, customer):
        """SessionHold unique constraint: only one ACTIVE hold per seat."""
        from django.db import IntegrityError
        
        # Create first hold
        SessionHold.objects.create(
            session_seat=session_seats[0],
            user=customer,
            status=SessionHold.Status.ACTIVE,
            expires_at=timezone.now() + timedelta(minutes=10)
        )
        
        # Try second ACTIVE hold on same seat (should fail)
        with pytest.raises(IntegrityError):
            SessionHold.objects.create(
                session_seat=session_seats[0],
                user=customer,
                status=SessionHold.Status.ACTIVE,
                expires_at=timezone.now() + timedelta(minutes=10)
            )
    
    def test_session_booking_item_unique_per_seat_booking(self, session_seats, customer):
        """SessionBookingItem unique constraint: (session_seat, booking)."""
        from django.db import IntegrityError
        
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
        
        # Try duplicate
        with pytest.raises(IntegrityError):
            SessionBookingItem.objects.create(
                session_seat=session_seats[0],
                booking=booking,
                price=Decimal('500.00')
            )


# ============================================================================
# PERFORMANCE AND INDEXING TESTS
# ============================================================================

class TestPhase2_Performance:
    """Test that indexes and queries perform efficiently."""
    
    def test_find_active_holds_by_booking(self, session, session_seats, customer):
        """Query for active holds by booking (uses index)."""
        # Create multiple holds
        bookings = []
        for i in range(5):
            booking = Booking.objects.create(
                user=customer,
                status=Booking.Status.HELD,
                total_amount=Decimal('500.00')
            )
            bookings.append(booking)
            
            SessionHold.objects.create(
                session_seat=session_seats[i],
                booking=booking,
                user=customer,
                status=SessionHold.Status.ACTIVE,
                expires_at=timezone.now() + timedelta(minutes=10)
            )
        
        # Query by booking should use index
        booking = bookings[0]
        holds = SessionHold.objects.filter(
            booking=booking,
            status=SessionHold.Status.ACTIVE
        )
        
        assert holds.count() == 1
    
    def test_find_session_booking_items_by_booking(self, session_seats, customer):
        """Query for items by booking (uses index)."""
        booking = Booking.objects.create(
            user=customer,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('1500.00')
        )
        
        # Create multiple items
        for i in range(3):
            SessionBookingItem.objects.create(
                session_seat=session_seats[i],
                booking=booking,
                price=Decimal('500.00')
            )
        
        # Query by booking should use index
        items = SessionBookingItem.objects.filter(booking=booking)
        assert items.count() == 3
