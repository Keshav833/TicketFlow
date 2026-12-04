"""
Tests for Organizer Event Creation - Reproduces and fixes 500 error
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
class TestOrganizerEventCreateFix:
    """Test suite for the 500 error fix"""

    def test_create_event_with_venue_name_reproduces_original_bug(self, api_client, organizer_user):
        """
        Reproduce the exact failing request that returned 500
        This should now return 201 after the fix
        """
        api_client.force_authenticate(user=organizer_user)
        
        payload = {
            "name": "T",
            "description": "d",
            "venue_name": "V",
            "venue_city": "C",
            "venue_address": "A",
            "starts_at": "2026-12-31T05:11:00Z",
            "ends_at": "2026-12-31T12:11:00Z"
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        print(f"\nStatus: {response.status_code}")
        print(f"Response: {response.data}")
        
        assert response.status_code == status.HTTP_201_CREATED
        assert 'id' in response.data or 'event' in response.data
        
        # Verify venue was created
        venue = Venue.objects.get(name='V')
        assert venue.city == 'C'
        assert venue.address == 'A'
        
        # Verify event was created with the venue
        event = Event.objects.get(name='T')
        assert event.venue == venue

    def test_create_event_with_venue_id_only(self, api_client, organizer_user, venue):
        """Test creating event with existing venue_id"""
        api_client.force_authenticate(user=organizer_user)
        
        payload = {
            "name": "Event with venue_id",
            "description": "Using existing venue",
            "venue_id": venue.id,
            "starts_at": "2026-12-31T05:11:00Z",
            "ends_at": "2026-12-31T12:11:00Z"
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        
        event = Event.objects.get(name='Event with venue_id')
        assert event.venue == venue

    def test_create_event_with_venue_name_only(self, api_client, organizer_user):
        """Test creating event with new venue_name (minimal fields)"""
        api_client.force_authenticate(user=organizer_user)
        
        payload = {
            "name": "Event with new venue",
            "description": "New venue created",
            "venue_name": "Brand New Venue",
            "starts_at": "2026-12-31T05:11:00Z",
            "ends_at": "2026-12-31T12:11:00Z"
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        
        # Verify venue created with defaults
        venue = Venue.objects.get(name='Brand New Venue')
        assert venue.address == 'Address not provided'
        assert venue.city == 'City not provided'
        
        event = Event.objects.get(name='Event with new venue')
        assert event.venue == venue

    def test_create_event_with_neither_venue_id_nor_name(self, api_client, organizer_user):
        """Test that missing both venue_id and venue_name returns 400"""
        api_client.force_authenticate(user=organizer_user)
        
        payload = {
            "name": "Event without venue",
            "description": "Should fail",
            "starts_at": "2026-12-31T05:11:00Z",
            "ends_at": "2026-12-31T12:11:00Z"
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'venue' in response.data.get('errors', {})

    def test_create_event_with_nonexistent_venue_id(self, api_client, organizer_user):
        """Test that nonexistent venue_id returns 400"""
        api_client.force_authenticate(user=organizer_user)
        
        payload = {
            "name": "Event with bad venue_id",
            "description": "Should fail",
            "venue_id": 99999,
            "starts_at": "2026-12-31T05:11:00Z",
            "ends_at": "2026-12-31T12:11:00Z"
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'venue_id' in response.data.get('errors', {})

    def test_create_event_with_end_before_start(self, api_client, organizer_user, venue):
        """Test that end time before start time returns 400"""
        api_client.force_authenticate(user=organizer_user)
        
        payload = {
            "name": "Event with invalid dates",
            "description": "Should fail",
            "venue_id": venue.id,
            "starts_at": "2026-12-31T12:00:00Z",
            "ends_at": "2026-12-31T10:00:00Z"  # Before start
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'ends_at' in response.data.get('errors', {})

    def test_create_event_reuses_existing_venue_by_name(self, api_client, organizer_user, venue):
        """Test that providing existing venue name reuses it instead of creating duplicate"""
        api_client.force_authenticate(user=organizer_user)
        
        initial_venue_count = Venue.objects.count()
        
        payload = {
            "name": "Event reusing venue",
            "description": "Should reuse existing venue",
            "venue_name": venue.name,  # Use existing venue's name
            "starts_at": "2026-12-31T05:11:00Z",
            "ends_at": "2026-12-31T12:11:00Z"
        }
        
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        
        # Verify no new venue was created
        assert Venue.objects.count() == initial_venue_count
        
        event = Event.objects.get(name='Event reusing venue')
        assert event.venue == venue
