"""
Tests for Phase 2: Organizer Event Management
"""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from events.models import Event, Venue, Organizer, EventStaff
from core.models import AuditLog
from datetime import timedelta
from django.utils import timezone
from decimal import Decimal

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def admin_user():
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
def customer_user():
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
    return Venue.objects.create(
        name='Test Arena',
        address='123 Main St',
        city='Test City'
    )


@pytest.fixture
def event_1(organizer_user, venue):
    organizer_profile = organizer_user.organizer_profile
    return Event.objects.create(
        name='Conference 2024',
        organizer=organizer_profile,
        venue=venue,
        starts_at=timezone.now() + timedelta(days=1),
        ends_at=timezone.now() + timedelta(days=1, hours=2),
        description='Test event'
    )


@pytest.fixture
def event_2(organizer_user_2, venue):
    organizer_profile = organizer_user_2.organizer_profile
    return Event.objects.create(
        name='Music Festival 2024',
        organizer=organizer_profile,
        venue=venue,
        starts_at=timezone.now() + timedelta(days=2),
        ends_at=timezone.now() + timedelta(days=2, hours=4),
        description='Test event 2'
    )


@pytest.mark.django_db
class TestOrganizerEventCreation:
    """Test organizer can create events"""
    
    def test_organizer_can_create_event(self, api_client, organizer_user, venue):
        """Organizer should be able to create an event"""
        api_client.force_authenticate(user=organizer_user)
        
        payload = {
            'name': 'New Conference',
            'description': 'A great conference',
            'venue_id': venue.id,
            'starts_at': timezone.now() + timedelta(days=5),
            'ends_at': timezone.now() + timedelta(days=5, hours=3),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        assert Event.objects.filter(name='New Conference').exists()
        
        # Verify event is linked to organizer
        event = Event.objects.get(name='New Conference')
        assert event.organizer.user == organizer_user
    
    def test_customer_cannot_create_event(self, api_client, customer_user, venue):
        """Customer should NOT be able to create an event"""
        api_client.force_authenticate(user=customer_user)
        
        payload = {
            'name': 'Hacked Event',
            'description': 'Should not work',
            'venue_id': venue.id,
            'starts_at': timezone.now() + timedelta(days=5),
            'ends_at': timezone.now() + timedelta(days=5, hours=3),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    def test_event_creation_logs_audit_trail(self, api_client, organizer_user, venue):
        """Event creation should create audit log"""
        api_client.force_authenticate(user=organizer_user)
        
        payload = {
            'name': 'Audited Event',
            'description': 'Should be logged',
            'venue_id': venue.id,
            'starts_at': timezone.now() + timedelta(days=5),
            'ends_at': timezone.now() + timedelta(days=5, hours=3),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        
        # Check audit log was created
        audit_logs = AuditLog.objects.filter(
            action=AuditLog.Action.EVENT_CREATED,
            actor=organizer_user
        )
        assert audit_logs.exists()


@pytest.mark.django_db
class TestOrganizerEventList:
    """Test organizer can list only own events"""
    
    def test_organizer_sees_only_own_events(self, api_client, organizer_user, organizer_user_2, event_1, event_2):
        """Organizer should only see their own events in list"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get('/api/organizer/events/')
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['results']) == 1
        assert response.data['results'][0]['name'] == 'Conference 2024'
    
    def test_organizer_cannot_see_other_organizers_events(self, api_client, organizer_user, organizer_user_2, event_1, event_2):
        """Organizer should NOT see other organizers' events"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get('/api/organizer/events/')
        
        event_names = [e['name'] for e in response.data['results']]
        assert 'Music Festival 2024' not in event_names

    def test_admin_sees_events_from_all_organizers(
        self, api_client, admin_user, event_1, event_2
    ):
        api_client.force_authenticate(user=admin_user)

        response = api_client.get('/api/organizer/events/')

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['results']) == 2


@pytest.mark.django_db
class TestOrganizerEventUpdate:
    """Test organizer can update own events"""
    
    def test_organizer_can_update_own_event(self, api_client, organizer_user, event_1):
        """Organizer should be able to update their own event"""
        api_client.force_authenticate(user=organizer_user)
        
        payload = {
            'name': 'Updated Conference Name',
            'description': 'Updated description',
            'venue_id': event_1.venue.id,
            'starts_at': event_1.starts_at,
            'ends_at': event_1.ends_at,
        }
        
        response = api_client.put(
            f'/api/organizer/events/{event_1.id}/update/',
            payload,
            format='json'
        )
        
        assert response.status_code == status.HTTP_200_OK
        
        event_1.refresh_from_db()
        assert event_1.name == 'Updated Conference Name'
    
    def test_organizer_cannot_update_other_organizers_event(self, api_client, organizer_user, organizer_user_2, event_2):
        """Organizer should NOT be able to update another organizer's event"""
        api_client.force_authenticate(user=organizer_user)
        
        payload = {
            'name': 'Hacked Event Name',
            'description': 'Should not work',
            'venue_id': event_2.venue.id,
            'starts_at': event_2.starts_at,
            'ends_at': event_2.ends_at,
        }
        
        response = api_client.put(
            f'/api/organizer/events/{event_2.id}/update/',
            payload,
            format='json'
        )
        
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestOrganizerEventDelete:
    """Test organizer can delete own events"""
    
    def test_organizer_can_delete_own_event(self, api_client, organizer_user, event_1):
        """Organizer should be able to delete their own event"""
        event_id = event_1.id
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.delete(
            f'/api/organizer/events/{event_id}/delete/'
        )
        
        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not Event.objects.filter(id=event_id).exists()
    
    def test_organizer_cannot_delete_other_organizers_event(self, api_client, organizer_user, organizer_user_2, event_2):
        """Organizer should NOT be able to delete another organizer's event"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.delete(
            f'/api/organizer/events/{event_2.id}/delete/'
        )
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert Event.objects.filter(id=event_2.id).exists()


@pytest.mark.django_db
class TestOrganizerDashboard:
    """Test organizer dashboard statistics"""
    
    def test_organizer_can_access_dashboard(self, api_client, organizer_user):
        """Organizer should be able to access dashboard stats"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get('/api/organizer/dashboard/stats/')
        
        assert response.status_code == status.HTTP_200_OK
        assert 'total_events' in response.data
        assert 'total_bookings' in response.data
        assert 'total_revenue' in response.data
    
    def test_customer_cannot_access_organizer_dashboard(self, api_client, customer_user):
        """Customer should NOT be able to access organizer dashboard"""
        api_client.force_authenticate(user=customer_user)
        
        response = api_client.get('/api/organizer/dashboard/stats/')
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    def test_dashboard_shows_only_organizers_stats(self, api_client, organizer_user, organizer_user_2, event_1, event_2):
        """Dashboard should show only authenticated organizer's stats"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get('/api/organizer/dashboard/stats/')
        
        assert response.status_code == status.HTTP_200_OK
        # Should show 1 event (event_1), not 2
        assert response.data['total_events'] == 1

    def test_admin_can_access_global_dashboard_without_organizer_profile(
        self, api_client, admin_user, event_1, event_2
    ):
        api_client.force_authenticate(user=admin_user)

        response = api_client.get('/api/organizer/dashboard/stats/')

        assert response.status_code == status.HTTP_200_OK
        assert response.data['total_events'] == 2


@pytest.mark.django_db
class TestOrganizerDataIsolation:
    """Test data isolation between organizers"""
    
    def test_organizer_a_cannot_access_organizer_b_event_detail(self, api_client, organizer_user, organizer_user_2, event_2):
        """Organizer A should NOT be able to GET Organizer B's event detail"""
        api_client.force_authenticate(user=organizer_user)
        
        response = api_client.get(f'/api/organizer/events/{event_2.id}/')
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    def test_admin_can_access_any_organizers_event(self, api_client, admin_user, event_1, event_2):
        """Admin should be able to access any event detail"""
        api_client.force_authenticate(user=admin_user)
        
        # Should be able to access event_1 (organizer_user's event)
        response = api_client.get(f'/api/organizer/events/{event_1.id}/')
        assert response.status_code == status.HTTP_200_OK
        
        # Should be able to access event_2 (organizer_user_2's event)
        response = api_client.get(f'/api/organizer/events/{event_2.id}/')
        assert response.status_code == status.HTTP_200_OK
