"""
Phase 2.1: SessionSeat model tests
Tests for the session-based inventory model for reserved seating.
"""

import pytest
from decimal import Decimal
from django.db import IntegrityError
from django.core.exceptions import ValidationError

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
def seat(db, venue, venue_space):
    """Create a physical seat."""
    return Seat.objects.create(
        venue=venue,
        space=venue_space,
        row='A',
        number=1
    )


@pytest.fixture
def event(db, venue, organizer):
    """Create a test event."""
    from django.utils import timezone
    from datetime import timedelta
    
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
    """Create an event session."""
    from django.utils import timezone
    from datetime import timedelta
    
    now = timezone.now()
    return EventSession.objects.create(
        event=event,
        space=venue_space,
        starts_at=now + timedelta(days=7),
        ends_at=now + timedelta(days=7, hours=3),
        status=EventSession.Status.ON_SALE,
        seating_mode=EventSession.SeatingMode.RESERVED
    )


@pytest.fixture
def tier(db, event):
    """Create a ticket tier."""
    return TicketTier.objects.create(
        event=event,
        name='Standard',
        price=Decimal('100.00')
    )


@pytest.mark.django_db
class TestSessionSeatCreation:
    """Test SessionSeat model creation and basic functionality."""
    
    def test_create_session_seat(self, session, seat, tier):
        """Test creating a SessionSeat with all required fields."""
        session_seat = SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier,
            status=SessionSeat.Status.AVAILABLE,
            price=Decimal('100.00')
        )
        
        assert session_seat.id is not None
        assert session_seat.session == session
        assert session_seat.seat == seat
        assert session_seat.tier == tier
        assert session_seat.status == SessionSeat.Status.AVAILABLE
        assert session_seat.price == Decimal('100.00')
        assert session_seat.created_at is not None
    
    def test_session_seat_default_status(self, session, seat, tier):
        """Test that SessionSeat defaults to AVAILABLE status."""
        session_seat = SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier
        )
        
        assert session_seat.status == SessionSeat.Status.AVAILABLE
    
    def test_session_seat_price_optional(self, session, seat, tier):
        """Test that price field is optional (can be null)."""
        session_seat = SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier,
            status=SessionSeat.Status.AVAILABLE
        )
        
        assert session_seat.price is None
    
    def test_session_seat_str_representation(self, session, seat, tier):
        """Test string representation of SessionSeat."""
        session_seat = SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier
        )
        
        expected = f"Session {session.id} - {seat} (available)"
        assert str(session_seat) == expected


@pytest.mark.django_db
class TestSessionSeatConstraints:
    """Test SessionSeat constraints and validations."""
    
    def test_unique_session_seat_constraint(self, session, seat, tier):
        """Test that the same seat cannot be added twice to the same session."""
        # Create first SessionSeat
        SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier
        )
        
        # Try to create duplicate
        with pytest.raises(IntegrityError) as exc_info:
            SessionSeat.objects.create(
                session=session,
                seat=seat,
                tier=tier
            )
        
        # Verify the error mentions the unique constraint
        assert 'unique_session_seat' in str(exc_info.value).lower()
    
    def test_price_nonnegative_constraint(self, session, seat, tier):
        """Test that price must be non-negative."""
        # Positive price should work
        session_seat = SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier,
            price=Decimal('50.00')
        )
        assert session_seat.price == Decimal('50.00')
        
        # Zero price should work
        seat2 = Seat.objects.create(
            venue=seat.venue,
            space=seat.space,
            row='A',
            number=2
        )
        session_seat2 = SessionSeat.objects.create(
            session=session,
            seat=seat2,
            tier=tier,
            price=Decimal('0.00')
        )
        assert session_seat2.price == Decimal('0.00')
        
        # Negative price should fail
        seat3 = Seat.objects.create(
            venue=seat.venue,
            space=seat.space,
            row='A',
            number=3
        )
        with pytest.raises(IntegrityError) as exc_info:
            SessionSeat.objects.create(
                session=session,
                seat=seat3,
                tier=tier,
                price=Decimal('-10.00')
            )
        
        assert 'session_seat_price_nonnegative' in str(exc_info.value).lower()
    
    def test_same_seat_different_sessions(self, event, venue_space, seat, tier):
        """Test that the same seat can be allocated to different sessions."""
        from django.utils import timezone
        from datetime import timedelta
        
        now = timezone.now()
        
        # Create first session
        session1 = EventSession.objects.create(
            event=event,
            space=venue_space,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=2),
            status=EventSession.Status.ON_SALE,
            seating_mode=EventSession.SeatingMode.RESERVED
        )
        
        # Create second session (non-overlapping)
        session2 = EventSession.objects.create(
            event=event,
            space=venue_space,
            starts_at=now + timedelta(days=2),
            ends_at=now + timedelta(days=2, hours=2),
            status=EventSession.Status.ON_SALE,
            seating_mode=EventSession.SeatingMode.RESERVED
        )
        
        # Same seat in different sessions should work
        session_seat1 = SessionSeat.objects.create(
            session=session1,
            seat=seat,
            tier=tier
        )
        session_seat2 = SessionSeat.objects.create(
            session=session2,
            seat=seat,
            tier=tier
        )
        
        assert session_seat1.id != session_seat2.id
        assert session_seat1.session == session1
        assert session_seat2.session == session2
        assert session_seat1.seat == session_seat2.seat


@pytest.mark.django_db
class TestSessionSeatStatus:
    """Test SessionSeat status transitions."""
    
    def test_status_choices(self, session, seat, tier):
        """Test all valid status choices."""
        # AVAILABLE
        ss1 = SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier,
            status=SessionSeat.Status.AVAILABLE
        )
        assert ss1.status == 'available'
        
        # HELD
        seat2 = Seat.objects.create(
            venue=seat.venue,
            space=seat.space,
            row='A',
            number=2
        )
        ss2 = SessionSeat.objects.create(
            session=session,
            seat=seat2,
            tier=tier,
            status=SessionSeat.Status.HELD
        )
        assert ss2.status == 'held'
        
        # SOLD
        seat3 = Seat.objects.create(
            venue=seat.venue,
            space=seat.space,
            row='A',
            number=3
        )
        ss3 = SessionSeat.objects.create(
            session=session,
            seat=seat3,
            tier=tier,
            status=SessionSeat.Status.SOLD
        )
        assert ss3.status == 'sold'
    
    def test_update_status(self, session, seat, tier):
        """Test updating SessionSeat status."""
        session_seat = SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier,
            status=SessionSeat.Status.AVAILABLE
        )
        
        # Update to HELD
        session_seat.status = SessionSeat.Status.HELD
        session_seat.save()
        session_seat.refresh_from_db()
        assert session_seat.status == SessionSeat.Status.HELD
        
        # Update to SOLD
        session_seat.status = SessionSeat.Status.SOLD
        session_seat.save()
        session_seat.refresh_from_db()
        assert session_seat.status == SessionSeat.Status.SOLD


@pytest.mark.django_db
class TestSessionSeatQueries:
    """Test SessionSeat query patterns."""
    
    def test_query_by_session(self, session, venue_space, tier):
        """Test querying SessionSeats by session."""
        # Create multiple seats
        seats = []
        for i in range(3):
            seat = Seat.objects.create(
                venue=session.space.venue,
                space=venue_space,
                row='A',
                number=i+1
            )
            seats.append(seat)
            SessionSeat.objects.create(
                session=session,
                seat=seat,
                tier=tier
            )
        
        # Query by session
        session_seats = SessionSeat.objects.filter(session=session)
        assert session_seats.count() == 3
    
    def test_query_available_seats(self, session, venue_space, tier):
        """Test querying available SessionSeats."""
        # Create seats with different statuses
        for i, status in enumerate([
            SessionSeat.Status.AVAILABLE,
            SessionSeat.Status.HELD,
            SessionSeat.Status.SOLD
        ]):
            seat = Seat.objects.create(
                venue=session.space.venue,
                space=venue_space,
                row='A',
                number=i+1
            )
            SessionSeat.objects.create(
                session=session,
                seat=seat,
                tier=tier,
                status=status
            )
        
        # Query available seats
        available = SessionSeat.objects.filter(
            session=session,
            status=SessionSeat.Status.AVAILABLE
        )
        assert available.count() == 1
    
    def test_related_queries(self, session, seat, tier):
        """Test related object queries via select_related."""
        SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier
        )
        
        # Query with select_related for performance
        session_seat = SessionSeat.objects.select_related(
            'session', 'seat', 'tier'
        ).first()
        
        # These should not trigger additional queries
        assert session_seat.session.event.name == 'Test Concert'
        assert session_seat.seat.row == 'A'
        assert session_seat.tier.name == 'Standard'


@pytest.mark.django_db
class TestSessionSeatForeignKeys:
    """Test SessionSeat foreign key relationships."""
    
    def test_session_foreign_key_protect(self, session, seat, tier):
        """Test that PROTECT prevents session deletion when SessionSeats exist."""
        SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier
        )
        
        # Try to delete the session - should be protected
        from django.db.models import ProtectedError
        with pytest.raises(ProtectedError):
            session.delete()
    
    def test_seat_foreign_key_protect(self, session, seat, tier):
        """Test that PROTECT prevents seat deletion when SessionSeats exist."""
        SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier
        )
        
        # Try to delete the seat - should be protected
        from django.db.models import ProtectedError
        with pytest.raises(ProtectedError):
            seat.delete()
    
    def test_tier_foreign_key_protect(self, session, seat, tier):
        """Test that PROTECT prevents tier deletion when SessionSeats exist."""
        SessionSeat.objects.create(
            session=session,
            seat=seat,
            tier=tier
        )
        
        # Try to delete the tier - should be protected
        from django.db.models import ProtectedError
        with pytest.raises(ProtectedError):
            tier.delete()
