"""
Tests for Organizer Event Creation Endpoint with Autocomplete Venue Support
Tests the POST /api/organizer/events/create/ endpoint
"""

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient
from rest_framework import status
from events.models import Event, Organizer, Venue

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def organizer_user(db):
    """Create an organizer user with verified profile"""
    user = User.objects.create_user(
        username='test_organizer',
        email='organizer@example.com',
        password='testpass123',
        role=User.Role.ORGANIZER
    )
    Organizer.objects.create(
        user=user,
        organization_name='Test Organization',
        verified=True
    )
    return user


@pytest.fixture
def venue(db):
    """Create a test venue"""
    return Venue.objects.create(
        name='Test Venue',
        address='123 Test St',
        city='Test City',
    )


@pytest.mark.django_db
class TestOrganizerEventCreate:
    """Test suite for organizer event creation with autocomplete venue support"""

    def test_create_event_with_existing_venue_id(self, api_client, organizer_user, venue):
        """Test successful event creation using existing venue_id"""
        api_client.force_authenticate(user=organizer_user)
        
        starts_at = timezone.now() + timedelta(days=7)
        ends_at = starts_at + timedelta(hours=3)
        
        payload = {
            'name': 'Test Event',
            'description': 'A test event description',
            'venue_id': venue.id,
            'starts_at': starts_at.isoformat(),
            'ends_at': ends_at.isoformat(),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['success'] is True
        assert 'event' in response.data
        
        # Verify event was created with existing venue
        event = Event.objects.get(name='Test Event')
        assert event.organizer == organizer_user.organizer_profile
        assert event.venue == venue
        assert event.description == 'A test event description'

    def test_create_event_with_new_venue_name(self, api_client, organizer_user):
        """Test successful event creation by providing new venue name"""
        api_client.force_authenticate(user=organizer_user)
        
        starts_at = timezone.now() + timedelta(days=7)
        ends_at = starts_at + timedelta(hours=3)
        
        payload = {
            'name': 'Test Event',
            'description': 'A test event',
            'venue_name': 'Brand New Venue',
            'venue_address': '456 New St',
            'venue_city': 'New City',
            'starts_at': starts_at.isoformat(),
            'ends_at': ends_at.isoformat(),
        }
        
        initial_venue_count = Venue.objects.count()
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['success'] is True
        
        # Verify new venue was created
        assert Venue.objects.count() == initial_venue_count + 1
        new_venue = Venue.objects.get(name='Brand New Venue')
        assert new_venue.address == '456 New St'
        assert new_venue.city == 'New City'
        
        # Verify event uses the new venue
        event = Event.objects.get(name='Test Event')
        assert event.venue == new_venue

    def test_create_event_with_existing_venue_name(self, api_client, organizer_user, venue):
        """Test that providing existing venue name reuses the venue instead of creating duplicate"""
        api_client.force_authenticate(user=organizer_user)
        
        starts_at = timezone.now() + timedelta(days=7)
        
        payload = {
            'name': 'Test Event',
            'venue_name': venue.name,  # Use existing venue's name
            'starts_at': starts_at.isoformat(),
        }
        
        initial_venue_count = Venue.objects.count()
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        
        # Verify no new venue was created
        assert Venue.objects.count() == initial_venue_count
        
        # Verify event uses existing venue
        event = Event.objects.get(name='Test Event')
        assert event.venue == venue

    def test_create_event_missing_venue_entirely(self, api_client, organizer_user):
        """Test event creation fails when neither venue_id nor venue_name provided"""
        api_client.force_authenticate(user=organizer_user)
        
        starts_at = timezone.now() + timedelta(days=7)
        
        payload = {
            'name': 'Test Event',
            'description': 'A test event',
            'starts_at': starts_at.isoformat(),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data['success'] is False
        assert 'venue' in response.data['errors']

    def test_create_event_invalid_venue_id(self, api_client, organizer_user):
        """Test event creation fails with non-existent venue_id"""
        api_client.force_authenticate(user=organizer_user)
        
        starts_at = timezone.now() + timedelta(days=7)
        
        payload = {
            'name': 'Test Event',
            'venue_id': 99999,  # Non-existent venue
            'starts_at': starts_at.isoformat(),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data['success'] is False
        assert 'venue_id' in response.data['errors']

    def test_create_event_invalid_dates(self, api_client, organizer_user, venue):
        """Test event creation fails when end time is before start time"""
        api_client.force_authenticate(user=organizer_user)
        
        starts_at = timezone.now() + timedelta(days=7)
        ends_at = starts_at - timedelta(hours=1)  # End before start
        
        payload = {
            'name': 'Test Event',
            'venue_id': venue.id,
            'starts_at': starts_at.isoformat(),
            'ends_at': ends_at.isoformat(),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data['success'] is False
        assert 'ends_at' in response.data['errors']

    def test_create_event_missing_name(self, api_client, organizer_user, venue):
        """Test event creation fails when name is missing"""
        api_client.force_authenticate(user=organizer_user)
        
        starts_at = timezone.now() + timedelta(days=7)
        
        payload = {
            'venue_id': venue.id,
            'starts_at': starts_at.isoformat(),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data['success'] is False
        assert 'name' in response.data['errors']

    def test_create_event_unauthenticated(self, api_client, venue):
        """Test event creation fails for unauthenticated users"""
        starts_at = timezone.now() + timedelta(days=7)
        
        payload = {
            'name': 'Test Event',
            'venue_id': venue.id,
            'starts_at': starts_at.isoformat(),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_create_event_wrong_role(self, api_client, venue):
        """Test event creation fails for non-organizer users"""
        # Create a customer user
        customer = User.objects.create_user(
            username='customer',
            email='customer@example.com',
            password='testpass123',
            role=User.Role.CUSTOMER
        )
        api_client.force_authenticate(user=customer)
        
        starts_at = timezone.now() + timedelta(days=7)
        
        payload = {
            'name': 'Test Event',
            'venue_id': venue.id,
            'starts_at': starts_at.isoformat(),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_create_event_without_ends_at(self, api_client, organizer_user, venue):
        """Test event creation succeeds without ends_at (optional field)"""
        api_client.force_authenticate(user=organizer_user)
        
        starts_at = timezone.now() + timedelta(days=7)
        
        payload = {
            'name': 'Test Event',
            'description': 'Event without end time',
            'venue_id': venue.id,
            'starts_at': starts_at.isoformat(),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['success'] is True
        
        event = Event.objects.get(name='Test Event')
        assert event.ends_at is None

    def test_create_event_new_venue_without_optional_fields(self, api_client, organizer_user):
        """Test creating event with new venue name but no address/city"""
        api_client.force_authenticate(user=organizer_user)
        
        starts_at = timezone.now() + timedelta(days=7)
        
        payload = {
            'name': 'Test Event',
            'venue_name': 'Simple Venue',
            'starts_at': starts_at.isoformat(),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        
        # Verify venue created with defaults
        venue = Venue.objects.get(name='Simple Venue')
        assert venue.address == 'Address not provided'
        assert venue.city == 'City not provided'

    def test_autocomplete_scenario_select_existing(self, api_client, organizer_user, venue):
        """Test autocomplete scenario: user types and selects existing venue"""
        api_client.force_authenticate(user=organizer_user)
        
        starts_at = timezone.now() + timedelta(days=7)
        
        # Simulate user selecting existing venue from autocomplete
        payload = {
            'name': 'Conference 2024',
            'venue_id': venue.id,  # Frontend sends venue_id when existing venue selected
            'starts_at': starts_at.isoformat(),
        }
        
        initial_venue_count = Venue.objects.count()
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        assert Venue.objects.count() == initial_venue_count  # No new venue created

    def test_autocomplete_scenario_create_new(self, api_client, organizer_user):
        """Test autocomplete scenario: user types new venue name and submits"""
        api_client.force_authenticate(user=organizer_user)
        
        starts_at = timezone.now() + timedelta(days=7)
        
        # Simulate user typing new venue name and providing details
        payload = {
            'name': 'Workshop 2024',
            'venue_name': 'Innovation Hub',
            'venue_address': '789 Tech Blvd',
            'venue_city': 'Silicon Valley',
            'starts_at': starts_at.isoformat(),
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        
        # Verify new venue created with provided details
        venue = Venue.objects.get(name='Innovation Hub')
        assert venue.address == '789 Tech Blvd'
        assert venue.city == 'Silicon Valley'
