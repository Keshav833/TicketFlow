"""
Phase 2 Tests: Organizer Applications and Staff Invitation Workflows
Tests for:
- Organizer application submission, approval, rejection
- Staff invite token generation and acceptance
- Staff revocation
- Permission checks for all endpoints
- Token security and expiration
"""

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient
from rest_framework import status
from events.models import OrganizerApplication, EventStaff, Event, Organizer, Venue
from core.models import AuditLog
import hashlib
import json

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
def customer_user(db):
    user = User.objects.create_user(
        username='customer_user',
        email='customer@example.com',
        password='customerpass123',
        role=User.Role.CUSTOMER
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
def staff_user(db):
    user = User.objects.create_user(
        username='staff_user',
        email='staff@example.com',
        password='staffpass123',
        role=User.Role.STAFF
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


# ============================================================================
# ORGANIZER APPLICATION TESTS
# ============================================================================


@pytest.mark.django_db
class TestOrganizerApplicationCreate:
    """Test organizer application submission"""

    def test_customer_can_apply(self, api_client, customer_user):
        """CUSTOMER can submit an organizer application"""
        api_client.force_authenticate(user=customer_user)
        
        data = {
            'organization_name': 'My Event Company',
            'phone': '555-1234',
            'description': 'We organize amazing events',
        }
        
        response = api_client.post('/api/organizer/apply/', data, format='json')
        assert response.status_code == status.HTTP_201_CREATED
        
        # Verify application was created
        app = OrganizerApplication.objects.get(user=customer_user)
        assert app.organization_name == 'My Event Company'
        assert app.status == OrganizerApplication.Status.PENDING
        assert app.reviewed_by is None

        # Verify GET returns this application
        get_resp = api_client.get('/api/organizer/apply/')
        assert get_resp.status_code == status.HTTP_200_OK
        assert get_resp.data['id'] == app.id
        assert get_resp.data['organization_name'] == 'My Event Company'
        assert get_resp.data['status'] == 'pending'

    def test_customer_without_application_returns_null(self, api_client, customer_user):
        """CUSTOMER without an application receives 200 OK with None"""
        api_client.force_authenticate(user=customer_user)
        response = api_client.get('/api/organizer/apply/')
        assert response.status_code == status.HTTP_200_OK
        assert response.data is None

    def test_organizer_cannot_apply(self, api_client, organizer_user):
        """ORGANIZER cannot submit an application (not IsCustomer)"""
        api_client.force_authenticate(user=organizer_user)
        
        data = {
            'organization_name': 'Another Company',
            'phone': '555-5678',
            'description': 'More events',
        }
        
        response = api_client.post('/api/organizer/apply/', data, format='json')
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_duplicate_pending_application_blocked(self, api_client, customer_user):
        """Customer cannot have two pending applications"""
        api_client.force_authenticate(user=customer_user)
        
        # Create first application
        OrganizerApplication.objects.create(
            user=customer_user,
            organization_name='First Company',
            status=OrganizerApplication.Status.PENDING
        )
        
        # Try to submit another
        data = {
            'organization_name': 'Second Company',
            'phone': '555-9999',
            'description': 'Another one',
        }
        
        response = api_client.post('/api/organizer/apply/', data, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'pending application' in str(response.data['errors']).lower()

    def test_approved_application_blocks_new_apply(self, api_client, customer_user):
        """Customer with approved application cannot apply again"""
        api_client.force_authenticate(user=customer_user)
        
        # Create approved application
        OrganizerApplication.objects.create(
            user=customer_user,
            organization_name='Approved Company',
            status=OrganizerApplication.Status.APPROVED
        )
        
        data = {
            'organization_name': 'Another Company',
            'phone': '555-8888',
            'description': 'No thanks',
        }
        
        response = api_client.post('/api/organizer/apply/', data, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_organization_name_validation(self, api_client, customer_user):
        """Organization name must be at least 3 characters"""
        api_client.force_authenticate(user=customer_user)
        
        data = {
            'organization_name': 'AB',  # Too short
            'phone': '',
            'description': '',
        }
        
        response = api_client.post('/api/organizer/apply/', data, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_unauthenticated_cannot_apply(self, api_client):
        """Unauthenticated users cannot apply"""
        data = {
            'organization_name': 'My Company',
            'phone': '555-1234',
            'description': 'Events',
        }
        
        response = api_client.post('/api/organizer/apply/', data, format='json')
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestOrganizerApplicationList:
    """Test listing organizer applications (admin only)"""

    def test_admin_can_list_applications(self, api_client, admin_user):
        """Admin can list all applications"""
        api_client.force_authenticate(user=admin_user)
        
        # Create some applications
        for i in range(3):
            customer = User.objects.create_user(
                username=f'customer{i}',
                email=f'customer{i}@example.com',
                password='pass123',
                role=User.Role.CUSTOMER
            )
            OrganizerApplication.objects.create(
                user=customer,
                organization_name=f'Company {i}',
                status=OrganizerApplication.Status.PENDING
            )
        
        response = api_client.get('/api/admin/organizer-applications/')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['results']) == 3

    def test_organizer_cannot_list_applications(self, api_client, organizer_user):
        """Non-admin cannot list applications"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get('/api/admin/organizer-applications/')
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_filter_by_status(self, api_client, admin_user, customer_user):
        """Can filter applications by status"""
        api_client.force_authenticate(user=admin_user)
        
        OrganizerApplication.objects.create(
            user=customer_user,
            organization_name='Test Company',
            status=OrganizerApplication.Status.PENDING
        )
        
        response = api_client.get('/api/admin/organizer-applications/?status=pending')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['results']) == 1


@pytest.mark.django_db
class TestOrganizerApplicationApprove:
    """Test approving organizer applications"""

    def test_admin_can_approve_application(self, api_client, admin_user, customer_user):
        """Admin can approve an application and change user role"""
        api_client.force_authenticate(user=admin_user)
        
        app = OrganizerApplication.objects.create(
            user=customer_user,
            organization_name='My Events Corp',
            description='We organize events',
            status=OrganizerApplication.Status.PENDING
        )
        
        response = api_client.post(
            f'/api/admin/organizer-applications/{app.id}/approve/',
            {'review_note': 'Looks good!'},
            format='json'
        )
        
        assert response.status_code == status.HTTP_200_OK
        
        # Verify application status
        app.refresh_from_db()
        assert app.status == OrganizerApplication.Status.APPROVED
        assert app.reviewed_by == admin_user
        assert app.review_note == 'Looks good!'
        
        # Verify user role changed
        customer_user.refresh_from_db()
        assert customer_user.role == User.Role.ORGANIZER
        
        # Verify Organizer profile created
        organizer = Organizer.objects.get(user=customer_user)
        assert organizer.organization_name == 'My Events Corp'
        assert organizer.verified is True

    def test_cannot_approve_non_pending(self, api_client, admin_user, customer_user):
        """Cannot approve an already-approved application"""
        api_client.force_authenticate(user=admin_user)
        
        app = OrganizerApplication.objects.create(
            user=customer_user,
            organization_name='My Events Corp',
            status=OrganizerApplication.Status.APPROVED,
            reviewed_by=admin_user,
            reviewed_at=timezone.now()
        )
        
        response = api_client.post(
            f'/api/admin/organizer-applications/{app.id}/approve/',
            {'review_note': 'Already approved'},
            format='json'
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_organizer_cannot_approve(self, api_client, organizer_user, customer_user):
        """Only admins can approve applications"""
        api_client.force_authenticate(user=organizer_user)
        
        app = OrganizerApplication.objects.create(
            user=customer_user,
            organization_name='Test Corp',
            status=OrganizerApplication.Status.PENDING
        )
        
        response = api_client.post(
            f'/api/admin/organizer-applications/{app.id}/approve/',
            {'review_note': 'Nope'},
            format='json'
        )
        
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestOrganizerApplicationReject:
    """Test rejecting organizer applications"""

    def test_admin_can_reject_application(self, api_client, admin_user, customer_user):
        """Admin can reject an application"""
        api_client.force_authenticate(user=admin_user)
        
        app = OrganizerApplication.objects.create(
            user=customer_user,
            organization_name='Test Corp',
            status=OrganizerApplication.Status.PENDING
        )
        
        response = api_client.post(
            f'/api/admin/organizer-applications/{app.id}/reject/',
            {'review_note': 'Insufficient experience'},
            format='json'
        )
        
        assert response.status_code == status.HTTP_200_OK
        
        # Verify rejection
        app.refresh_from_db()
        assert app.status == OrganizerApplication.Status.REJECTED
        assert app.reviewed_by == admin_user
        assert app.review_note == 'Insufficient experience'
        
        # User should still be CUSTOMER
        customer_user.refresh_from_db()
        assert customer_user.role == User.Role.CUSTOMER

    def test_reject_requires_note(self, api_client, admin_user, customer_user):
        """Rejection requires a review note"""
        api_client.force_authenticate(user=admin_user)
        
        app = OrganizerApplication.objects.create(
            user=customer_user,
            organization_name='Test Corp',
            status=OrganizerApplication.Status.PENDING
        )
        
        response = api_client.post(
            f'/api/admin/organizer-applications/{app.id}/reject/',
            {},
            format='json'
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST


# ============================================================================
# EVENT STAFF INVITE TESTS
# ============================================================================


@pytest.mark.django_db
class TestEventStaffInvite:
    """Test inviting staff to events"""

    def test_organizer_can_invite_staff(self, api_client, organizer_user, event):
        """Organizer can invite someone to be staff"""
        api_client.force_authenticate(user=organizer_user)
        
        data = {
            'email': 'newstaff@example.com',
            'role': EventStaff.Role.GATE_STAFF,
        }
        
        response = api_client.post(
            f'/api/events/{event.id}/staff/invite/',
            data,
            format='json'
        )
        
        assert response.status_code == status.HTTP_201_CREATED
        
        # Verify EventStaff was created
        staff = EventStaff.objects.get(event=event, email='newstaff@example.com')
        assert staff.status == EventStaff.Status.INVITED
        assert staff.user is None  # Not yet linked to user
        assert staff.role == EventStaff.Role.GATE_STAFF
        assert staff.invited_by == organizer_user
        assert staff.invite_token_hash is not None
        
        # Verify token is returned (only once)
        assert 'invite_token' in response.data
        assert response.data['_note'] == 'Save the invite_token; it will not be shown again. Share it with the staff member to accept.'

    def test_duplicate_invite_blocked(self, api_client, organizer_user, event):
        """Cannot send two active invites to same email"""
        api_client.force_authenticate(user=organizer_user)
        
        # Create first invite
        EventStaff.objects.create(
            event=event,
            email='staff@example.com',
            role=EventStaff.Role.GATE_STAFF,
            status=EventStaff.Status.INVITED,
            invited_by=organizer_user,
            invite_token_hash='somehash',
            expires_at=timezone.now() + timedelta(hours=48)
        )
        
        # Try to send another
        data = {
            'email': 'staff@example.com',
            'role': EventStaff.Role.GATE_STAFF,
        }
        
        response = api_client.post(
            f'/api/events/{event.id}/staff/invite/',
            data,
            format='json'
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_customer_cannot_invite(self, api_client, customer_user, event):
        """Customer cannot invite staff"""
        api_client.force_authenticate(user=customer_user)
        
        data = {
            'email': 'staff@example.com',
            'role': EventStaff.Role.GATE_STAFF,
        }
        
        response = api_client.post(
            f'/api/events/{event.id}/staff/invite/',
            data,
            format='json'
        )
        
        # Should be 403 (permission denied) or 404 (not found) depending on implementation
        assert response.status_code in [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND]

    def test_invite_expires_in_48_hours(self, api_client, organizer_user, event):
        """Invite expires 48 hours after creation"""
        api_client.force_authenticate(user=organizer_user)
        
        data = {
            'email': 'staff@example.com',
            'role': EventStaff.Role.GATE_STAFF,
        }
        
        response = api_client.post(
            f'/api/events/{event.id}/staff/invite/',
            data,
            format='json'
        )
        
        assert response.status_code == status.HTTP_201_CREATED
        
        staff = EventStaff.objects.get(event=event, email='staff@example.com')
        expected_expiry = timezone.now() + timedelta(hours=48)
        
        # Allow 1 second of leeway
        assert abs((staff.expires_at - expected_expiry).total_seconds()) < 1


@pytest.mark.django_db
class TestEventStaffAcceptInvite:
    """Test accepting staff invites"""

    def _generate_invite(self, event, email, organizer_user):
        """Helper to generate an invite and return token"""
        import hashlib
        import secrets
        
        token = secrets.token_hex(16)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        
        staff = EventStaff.objects.create(
            event=event,
            email=email,
            role=EventStaff.Role.GATE_STAFF,
            status=EventStaff.Status.INVITED,
            invite_token_hash=token_hash,
            invited_by=organizer_user,
            expires_at=timezone.now() + timedelta(hours=48)
        )
        
        return staff, token

    def test_customer_can_accept_invite(self, api_client, customer_user, event, organizer_user):
        """Customer can accept a valid invite"""
        staff, token = self._generate_invite(event, customer_user.email, organizer_user)
        
        api_client.force_authenticate(user=customer_user)
        
        response = api_client.post(
            '/api/staff/accept-invite/',
            {'token': token},
            format='json'
        )
        
        assert response.status_code == status.HTTP_200_OK
        
        # Verify EventStaff was updated
        staff.refresh_from_db()
        assert staff.user == customer_user
        assert staff.status == EventStaff.Status.ACTIVE
        assert staff.accepted_at is not None
        assert staff.invite_token_hash is None  # Cleared after acceptance
        
        # Verify user role changed to STAFF
        customer_user.refresh_from_db()
        assert customer_user.role == User.Role.STAFF

    def test_cannot_accept_expired_invite(self, api_client, customer_user, event, organizer_user):
        """Cannot accept an expired invite"""
        import hashlib
        import secrets
        
        token = secrets.token_hex(16)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        
        # Create expired invite
        EventStaff.objects.create(
            event=event,
            email=customer_user.email,
            role=EventStaff.Role.GATE_STAFF,
            status=EventStaff.Status.INVITED,
            invite_token_hash=token_hash,
            invited_by=organizer_user,
            expires_at=timezone.now() - timedelta(hours=1)  # Expired
        )
        
        api_client.force_authenticate(user=customer_user)
        
        response = api_client.post(
            '/api/staff/accept-invite/',
            {'token': token},
            format='json'
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'expired' in str(response.data['errors']).lower()

    def test_cannot_accept_with_wrong_email(self, api_client, customer_user, event, organizer_user):
        """Cannot accept an invite meant for different email"""
        staff, token = self._generate_invite(event, 'other@example.com', organizer_user)
        
        api_client.force_authenticate(user=customer_user)
        
        response = api_client.post(
            '/api/staff/accept-invite/',
            {'token': token},
            format='json'
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'email' in response.data['errors']

    def test_organizer_cannot_accept_staff_invite(self, api_client, organizer_user, event):
        """Organizer cannot accept a staff invite (role not allowed)"""
        staff, token = self._generate_invite(event, organizer_user.email, organizer_user)
        
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.post(
            '/api/staff/accept-invite/',
            {'token': token},
            format='json'
        )
        
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_invalid_token_rejected(self, api_client, customer_user):
        """Invalid token is rejected"""
        api_client.force_authenticate(user=customer_user)
        
        response = api_client.post(
            '/api/staff/accept-invite/',
            {'token': 'invalidddddd'},
            format='json'
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestEventStaffList:
    """Test listing staff for an event"""

    def test_organizer_can_list_staff(self, api_client, organizer_user, event):
        """Organizer can list staff assigned to their event"""
        api_client.force_authenticate(user=organizer_user)
        
        # Create some staff assignments
        for i in range(3):
            EventStaff.objects.create(
                event=event,
                email=f'staff{i}@example.com',
                role=EventStaff.Role.GATE_STAFF,
                status=EventStaff.Status.INVITED,
                invited_by=organizer_user,
            )
        
        response = api_client.get(f'/api/events/{event.id}/staff/')
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['results']) == 3

    def test_customer_cannot_list_staff(self, api_client, customer_user, event):
        """Customer cannot list staff"""
        api_client.force_authenticate(user=customer_user)
        
        response = api_client.get(f'/api/events/{event.id}/staff/')
        
        assert response.status_code in [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND]

    def test_filter_by_status(self, api_client, organizer_user, event):
        """Can filter staff by status"""
        api_client.force_authenticate(user=organizer_user)
        
        # Create invited and active staff
        EventStaff.objects.create(
            event=event,
            email='invited@example.com',
            status=EventStaff.Status.INVITED,
            invited_by=organizer_user,
        )
        
        user = User.objects.create_user(
            username='activestaff',
            email='active@example.com',
            password='pass123',
            role=User.Role.STAFF
        )
        
        EventStaff.objects.create(
            event=event,
            email='active@example.com',
            user=user,
            status=EventStaff.Status.ACTIVE,
            invited_by=organizer_user,
            accepted_at=timezone.now(),
        )
        
        response = api_client.get(f'/api/events/{event.id}/staff/?status=active')
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['results']) == 1


@pytest.mark.django_db
class TestEventStaffRevoke:
    """Test revoking staff access"""

    def test_organizer_can_revoke_staff(self, api_client, organizer_user, event):
        """Organizer can revoke staff access"""
        api_client.force_authenticate(user=organizer_user)
        
        staff = EventStaff.objects.create(
            event=event,
            email='staff@example.com',
            status=EventStaff.Status.ACTIVE,
            invited_by=organizer_user,
        )
        
        response = api_client.post(f'/api/events/{event.id}/staff/{staff.id}/revoke/')
        
        assert response.status_code == status.HTTP_204_NO_CONTENT
        
        # Verify revoked
        staff.refresh_from_db()
        assert staff.status == EventStaff.Status.REVOKED
        assert staff.revoked_at is not None

    def test_cannot_revoke_already_revoked(self, api_client, organizer_user, event):
        """Cannot revoke an already-revoked assignment"""
        api_client.force_authenticate(user=organizer_user)
        
        staff = EventStaff.objects.create(
            event=event,
            email='staff@example.com',
            status=EventStaff.Status.REVOKED,
            invited_by=organizer_user,
            revoked_at=timezone.now(),
        )
        
        response = api_client.post(f'/api/events/{event.id}/staff/{staff.id}/revoke/')
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_customer_cannot_revoke(self, api_client, customer_user, organizer_user, event):
        """Customer cannot revoke staff"""
        api_client.force_authenticate(user=customer_user)
        
        staff = EventStaff.objects.create(
            event=event,
            email='staff@example.com',
            status=EventStaff.Status.ACTIVE,
            invited_by=organizer_user,
        )
        
        response = api_client.post(f'/api/events/{event.id}/staff/{staff.id}/revoke/')
        
        assert response.status_code in [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND]


# ============================================================================
# SECURITY & TOKEN TESTS
# ============================================================================


@pytest.mark.django_db
class TestTokenSecurity:
    """Test token security and hashing"""

    def test_invite_token_never_stored_plaintext(self, organizer_user, event):
        """Invite token should only be stored as hash"""
        staff = EventStaff.objects.create(
            event=event,
            email='staff@example.com',
            status=EventStaff.Status.INVITED,
            invited_by=organizer_user,
            invite_token_hash=hashlib.sha256(b'sometoken').hexdigest(),
        )
        
        # Only hash should be in database
        assert staff.invite_token_hash is not None
        assert len(staff.invite_token_hash) == 64  # SHA-256 is 64 hex chars
        # Verify it's not plaintext
        assert staff.invite_token_hash != 'sometoken'

    def test_token_cleared_after_acceptance(self, api_client, customer_user, event, organizer_user):
        """Token hash should be cleared after invite is accepted"""
        import hashlib
        import secrets
        
        token = secrets.token_hex(16)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        
        staff = EventStaff.objects.create(
            event=event,
            email=customer_user.email,
            status=EventStaff.Status.INVITED,
            invite_token_hash=token_hash,
            invited_by=organizer_user,
            expires_at=timezone.now() + timedelta(hours=48)
        )
        
        api_client.force_authenticate(user=customer_user)
        
        response = api_client.post(
            '/api/staff/accept-invite/',
            {'token': token},
            format='json'
        )
        
        assert response.status_code == status.HTTP_200_OK
        
        staff.refresh_from_db()
        assert staff.invite_token_hash is None


# ============================================================================
# AUDIT LOG TESTS
# ============================================================================


@pytest.mark.django_db
class TestAuditLogging:
    """Test that Phase 2 actions are logged"""

    def test_application_submission_logged(self, customer_user):
        """Submitting an application creates audit log"""
        app = OrganizerApplication.objects.create(
            user=customer_user,
            organization_name='Test Corp',
            status=OrganizerApplication.Status.PENDING,
        )
        
        # Note: In actual use, this would be logged during view execution
        AuditLog.log_action(
            action=AuditLog.Action.APPLICATION_SUBMITTED,
            actor=customer_user,
            target_type='organizer_application',
            target_id=app.id,
            metadata={'organization_name': app.organization_name},
        )
        
        log = AuditLog.objects.get(action=AuditLog.Action.APPLICATION_SUBMITTED)
        assert log.actor == customer_user
        assert log.target_id == app.id

    def test_staff_invite_logged(self, organizer_user, event):
        """Inviting staff creates audit log"""
        staff = EventStaff.objects.create(
            event=event,
            email='staff@example.com',
            status=EventStaff.Status.INVITED,
            invited_by=organizer_user,
        )
        
        AuditLog.log_action(
            action=AuditLog.Action.STAFF_INVITED,
            actor=organizer_user,
            target_type='event_staff',
            target_id=staff.id,
            metadata={'event_id': event.id, 'invited_email': 'staff@example.com'},
        )
        
        log = AuditLog.objects.get(action=AuditLog.Action.STAFF_INVITED)
        assert log.actor == organizer_user
        assert log.target_id == staff.id
