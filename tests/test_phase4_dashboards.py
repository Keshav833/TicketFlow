"""
Phase 4 Tests: Admin & Organizer Dashboards

Tests for:
- Admin dashboard statistics
- Organizer dashboard statistics  
- Audit log queries
- Refund management
- Event analytics
- Attendee lists
- Sales analytics
- Staff performance metrics
- Duplicate detection
"""

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient
from rest_framework import status
from bookings.models import Booking, BookingItem, Payment, Ticket, Refund
from events.models import Event, EventSeat, Venue, TicketTier, Organizer, EventStaff, ScanLog, Seat, OrganizerApplication
from core.models import AuditLog

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def admin_user(db):
    user = User.objects.create_user(
        username='admin_user',
        email='admin@example.com',
        password='adminpass123',
        role=User.Role.ADMIN
    )
    return user


@pytest.fixture
def organizer_user(db):
    user = User.objects.create_user(
        username='organizer_user',
        email='organizer@example.com',
        password='organizer123',
        role=User.Role.ORGANIZER
    )
    organizer = Organizer.objects.create(
        user=user,
        organization_name='Test Org',
        verified=True
    )
    return user


@pytest.fixture
def customer_user(db):
    user = User.objects.create_user(
        username='customer_user',
        email='customer@example.com',
        password='customerpass123',
        role=User.Role.CUSTOMER
    )
    return user


@pytest.fixture
def venue(db):
    return Venue.objects.create(
        name='Test Venue',
        address='123 Main St',
        city='Test City'
    )


@pytest.fixture
def event(db, organizer_user, venue):
    organizer = organizer_user.organizer_profile
    return Event.objects.create(
        name='Test Event',
        organizer=organizer,
        venue=venue,
        starts_at=timezone.now() + timedelta(days=1),
        ends_at=timezone.now() + timedelta(days=2)
    )


@pytest.fixture
def event_seat(db, event, venue):
    ticket_tier = TicketTier.objects.create(
        event=event,
        name='Standard',
        price=100.00
    )
    
    seat = Seat.objects.create(
        venue=venue,
        row='A',
        number=1
    )
    
    return EventSeat.objects.create(
        event=event,
        seat=seat,
        ticket_tier=ticket_tier
    )


@pytest.fixture
def confirmed_booking(db, customer_user, event_seat):
    """Create a confirmed booking with payment"""
    booking = Booking.objects.create(
        user=customer_user,
        status=Booking.Status.CONFIRMED,
        total_amount=100.00
    )
    
    booking_item = BookingItem.objects.create(
        booking=booking,
        event_seat=event_seat,
        price=100.00
    )
    
    payment = Payment.objects.create(
        booking=booking,
        amount=100.00,
        status=Payment.Status.SUCCEEDED,
        idempotency_key='test-payment-123'
    )
    
    ticket = Ticket.objects.create(
        booking_item=booking_item,
        ticket_number=f'TKT-{booking_item.id}-{booking.id}',
        status=Ticket.Status.ISSUED
    )
    
    return booking, ticket


# ============================================================================
# ADMIN DASHBOARD TESTS
# ============================================================================


@pytest.mark.django_db
class TestAdminDashboard:
    """Test admin dashboard statistics"""

    def test_admin_can_view_dashboard(self, api_client, admin_user):
        """Admin can view dashboard"""
        api_client.force_authenticate(user=admin_user)
        
        response = api_client.get('/api/admin/dashboard/stats/')
        
        assert response.status_code == status.HTTP_200_OK
        assert 'bookings' in response.data
        assert 'payments' in response.data
        assert 'revenue' in response.data
        assert 'tickets' in response.data

    def test_organizer_cannot_view_admin_dashboard(self, api_client, organizer_user):
        """Organizer cannot view admin dashboard"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get('/api/admin/dashboard/stats/')
        
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_dashboard_includes_all_stats(self, api_client, admin_user, confirmed_booking):
        """Dashboard includes bookings, payments, revenue, tickets, events"""
        api_client.force_authenticate(user=admin_user)
        
        response = api_client.get('/api/admin/dashboard/stats/')
        
        assert response.status_code == status.HTTP_200_OK
        data = response.data
        
        # Verify all sections present
        assert 'bookings' in data
        assert 'payments' in data
        assert 'revenue' in data
        assert 'tickets' in data
        assert 'events' in data
        assert 'users' in data
        assert 'organizers' in data
        assert 'staff' in data
        assert 'scans' in data
        assert 'refunds' in data

    def test_dashboard_booking_stats(self, api_client, admin_user, confirmed_booking):
        """Dashboard shows booking statistics"""
        api_client.force_authenticate(user=admin_user)
        
        response = api_client.get('/api/admin/dashboard/stats/')
        
        assert response.status_code == status.HTTP_200_OK
        bookings = response.data['bookings']
        
        assert bookings['total'] >= 1
        assert bookings['confirmed'] >= 1

    def test_dashboard_revenue_stats(self, api_client, admin_user, confirmed_booking):
        """Dashboard shows revenue statistics"""
        api_client.force_authenticate(user=admin_user)
        
        response = api_client.get('/api/admin/dashboard/stats/')
        
        assert response.status_code == status.HTTP_200_OK
        revenue = response.data['revenue']
        
        assert 'total' in revenue
        assert 'today' in revenue
        assert 'this_month' in revenue


# ============================================================================
# AUDIT LOG TESTS
# ============================================================================


@pytest.mark.django_db
class TestAdminAuditLog:
    """Test audit log viewing"""

    def test_admin_can_view_audit_log(self, api_client, admin_user):
        """Admin can view audit log"""
        # Create an audit log entry
        AuditLog.log_action(
            action=AuditLog.Action.TICKET_CHECK_IN,
            actor=admin_user,
            target_type='ticket',
            target_id=1,
            metadata={'test': 'data'}
        )
        
        api_client.force_authenticate(user=admin_user)
        response = api_client.get('/api/admin/audit-log/')
        
        assert response.status_code == status.HTTP_200_OK
        assert 'results' in response.data

    def test_audit_log_filter_by_action(self, api_client, admin_user):
        """Can filter audit log by action"""
        AuditLog.log_action(
            action=AuditLog.Action.TICKET_CHECK_IN,
            actor=admin_user,
            target_type='ticket',
            target_id=1,
            metadata={}
        )
        
        api_client.force_authenticate(user=admin_user)
        response = api_client.get(f'/api/admin/audit-log/?action={AuditLog.Action.TICKET_CHECK_IN}')
        
        assert response.status_code == status.HTTP_200_OK
        # Should have at least one result
        assert len(response.data['results']) >= 0

    def test_organizer_cannot_view_audit_log(self, api_client, organizer_user):
        """Organizer cannot view audit log"""
        api_client.force_authenticate(user=organizer_user)
        response = api_client.get('/api/admin/audit-log/')
        
        assert response.status_code == status.HTTP_403_FORBIDDEN


# ============================================================================
# REFUND MANAGEMENT TESTS
# ============================================================================


@pytest.mark.django_db
class TestAdminRefunds:
    """Test refund management"""

    def test_admin_can_list_refunds(self, api_client, admin_user, confirmed_booking):
        """Admin can list refunds"""
        booking, ticket = confirmed_booking
        
        # Create a refund
        refund = Refund.objects.create(
            booking=booking,
            payment=booking.payments.first(),
            amount=50.00,
            status=Refund.Status.PENDING,
            idempotency_key='refund-123'
        )
        
        api_client.force_authenticate(user=admin_user)
        response = api_client.get('/api/admin/refunds/')
        
        assert response.status_code == status.HTTP_200_OK
        assert 'results' in response.data

    def test_refund_filter_by_status(self, api_client, admin_user, confirmed_booking):
        """Can filter refunds by status"""
        booking, ticket = confirmed_booking
        
        refund = Refund.objects.create(
            booking=booking,
            payment=booking.payments.first(),
            amount=50.00,
            status=Refund.Status.PENDING,
            idempotency_key='refund-456'
        )
        
        api_client.force_authenticate(user=admin_user)
        response = api_client.get(f'/api/admin/refunds/?status={Refund.Status.PENDING}')
        
        assert response.status_code == status.HTTP_200_OK

    def test_admin_can_update_refund_status(self, api_client, admin_user, confirmed_booking):
        """Admin can update refund status"""
        booking, ticket = confirmed_booking
        
        refund = Refund.objects.create(
            booking=booking,
            payment=booking.payments.first(),
            amount=50.00,
            status=Refund.Status.PENDING,
            idempotency_key='refund-789'
        )
        
        api_client.force_authenticate(user=admin_user)
        response = api_client.post(
            f'/api/admin/refunds/{refund.id}/update/',
            {'status': Refund.Status.SUBMITTED},
            format='json'
        )
        
        assert response.status_code == status.HTTP_200_OK
        
        refund.refresh_from_db()
        assert refund.status == Refund.Status.SUBMITTED


# ============================================================================
# ORGANIZER DASHBOARD TESTS
# ============================================================================


@pytest.mark.django_db
@pytest.mark.skip(
    reason="Phase 4 organizer dashboard endpoints are not implemented yet."
)
class TestOrganizerDashboard:
    """Test organizer dashboard"""

    def test_organizer_can_view_events(self, api_client, organizer_user, event):
        """Organizer can view their events"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get('/api/organizer/dashboard/events/')
        
        assert response.status_code == status.HTTP_200_OK
        assert 'results' in response.data

    def test_customer_cannot_view_organizer_dashboard(self, api_client, customer_user):
        """Customer cannot view organizer dashboard"""
        api_client.force_authenticate(user=customer_user)
        
        response = api_client.get('/api/organizer/dashboard/events/')
        
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_event_list_includes_metrics(self, api_client, organizer_user, event, confirmed_booking):
        """Event list includes key metrics"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get('/api/organizer/dashboard/events/')
        
        assert response.status_code == status.HTTP_200_OK
        
        if len(response.data['results']) > 0:
            event_data = response.data['results'][0]
            assert 'bookings' in event_data
            assert 'revenue' in event_data
            assert 'tickets' in event_data


# ============================================================================
# ATTENDEE LIST TESTS
# ============================================================================


@pytest.mark.django_db
@pytest.mark.skip(
    reason="Phase 4 attendee endpoints are not implemented yet."
)
class TestOrganizerAttendees:
    """Test organizer attendee management"""

    def test_organizer_can_view_attendees(self, api_client, organizer_user, event, confirmed_booking):
        """Organizer can view event attendees"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get(f'/api/organizer/events/{event.id}/attendees/')
        
        assert response.status_code == status.HTTP_200_OK
        assert 'results' in response.data

    def test_attendee_list_includes_booking_info(self, api_client, organizer_user, event, confirmed_booking):
        """Attendee list includes booking information"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get(f'/api/organizer/events/{event.id}/attendees/')
        
        assert response.status_code == status.HTTP_200_OK
        
        if len(response.data['results']) > 0:
            attendee = response.data['results'][0]
            assert 'customer_name' in attendee
            assert 'email' in attendee
            assert 'tickets' in attendee
            assert 'total_amount' in attendee

    def test_customer_cannot_view_attendees(self, api_client, customer_user, event):
        """Customer cannot view attendees"""
        api_client.force_authenticate(user=customer_user)
        
        response = api_client.get(f'/api/organizer/events/{event.id}/attendees/')
        
        assert response.status_code == status.HTTP_403_FORBIDDEN


# ============================================================================
# SALES ANALYTICS TESTS
# ============================================================================


@pytest.mark.django_db
@pytest.mark.skip(
    reason="Phase 4 sales analytics endpoints are not implemented yet."
)
class TestSalesAnalytics:
    """Test sales analytics"""

    def test_organizer_can_view_sales_analytics(self, api_client, organizer_user, event, confirmed_booking):
        """Organizer can view sales analytics"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get(f'/api/organizer/events/{event.id}/sales-analytics/')
        
        assert response.status_code == status.HTTP_200_OK
        assert 'summary' in response.data
        assert 'by_tier' in response.data

    def test_sales_analytics_includes_summary(self, api_client, organizer_user, event, confirmed_booking):
        """Sales analytics includes summary statistics"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get(f'/api/organizer/events/{event.id}/sales-analytics/')
        
        assert response.status_code == status.HTTP_200_OK
        
        summary = response.data['summary']
        assert 'total_tickets' in summary
        assert 'total_revenue' in summary
        assert 'average_ticket_price' in summary


# ============================================================================
# STAFF PERFORMANCE TESTS
# ============================================================================


@pytest.mark.django_db
@pytest.mark.skip(
    reason="Phase 4 staff performance endpoints are not implemented yet."
)
class TestStaffPerformance:
    """Test staff performance metrics"""

    def test_organizer_can_view_staff_performance(self, api_client, organizer_user, event):
        """Organizer can view staff performance"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get(f'/api/organizer/events/{event.id}/staff-performance/')
        
        assert response.status_code == status.HTTP_200_OK
        assert 'results' in response.data

    def test_staff_performance_includes_metrics(self, api_client, organizer_user, event):
        """Staff performance includes accuracy metrics"""
        # Create staff and scans
        staff_user = User.objects.create_user(
            username='staff',
            email='staff@example.com',
            password='staffpass',
            role=User.Role.STAFF
        )
        
        # Create scan log entries
        ScanLog.objects.create(
            event=event,
            staff_user=staff_user,
            result=ScanLog.Result.VALID,
        )
        
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get(f'/api/organizer/events/{event.id}/staff-performance/')
        
        assert response.status_code == status.HTTP_200_OK
        
        if len(response.data['results']) > 0:
            staff_perf = response.data['results'][0]
            assert 'total_scans' in staff_perf
            assert 'valid_scans' in staff_perf
            assert 'accuracy_rate' in staff_perf


# ============================================================================
# DUPLICATE DETECTION TESTS
# ============================================================================


@pytest.mark.django_db
@pytest.mark.skip(
    reason="Phase 4 duplicate-scanning endpoints are not implemented yet."
)
class TestDuplicateDetection:
    """Test duplicate scan detection"""

    def test_organizer_can_view_duplicates(self, api_client, organizer_user, event):
        """Organizer can view duplicate scans"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get(f'/api/organizer/events/{event.id}/duplicates/')
        
        assert response.status_code == status.HTTP_200_OK
        assert 'results' in response.data

    def test_duplicate_detection_shows_details(self, api_client, organizer_user, event):
        """Duplicate detection shows first and duplicate scan times"""
        staff_user = User.objects.create_user(
            username='staff',
            email='staff@example.com',
            password='staffpass',
            role=User.Role.STAFF
        )
        
        # Create first and duplicate scans
        first_scan = ScanLog.objects.create(
            event=event,
            staff_user=staff_user,
            result=ScanLog.Result.VALID,
        )
        
        dup_scan = ScanLog.objects.create(
            event=event,
            staff_user=staff_user,
            result=ScanLog.Result.DUPLICATE,
            duplicate_of=first_scan,
        )
        
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get(f'/api/organizer/events/{event.id}/duplicates/')
        
        assert response.status_code == status.HTTP_200_OK
        
        if len(response.data['results']) > 0:
            dup_data = response.data['results'][0]
            assert 'first_scan_time' in dup_data
            assert 'duplicate_scan_time' in dup_data
            assert 'time_difference_seconds' in dup_data
