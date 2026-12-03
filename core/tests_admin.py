"""
Comprehensive tests for admin dashboard endpoints (Phase 3).

Tests cover:
- Admin user management (list, role assignment)
- Admin staff assignments
- Payment analytics
- Refund tracking
- System health metrics
- Permission enforcement (only admins can access)
"""

import pytest
from decimal import Decimal
from datetime import timedelta

from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from events.models import Event, Organizer, EventStaff, Venue, TicketTier, EventSeat, Seat
from bookings.models import Booking, BookingItem, Payment, Refund, Hold
from core.models import AuditLog

User = get_user_model()


@pytest.fixture
def admin_user(db):
    """Create an admin user"""
    return User.objects.create_user(
        username='admin_user',
        email='admin@example.com',
        password='admin-password',
        role=User.Role.ADMIN
    )


@pytest.fixture
def staff_user(db):
    """Create a staff user"""
    return User.objects.create_user(
        username='staff_user',
        email='staff@example.com',
        password='staff-password',
        role=User.Role.STAFF
    )


@pytest.fixture
def organizer_user(db):
    """Create an organizer user"""
    user = User.objects.create_user(
        username='organizer_user',
        email='organizer@example.com',
        password='organizer-password',
        role=User.Role.ORGANIZER
    )
    Organizer.objects.create(
        user=user,
        organization_name='Test Organization'
    )
    return user


@pytest.fixture
def customer_user(db):
    """Create a customer user"""
    return User.objects.create_user(
        username='customer_user',
        email='customer@example.com',
        password='customer-password',
        role=User.Role.CUSTOMER
    )


@pytest.fixture
def venue(db):
    """Create a test venue"""
    return Venue.objects.create(
        name='Test Venue',
        address='123 Test St',
        city='Test City'
    )


@pytest.fixture
def event(db, organizer_user, venue):
    """Create a test event"""
    organizer = Organizer.objects.get(user=organizer_user)
    return Event.objects.create(
        name='Test Event',
        organizer=organizer,
        venue=venue,
        starts_at=timezone.now() + timedelta(days=7),
        ends_at=timezone.now() + timedelta(days=7, hours=4)
    )


@pytest.fixture
def ticket_tier(db, event):
    """Create a ticket tier"""
    return TicketTier.objects.create(
        event=event,
        name='VIP',
        price=Decimal('100.00')
    )


@pytest.fixture
def sample_payment(db, customer_user, event, ticket_tier, venue):
    """Create a sample payment for testing analytics"""
    seat = Seat.objects.create(venue=venue, row='A', number=1)
    event_seat = EventSeat.objects.create(
        event=event,
        seat=seat,
        ticket_tier=ticket_tier
    )
    
    booking = Booking.objects.create(
        user=customer_user,
        status=Booking.Status.HELD
    )
    booking_item = BookingItem.objects.create(
        booking=booking,
        event_seat=event_seat,
        price=Decimal('100.00')
    )
    
    return Payment.objects.create(
        booking=booking,
        amount=Decimal('100.00'),
        status=Payment.Status.SUCCEEDED,
        provider='stripe',
        idempotency_key='core-tests-sample-payment',
    )


# ============================================================================
# ADMIN USER LIST VIEW TESTS
# ============================================================================

@pytest.mark.django_db
def test_admin_user_list_requires_admin_role(admin_user, customer_user):
    """Only admins can view user list"""
    client = APIClient()
    
    # Customer cannot access
    client.force_authenticate(user=customer_user)
    response = client.get('/api/admin/users/')
    assert response.status_code == status.HTTP_403_FORBIDDEN
    
    # Admin can access
    client.force_authenticate(user=admin_user)
    response = client.get('/api/admin/users/')
    assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_admin_user_list_shows_all_users(admin_user, organizer_user, staff_user, customer_user):
    """Admin can see all users with their roles"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/users/')
    assert response.status_code == status.HTTP_200_OK
    
    # Should have all 4 users
    data = response.data
    assert 'results' in data or isinstance(data, list) or 'count' in data
    users = data.get('results', data) if isinstance(data, dict) else data
    assert len(users) >= 4  # admin, organizer, staff, customer


@pytest.mark.django_db
def test_admin_user_list_includes_user_stats(admin_user, customer_user):
    """Admin user list includes booking and event stats"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/users/')
    assert response.status_code == status.HTTP_200_OK
    
    # Check response structure
    data = response.data
    users = data.get('results', data) if isinstance(data, dict) else data
    if users:
        user_data = users[0] if isinstance(users, list) else users
        assert 'username' in user_data
        assert 'role' in user_data
        assert 'total_bookings' in user_data or 'role_display' in user_data


@pytest.mark.django_db
def test_admin_user_list_searchable(admin_user, customer_user):
    """Admin can search users by username"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/users/?search=customer_user')
    assert response.status_code == status.HTTP_200_OK


# ============================================================================
# ADMIN ROLE ASSIGNMENT VIEW TESTS
# ============================================================================

@pytest.mark.django_db
def test_admin_role_assignment_requires_admin(admin_user, customer_user):
    """Only admins can assign roles"""
    client = APIClient()
    
    # Non-admin cannot assign roles
    client.force_authenticate(user=customer_user)
    response = client.patch(
        f'/api/admin/users/{customer_user.id}/role/',
        {'role': User.Role.ORGANIZER},
        format='json'
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_can_promote_customer_to_organizer(admin_user, customer_user):
    """Admin can promote a customer to organizer"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    assert customer_user.role == User.Role.CUSTOMER
    
    response = client.patch(
        f'/api/admin/users/{customer_user.id}/role/',
        {'role': User.Role.ORGANIZER, 'reason': 'Event organizer application approved'},
        format='json'
    )
    
    assert response.status_code == status.HTTP_200_OK
    assert response.data['new_role'] == User.Role.ORGANIZER
    
    # Verify role was changed
    customer_user.refresh_from_db()
    assert customer_user.role == User.Role.ORGANIZER
    
    # Verify audit log was created
    audit_log = AuditLog.objects.filter(
        actor=admin_user,
        target_type='user',
        target_id=customer_user.id,
        action=AuditLog.Action.ROLE_PROMOTED_TO_ORGANIZER
    ).first()
    assert audit_log is not None
    assert audit_log.metadata['username'] == 'customer_user'
    assert audit_log.metadata['reason'] == 'Event organizer application approved'


@pytest.mark.django_db
def test_admin_can_demote_organizer_to_customer(admin_user, organizer_user):
    """Admin can demote an organizer to customer"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    assert organizer_user.role == User.Role.ORGANIZER
    
    response = client.patch(
        f'/api/admin/users/{organizer_user.id}/role/',
        {'role': User.Role.CUSTOMER, 'reason': 'Violated terms of service'},
        format='json'
    )
    
    assert response.status_code == status.HTTP_200_OK
    
    organizer_user.refresh_from_db()
    assert organizer_user.role == User.Role.CUSTOMER


@pytest.mark.django_db
def test_admin_role_assignment_rejects_same_role(admin_user, organizer_user):
    """Cannot assign the same role user already has"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.patch(
        f'/api/admin/users/{organizer_user.id}/role/',
        {'role': User.Role.ORGANIZER},
        format='json'
    )
    
    assert response.status_code == status.HTTP_200_OK
    assert 'already has this role' in response.data.get('message', '').lower()


@pytest.mark.django_db
def test_admin_role_assignment_rejects_invalid_role(admin_user, customer_user):
    """Cannot assign invalid role"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.patch(
        f'/api/admin/users/{customer_user.id}/role/',
        {'role': 'invalid_role'},
        format='json'
    )
    
    assert response.status_code == status.HTTP_400_BAD_REQUEST


# ============================================================================
# ADMIN STAFF ASSIGNMENT VIEW TESTS
# ============================================================================

@pytest.mark.django_db
def test_admin_staff_assignment_requires_admin(admin_user, staff_user, event):
    """Only admins can assign staff to events"""
    client = APIClient()
    
    client.force_authenticate(user=staff_user)
    response = client.post(
        '/api/admin/staff-assignments/',
        {
            'user_id': staff_user.id,
            'event_id': event.id,
            'role': EventStaff.Role.GATE_STAFF
        },
        format='json'
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_can_assign_staff_to_event(admin_user, staff_user, event):
    """Admin can assign a staff member to an event"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.post(
        '/api/admin/staff-assignments/',
        {
            'user_id': staff_user.id,
            'event_id': event.id,
            'role': EventStaff.Role.GATE_STAFF
        },
        format='json'
    )
    
    assert response.status_code == status.HTTP_201_CREATED
    assert response.data['user'] == 'staff_user'
    assert response.data['role'] == EventStaff.Role.GATE_STAFF
    
    # Verify assignment was created
    assignment = EventStaff.objects.get(user=staff_user, event=event)
    assert assignment.role == EventStaff.Role.GATE_STAFF
    assert assignment.invited_by == admin_user
    
    # Verify audit log
    audit_log = AuditLog.objects.filter(
        action=AuditLog.Action.STAFF_ASSIGNED_TO_EVENT,
        target_id=assignment.id
    ).first()
    assert audit_log is not None


@pytest.mark.django_db
def test_admin_cannot_assign_non_staff_to_event(admin_user, customer_user, event):
    """Cannot assign non-staff users to events"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.post(
        '/api/admin/staff-assignments/',
        {
            'user_id': customer_user.id,
            'event_id': event.id,
        },
        format='json'
    )
    
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_admin_cannot_double_assign_staff(admin_user, staff_user, event):
    """Cannot assign same staff member twice to same event"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    # First assignment
    response1 = client.post(
        '/api/admin/staff-assignments/',
        {'user_id': staff_user.id, 'event_id': event.id},
        format='json'
    )
    assert response1.status_code == status.HTTP_201_CREATED
    
    # Second assignment should fail
    response2 = client.post(
        '/api/admin/staff-assignments/',
        {'user_id': staff_user.id, 'event_id': event.id},
        format='json'
    )
    assert response2.status_code == status.HTTP_400_BAD_REQUEST


# ============================================================================
# ADMIN PAYMENT ANALYTICS VIEW TESTS
# ============================================================================

@pytest.mark.django_db
def test_admin_payment_analytics_requires_admin(admin_user, customer_user):
    """Only admins can view payment analytics"""
    client = APIClient()
    
    client.force_authenticate(user=customer_user)
    response = client.get('/api/admin/analytics/payments/')
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_payment_analytics_shows_summary(admin_user, sample_payment):
    """Admin can view payment summary statistics"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/analytics/payments/')
    assert response.status_code == status.HTTP_200_OK
    
    data = response.data
    assert 'summary' in data
    assert 'total_revenue' in data['summary']
    assert 'total_transactions' in data['summary']
    assert 'by_status' in data
    assert 'by_provider' in data


@pytest.mark.django_db
def test_admin_payment_analytics_respects_time_filter(admin_user, sample_payment):
    """Payment analytics respects days_back filter"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    # Last 7 days
    response = client.get('/api/admin/analytics/payments/?days=7')
    assert response.status_code == status.HTTP_200_OK
    assert response.data['time_period_days'] == 7


@pytest.mark.django_db
def test_admin_payment_analytics_shows_revenue_breakdown(admin_user, customer_user, event, ticket_tier, venue):
    """Payment analytics shows revenue by status and provider"""
    # Create multiple payments with different statuses
    seat = Seat.objects.create(venue=venue, row='B', number=2)
    event_seat = EventSeat.objects.create(event=event, seat=seat, ticket_tier=ticket_tier)
    
    for status_choice, _ in Payment.Status.choices:
        booking = Booking.objects.create(user=customer_user, status=Booking.Status.HELD)
        BookingItem.objects.create(
            booking=booking,
            event_seat=event_seat,
            price=Decimal('100.00'),
        )
        Payment.objects.create(
            booking=booking,
            amount=Decimal('50.00'),
            status=status_choice,
            provider='stripe',
            idempotency_key=f'admin-analytics-{status_choice}',
        )
    
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/analytics/payments/')
    assert response.status_code == status.HTTP_200_OK
    
    # Check that we have breakdown data
    assert len(response.data['by_status']) > 0


# ============================================================================
# ADMIN REFUND TRACKING VIEW TESTS
# ============================================================================

@pytest.mark.django_db
def test_admin_refund_tracking_requires_admin(admin_user, customer_user):
    """Only admins can view refund tracking"""
    client = APIClient()
    
    client.force_authenticate(user=customer_user)
    response = client.get('/api/admin/tracking/refunds/')
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_refund_tracking_shows_summary(admin_user, sample_payment):
    """Admin can view refund summary and list"""
    # Create a refund
    refund = Refund.objects.create(
        booking=sample_payment.booking,
        payment=sample_payment,
        amount=sample_payment.amount,
        status=Refund.Status.PENDING,
        idempotency_key='admin-refund-summary',
    )
    
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/tracking/refunds/')
    assert response.status_code == status.HTTP_200_OK
    
    data = response.data
    assert 'summary' in data
    assert 'refunds' in data
    assert 'total_refunds' in data['summary']
    assert 'pending_refunds' in data['summary']


@pytest.mark.django_db
def test_admin_refund_tracking_filter_by_status(admin_user, sample_payment):
    """Refund tracking can be filtered by status"""
    # Create refunds with different statuses
    for status_choice, _ in Refund.Status.choices:
        Refund.objects.create(
            booking=sample_payment.booking,
            payment=sample_payment,
            amount=Decimal('10.00'),
            status=status_choice,
            idempotency_key=f'admin-refund-status-{status_choice}',
        )
    
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    # Filter by pending status
    response = client.get('/api/admin/tracking/refunds/?status=pending')
    assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_admin_refund_tracking_shows_pending_amount(admin_user, sample_payment):
    """Refund tracking shows total pending refund amount"""
    pending_amount = Decimal('50.00')
    Refund.objects.create(
        booking=sample_payment.booking,
        payment=sample_payment,
        amount=pending_amount,
        status=Refund.Status.PENDING,
        idempotency_key='admin-refund-pending-amount',
    )
    
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/tracking/refunds/')
    assert response.status_code == status.HTTP_200_OK
    
    # Verify pending amount is shown
    assert Decimal(response.data['summary']['pending_amount']) == pending_amount


# ============================================================================
# ADMIN SYSTEM HEALTH VIEW TESTS
# ============================================================================

@pytest.mark.django_db
def test_admin_system_health_requires_admin(admin_user, customer_user):
    """Only admins can view system health"""
    client = APIClient()
    
    client.force_authenticate(user=customer_user)
    response = client.get('/api/admin/system/health/')
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_system_health_shows_user_metrics(admin_user, organizer_user, staff_user, customer_user):
    """System health shows user count and breakdown by role"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/system/health/')
    assert response.status_code == status.HTTP_200_OK
    
    data = response.data
    assert 'users' in data
    assert data['users']['total'] >= 4
    assert 'by_role' in data['users']


@pytest.mark.django_db
def test_admin_system_health_shows_event_metrics(admin_user, event):
    """System health shows event statistics"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/system/health/')
    assert response.status_code == status.HTTP_200_OK
    
    data = response.data
    assert 'events' in data
    assert data['events']['total'] >= 1
    assert 'upcoming' in data['events']
    assert 'past' in data['events']


@pytest.mark.django_db
def test_admin_system_health_shows_booking_metrics(admin_user, sample_payment):
    """System health shows booking statistics and revenue"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/system/health/')
    assert response.status_code == status.HTTP_200_OK
    
    data = response.data
    assert 'bookings' in data
    assert 'total' in data['bookings']
    assert 'by_status' in data['bookings']
    assert 'revenue_30d' in data['bookings']


@pytest.mark.django_db
def test_admin_system_health_shows_organizer_metrics(admin_user, organizer_user):
    """System health shows organizer verification status"""
    # Create unverified organizer
    user2 = User.objects.create_user(
        username='unverified_organizer',
        role=User.Role.ORGANIZER
    )
    Organizer.objects.create(user=user2, organization_name='Unverified', verified=False)
    
    # Verify first organizer
    organizer_user.organizer_profile.verified = True
    organizer_user.organizer_profile.save()
    
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/system/health/')
    assert response.status_code == status.HTTP_200_OK
    
    data = response.data
    assert 'organizers' in data
    assert data['organizers']['verified'] >= 1
    assert data['organizers']['unverified'] >= 1


@pytest.mark.django_db
def test_admin_system_health_shows_staff_metrics(admin_user, staff_user, event):
    """System health shows staff assignment statistics"""
    # Assign staff to event
    EventStaff.objects.create(
        event=event,
        user=staff_user,
        email=staff_user.email,
        status=EventStaff.Status.ACTIVE,
        invited_by=admin_user
    )
    
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/system/health/')
    assert response.status_code == status.HTTP_200_OK
    
    data = response.data
    assert 'staff' in data
    assert data['staff']['total'] >= 1
    assert data['staff']['active_assignments'] >= 1


@pytest.mark.django_db
def test_admin_system_health_includes_timestamp(admin_user):
    """System health includes current timestamp"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    response = client.get('/api/admin/system/health/')
    assert response.status_code == status.HTTP_200_OK
    
    assert 'timestamp' in response.data


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

@pytest.mark.django_db
def test_audit_logs_track_all_admin_actions(admin_user, customer_user, event, staff_user):
    """All admin actions are logged in AuditLog"""
    client = APIClient()
    client.force_authenticate(user=admin_user)
    
    initial_count = AuditLog.objects.count()
    
    # Perform admin actions
    # 1. Role assignment
    client.patch(
        f'/api/admin/users/{customer_user.id}/role/',
        {'role': User.Role.ORGANIZER},
        format='json'
    )
    
    # 2. Staff assignment
    client.post(
        '/api/admin/staff-assignments/',
        {'user_id': staff_user.id, 'event_id': event.id},
        format='json'
    )
    
    # Verify logs were created
    final_count = AuditLog.objects.count()
    assert final_count > initial_count
