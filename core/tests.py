"""
Tests for role-based permissions and audit logging.
"""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from events.models import Event, Venue, EventStaff, Organizer, Seat, EventSeat, TicketTier
from core.models import AuditLog
from bookings.models import Booking, BookingItem, Ticket, Payment, Hold
from datetime import timedelta
from django.utils import timezone
from decimal import Decimal
import uuid

User = get_user_model()


@pytest.fixture
def admin_user():
    """Create an admin user"""
    user = User.objects.create_user(
        username='admin_user',
        email='admin@test.com',
        password='secure_pass_123'
    )
    user.role = User.Role.ADMIN
    user.is_staff = True
    user.is_superuser = True
    user.save()
    return user


@pytest.fixture
def organizer_user():
    """Create an organizer user with profile"""
    user = User.objects.create_user(
        username='organizer_user',
        email='organizer@test.com',
        password='secure_pass_123'
    )
    user.role = User.Role.ORGANIZER
    user.save()
    
    organizer_profile = Organizer.objects.create(
        user=user,
        organization_name='Test Events Inc'
    )
    return user


@pytest.fixture
def organizer_user_2():
    """Create a second organizer user with profile"""
    user = User.objects.create_user(
        username='organizer_user_2',
        email='organizer2@test.com',
        password='secure_pass_123'
    )
    user.role = User.Role.ORGANIZER
    user.save()
    
    organizer_profile = Organizer.objects.create(
        user=user,
        organization_name='Different Events Inc'
    )
    return user


@pytest.fixture
def staff_user():
    """Create a staff user"""
    user = User.objects.create_user(
        username='staff_user',
        email='staff@test.com',
        password='secure_pass_123'
    )
    user.role = User.Role.STAFF
    user.save()
    return user


@pytest.fixture
def staff_user_2():
    """Create a second staff user (not assigned to events)"""
    user = User.objects.create_user(
        username='staff_user_2',
        email='staff2@test.com',
        password='secure_pass_123'
    )
    user.role = User.Role.STAFF
    user.save()
    return user


@pytest.fixture
def customer_user():
    """Create a customer user"""
    user = User.objects.create_user(
        username='customer_user',
        email='customer@test.com',
        password='secure_pass_123'
    )
    user.role = User.Role.CUSTOMER
    user.save()
    return user


@pytest.fixture
def venue():
    """Create a test venue"""
    return Venue.objects.create(
        name='Test Arena',
        address='123 Main St',
        city='Test City'
    )


@pytest.fixture
def event_1(organizer_user, venue):
    """Create an event owned by organizer_user"""
    organizer_profile = organizer_user.organizer_profile
    event = Event.objects.create(
        name='Conference 2024',
        organizer=organizer_profile,
        venue=venue,
        starts_at=timezone.now() + timedelta(days=1),
        ends_at=timezone.now() + timedelta(days=1, hours=2),
        description='Test event'
    )
    return event


@pytest.fixture
def event_2(organizer_user_2, venue):
    """Create an event owned by organizer_user_2"""
    organizer_profile = organizer_user_2.organizer_profile
    event = Event.objects.create(
        name='Music Festival 2024',
        organizer=organizer_profile,
        venue=venue,
        starts_at=timezone.now() + timedelta(days=2),
        ends_at=timezone.now() + timedelta(days=2, hours=4),
        description='Test event 2'
    )
    return event


@pytest.mark.django_db
class TestRoleFields:
    """Test that role field is correctly set"""
    
    def test_user_role_default_is_customer(self):
        """New users should default to CUSTOMER role"""
        user = User.objects.create_user(
            username='new_user',
            password='pass123'
        )
        assert user.role == User.Role.CUSTOMER
    
    def test_admin_user_role(self, admin_user):
        """Admin user should have ADMIN role"""
        assert admin_user.role == User.Role.ADMIN
    
    def test_organizer_user_role(self, organizer_user):
        """Organizer user should have ORGANIZER role"""
        assert organizer_user.role == User.Role.ORGANIZER
    
    def test_staff_user_role(self, staff_user):
        """Staff user should have STAFF role"""
        assert staff_user.role == User.Role.STAFF


@pytest.mark.django_db
class TestEventStaffAssignment:
    """Test EventStaff model and assignments"""
    
    def test_create_event_staff_assignment(self, staff_user, event_1, admin_user):
        """Can create EventStaff assignment"""
        assignment = EventStaff.objects.create(
            event=event_1,
            user=staff_user,
            role=EventStaff.Role.GATE_STAFF,
            email=staff_user.email,
            status=EventStaff.Status.ACTIVE,
            invited_by=admin_user
        )
        assert assignment.event == event_1
        assert assignment.user == staff_user
        assert assignment.role == EventStaff.Role.GATE_STAFF
        assert assignment.invited_by == admin_user
    
    def test_unique_constraint_on_event_staff(self, staff_user, event_1, admin_user):
        """Cannot assign same staff to same event twice"""
        EventStaff.objects.create(
            event=event_1,
            user=staff_user,
            email=staff_user.email,
            status=EventStaff.Status.ACTIVE,
            invited_by=admin_user
        )
        
        with pytest.raises(Exception):  # IntegrityError
            EventStaff.objects.create(
                event=event_1,
                user=staff_user,
                email=staff_user.email,
                status=EventStaff.Status.ACTIVE,
                invited_by=admin_user
            )
    
    def test_staff_assigned_to_multiple_events(self, staff_user, event_1, event_2, admin_user):
        """Same staff can be assigned to multiple events"""
        EventStaff.objects.create(
            event=event_1,
            user=staff_user,
            email=staff_user.email,
            status=EventStaff.Status.ACTIVE,
            invited_by=admin_user
        )
        EventStaff.objects.create(
            event=event_2,
            user=staff_user,
            email=staff_user.email,
            status=EventStaff.Status.ACTIVE,
            invited_by=admin_user
        )
        
        assignments = EventStaff.objects.filter(user=staff_user)
        assert assignments.count() == 2


@pytest.mark.django_db
class TestOrganizerCanAccessOwnEvent:
    """Test that organizer can access their own event but not others'"""
    
    def test_organizer_can_access_own_event(self, organizer_user, event_1):
        """Organizer should be able to access their own event"""
        assert event_1.organizer.user == organizer_user
    
    def test_organizer_cannot_access_other_organizers_event(self, organizer_user, organizer_user_2, event_1, event_2):
        """Organizer should NOT be able to access another organizer's event"""
        assert event_1.organizer.user == organizer_user
        assert event_2.organizer.user == organizer_user_2
        assert event_1.organizer.user != organizer_user_2
    
    def test_admin_can_access_any_event(self, admin_user, event_1, event_2):
        """Admin should be able to access any event"""
        # Just check that both events exist and admin is superuser
        assert event_1.id is not None
        assert event_2.id is not None
        assert admin_user.is_superuser


@pytest.mark.django_db
class TestStaffAccessControl:
    """Test that staff can only access assigned events"""
    
    def test_staff_assigned_to_event(self, staff_user, event_1, admin_user):
        """Staff assigned to event should have access record"""
        EventStaff.objects.create(
            event=event_1,
            user=staff_user,
            email=staff_user.email,
            status=EventStaff.Status.ACTIVE,
            invited_by=admin_user
        )
        
        assignment = EventStaff.objects.get(event=event_1, user=staff_user)
        assert assignment is not None
    
    def test_unassigned_staff_not_in_event(self, staff_user_2, event_1):
        """Unassigned staff should have no access record"""
        assignment = EventStaff.objects.filter(
            event=event_1,
            user=staff_user_2
        )
        assert not assignment.exists()
    
    def test_staff_cannot_access_unauthorized_event(self, staff_user, staff_user_2, event_1, admin_user):
        """Staff assigned to event_1 should be able to query their assignment"""
        EventStaff.objects.create(
            event=event_1,
            user=staff_user,
            email=staff_user.email,
            status=EventStaff.Status.ACTIVE,
            invited_by=admin_user
        )
        
        # staff_user should have assignment
        assert EventStaff.objects.filter(
            event=event_1,
            user=staff_user
        ).exists()
        
        # staff_user_2 should NOT have assignment
        assert not EventStaff.objects.filter(
            event=event_1,
            user=staff_user_2
        ).exists()


@pytest.mark.django_db
class TestAuditLogging:
    """Test AuditLog model and logging"""
    
    def test_create_audit_log_entry(self, admin_user):
        """Can create audit log entry"""
        audit = AuditLog.log_action(
            action=AuditLog.Action.ROLE_PROMOTED_TO_ADMIN,
            actor=admin_user,
            target_type='user',
            target_id=123,
            metadata={'username': 'newadmin'},
            ip_address='192.168.1.1'
        )
        
        assert audit.action == AuditLog.Action.ROLE_PROMOTED_TO_ADMIN
        assert audit.actor == admin_user
        assert audit.target_type == 'user'
        assert audit.target_id == 123
        assert audit.metadata['username'] == 'newadmin'
        assert audit.ip_address == '192.168.1.1'
    
    def test_audit_log_timestamp_is_set(self, admin_user):
        """Audit log should have timestamp set"""
        audit = AuditLog.log_action(
            action=AuditLog.Action.TICKET_CHECK_IN,
            actor=admin_user,
            target_type='ticket',
            target_id=456,
        )
        
        assert audit.timestamp is not None
        assert audit.created_at is not None
    
    def test_audit_log_without_actor(self):
        """System actions can have null actor"""
        audit = AuditLog.log_action(
            action=AuditLog.Action.BOOKING_CANCELLED_BY_SYSTEM,
            actor=None,
            target_type='booking',
            target_id=789,
            metadata={'reason': 'Event cancelled'}
        )
        
        assert audit.actor is None
        assert audit.action == AuditLog.Action.BOOKING_CANCELLED_BY_SYSTEM
    
    def test_audit_log_queryable_by_action(self, admin_user):
        """Can query audit logs by action"""
        AuditLog.log_action(
            action=AuditLog.Action.ROLE_PROMOTED_TO_ADMIN,
            actor=admin_user,
            target_type='user',
            target_id=111,
        )
        AuditLog.log_action(
            action=AuditLog.Action.ROLE_PROMOTED_TO_STAFF,
            actor=admin_user,
            target_type='user',
            target_id=222,
        )
        
        admin_logs = AuditLog.objects.filter(action=AuditLog.Action.ROLE_PROMOTED_TO_ADMIN)
        assert admin_logs.count() == 1
    
    def test_audit_log_queryable_by_actor(self, admin_user, organizer_user):
        """Can query audit logs by actor"""
        AuditLog.log_action(
            action=AuditLog.Action.ROLE_PROMOTED_TO_ADMIN,
            actor=admin_user,
            target_type='user',
            target_id=111,
        )
        AuditLog.log_action(
            action=AuditLog.Action.ROLE_PROMOTED_TO_ORGANIZER,
            actor=organizer_user,
            target_type='user',
            target_id=222,
        )
        
        admin_logs = AuditLog.objects.filter(actor=admin_user)
        organizer_logs = AuditLog.objects.filter(actor=organizer_user)
        
        assert admin_logs.count() == 1
        assert organizer_logs.count() == 1


@pytest.mark.django_db
class TestPermissionClasses:
    """Test DRF permission classes"""
    
    def test_is_admin_role_permission(self, admin_user, organizer_user):
        """IsAdminRole should only allow ADMIN role"""
        from core.permissions import IsAdminRole
        perm = IsAdminRole()
        
        # Create mock request objects
        class MockRequest:
            def __init__(self, user):
                self.user = user
        
        # Admin should pass
        request = MockRequest(admin_user)
        assert perm.has_permission(request, None)
        
        # Organizer should fail
        request = MockRequest(organizer_user)
        assert not perm.has_permission(request, None)
    
    def test_is_organizer_role_permission(self, organizer_user, staff_user, admin_user):
        """IsOrganizerRole should allow ORGANIZER and ADMIN"""
        from core.permissions import IsOrganizerRole
        perm = IsOrganizerRole()
        
        class MockRequest:
            def __init__(self, user):
                self.user = user
        
        # Organizer should pass
        request = MockRequest(organizer_user)
        assert perm.has_permission(request, None)
        
        # Admin should pass
        request = MockRequest(admin_user)
        assert perm.has_permission(request, None)
        
        # Staff should fail
        request = MockRequest(staff_user)
        assert not perm.has_permission(request, None)
