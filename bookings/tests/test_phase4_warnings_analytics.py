"""
Phase 4.2 & 4.3: Hold Expiry Warnings & Analytics Tests

Tests for 1-minute warning emails and analytics dashboard.
"""

import pytest
from decimal import Decimal
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch

from bookings.models import SessionHold, SessionSeat, SessionBookingItem, Booking
from bookings.services import create_session_seat_hold, send_hold_expiry_warnings
from bookings.analytics_services import HoldAnalytics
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
        for i in range(1, 21)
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
# PHASE 4.2: EXPIRY WARNING TESTS
# ============================================================================

class TestHoldExpiryWarnings:
    """Test send_hold_expiry_warnings() periodic task."""
    
    def test_send_warning_for_holds_expiring_soon(self, session, session_seats, customer):
        """Send warning for hold expiring in 1-2 minutes."""
        # Create hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        
        # Manually set expires_at to 90 seconds from now (in warning window)
        now = timezone.now()
        hold.expires_at = now + timedelta(seconds=90)
        hold.warning_email_sent = False
        hold.save()
        
        # Send warnings
        count = send_hold_expiry_warnings()
        
        assert count == 1
        
        # Verify warning sent
        hold.refresh_from_db()
        assert hold.warning_email_sent is True
        assert hold.warning_sent_at is not None
    
    def test_no_warning_for_holds_outside_window(self, session, session_seats, customer):
        """No warning if hold expiry not in 1-2 minute window."""
        # Create hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        
        # Set expires_at to 5 minutes from now (outside warning window)
        now = timezone.now()
        hold.expires_at = now + timedelta(minutes=5)
        hold.warning_email_sent = False
        hold.save()
        
        # Send warnings
        count = send_hold_expiry_warnings()
        
        assert count == 0
        
        # Verify warning NOT sent
        hold.refresh_from_db()
        assert hold.warning_email_sent is False
    
    def test_no_duplicate_warnings(self, session, session_seats, customer):
        """Warning sent only once per hold."""
        # Create hold
        booking = create_session_seat_hold(
            user=customer,
            session_id=session.id,
            session_seat_ids=[session_seats[0].id]
        )
        
        hold = SessionHold.objects.get(booking=booking)
        
        # Set expires_at to warning window
        now = timezone.now()
        hold.expires_at = now + timedelta(seconds=90)
        hold.warning_email_sent = False
        hold.save()
        
        # Send warnings first time
        count1 = send_hold_expiry_warnings()
        assert count1 == 1
        
        # Try again (should send nothing)
        count2 = send_hold_expiry_warnings()
        assert count2 == 0
        
        # Verify warning sent only once
        hold.refresh_from_db()
        assert hold.warning_email_sent is True


# ============================================================================
# PHASE 4.3: ANALYTICS TESTS
# ============================================================================

class TestHoldAnalytics:
    """Test HoldAnalytics service for metrics and trends."""
    
    def test_get_basic_metrics(self, session, session_seats, customer):
        """Get basic hold metrics."""
        # Create multiple holds
        for i in range(3):
            create_session_seat_hold(
                user=customer,
                session_id=session.id,
                session_seat_ids=[session_seats[i].id]
            )
        
        # Convert 2 holds
        bookings = Booking.objects.filter(status=Booking.Status.HELD)
        for i, booking in enumerate(bookings[:2]):
            booking.status = Booking.Status.CONFIRMED
            booking.save()
            
            # Create booking items
            holds = SessionHold.objects.filter(booking=booking)
            for hold in holds:
                SessionBookingItem.objects.create(
                    session_seat=hold.session_seat,
                    booking=booking,
                    price=Decimal('500.00')
                )
                hold.status = SessionHold.Status.CONVERTED
                hold.save()
        
        # Get metrics
        metrics = HoldAnalytics.get_metrics()
        
        assert metrics['total_holds'] == 3
        assert metrics['converted_holds'] == 2
        assert metrics['conversion_rate'] == round(2/3, 3)
        assert metrics['revenue'] == '1000.00'  # 2 × 500
    
    def test_metrics_filtered_by_session(self, event, venue_space, session_seats, customer, tier):
        """Filter metrics to specific session."""
        # Create session 1
        now = timezone.now()
        session1 = EventSession.objects.create(
            event=event,
            space=venue_space,
            starts_at=now + timedelta(days=7),
            ends_at=now + timedelta(days=7, hours=3),
            status='scheduled',
            seating_mode='reserved'
        )
        
        # Create session 2
        session2 = EventSession.objects.create(
            event=event,
            space=venue_space,
            starts_at=now + timedelta(days=8),
            ends_at=now + timedelta(days=8, hours=3),
            status='scheduled',
            seating_mode='reserved'
        )
        
        # Create holds in both sessions
        create_session_seat_hold(user=customer, session_id=session1.id, session_seat_ids=[session_seats[0].id])
        create_session_seat_hold(user=customer, session_id=session2.id, session_seat_ids=[session_seats[1].id])
        
        # Get metrics for session 1 only
        metrics = HoldAnalytics.get_metrics(session_id=session1.id)
        
        assert metrics['total_holds'] == 1
    
    def test_metrics_filtered_by_event(self, organizer, venue, venue_space, tier, customer):
        """Filter metrics to specific event."""
        from events.models import Event
        
        now = timezone.now()
        
        # Create event 1
        event1 = Event.objects.create(
            name='Concert 1',
            status=Event.Status.PUBLISHED,
            organizer=organizer,
            venue=venue,
            starts_at=now + timedelta(days=7),
            ends_at=now + timedelta(days=7, hours=3),
        )
        
        # Create event 2
        event2 = Event.objects.create(
            name='Concert 2',
            status=Event.Status.PUBLISHED,
            organizer=organizer,
            venue=venue,
            starts_at=now + timedelta(days=8),
            ends_at=now + timedelta(days=8, hours=3),
        )
        
        # Create sessions for both events
        session1 = EventSession.objects.create(
            event=event1, space=venue_space,
            starts_at=now + timedelta(days=7),
            ends_at=now + timedelta(days=7, hours=3),
            status='scheduled', seating_mode='reserved'
        )
        
        session2 = EventSession.objects.create(
            event=event2, space=venue_space,
            starts_at=now + timedelta(days=8),
            ends_at=now + timedelta(days=8, hours=3),
            status='scheduled', seating_mode='reserved'
        )
        
        # Create seats
        seat1 = Seat.objects.create(venue=venue, space=venue_space, row='A', number=1)
        seat2 = Seat.objects.create(venue=venue, space=venue_space, row='A', number=2)
        
        ss1 = SessionSeat.objects.create(session=session1, seat=seat1, tier=tier, status='available')
        ss2 = SessionSeat.objects.create(session=session2, seat=seat2, tier=tier, status='available')
        
        # Create holds
        create_session_seat_hold(user=customer, session_id=session1.id, session_seat_ids=[ss1.id])
        create_session_seat_hold(user=customer, session_id=session2.id, session_seat_ids=[ss2.id])
        
        # Get metrics for event 1 only
        metrics = HoldAnalytics.get_metrics(event_id=event1.id)
        
        assert metrics['total_holds'] == 1
    
    def test_get_trends(self, session, session_seats, customer):
        """Get daily trends."""
        # Create holds spread across today
        for i in range(5):
            create_session_seat_hold(
                user=customer,
                session_id=session.id,
                session_seat_ids=[session_seats[i].id]
            )
        
        # Get trends
        trends = HoldAnalytics.get_trends(days=1)
        
        assert len(trends['daily_hold_counts']) > 0
        assert trends['daily_hold_counts'][0]['holds'] == 5
    
    def test_session_comparison(self, event, venue_space, tier, customer):
        """Compare metrics across sessions."""
        from events.models import EventSession, Seat
        
        now = timezone.now()
        
        # Create 2 sessions
        session1 = EventSession.objects.create(
            event=event, space=venue_space,
            starts_at=now + timedelta(days=7),
            ends_at=now + timedelta(days=7, hours=3),
            status='scheduled', seating_mode='reserved'
        )
        
        session2 = EventSession.objects.create(
            event=event, space=venue_space,
            starts_at=now + timedelta(days=8),
            ends_at=now + timedelta(days=8, hours=3),
            status='scheduled', seating_mode='reserved'
        )
        
        # Create seats
        seat1 = Seat.objects.create(venue=event.venue, space=venue_space, row='A', number=1)
        seat2 = Seat.objects.create(venue=event.venue, space=venue_space, row='A', number=2)
        
        ss1 = SessionSeat.objects.create(session=session1, seat=seat1, tier=tier, status='available')
        ss2 = SessionSeat.objects.create(session=session2, seat=seat2, tier=tier, status='available')
        
        # Create more holds in session 1
        for i in range(3):
            create_session_seat_hold(user=customer, session_id=session1.id, session_seat_ids=[ss1.id])
        
        # Create 1 hold in session 2
        create_session_seat_hold(user=customer, session_id=session2.id, session_seat_ids=[ss2.id])
        
        # Get comparison
        comparison = HoldAnalytics.get_session_comparison(event_id=event.id)
        
        assert len(comparison['sessions']) == 2
        # Session 1 should have more holds
        assert comparison['sessions'][0]['total_holds'] >= comparison['sessions'][1]['total_holds']


# ============================================================================
# API ENDPOINT TESTS
# ============================================================================

class TestAnalyticsAPI:
    """Test analytics API endpoints."""
    
    def test_hold_analytics_endpoint(self, client, session, session_seats, customer, staff_user):
        """Test GET /api/analytics/holds/ endpoint."""
        from rest_framework.test import APIClient
        
        # Create holds
        for i in range(3):
            create_session_seat_hold(
                user=customer,
                session_id=session.id,
                session_seat_ids=[session_seats[i].id]
            )
        
        # Authenticate as staff
        client = APIClient()
        client.force_authenticate(user=staff_user)
        
        # Call analytics endpoint
        response = client.get('/api/analytics/holds/')
        
        assert response.status_code == 200
        assert response.json()['total_holds'] == 3
    
    def test_hold_analytics_requires_staff(self, client, customer):
        """Non-staff users cannot access analytics."""
        from rest_framework.test import APIClient
        
        # Authenticate as customer
        client = APIClient()
        client.force_authenticate(user=customer)
        
        # Try to access analytics
        response = client.get('/api/analytics/holds/')
        
        # Should be forbidden
        assert response.status_code in [403, 401]
    
    def test_trends_endpoint(self, client, session, session_seats, customer, staff_user):
        """Test GET /api/analytics/trends/ endpoint."""
        from rest_framework.test import APIClient
        
        # Create holds
        for i in range(5):
            create_session_seat_hold(
                user=customer,
                session_id=session.id,
                session_seat_ids=[session_seats[i].id]
            )
        
        # Authenticate as staff
        client = APIClient()
        client.force_authenticate(user=staff_user)
        
        # Call trends endpoint
        response = client.get('/api/analytics/trends/?days=1')
        
        assert response.status_code == 200
        assert 'daily_hold_counts' in response.json()
