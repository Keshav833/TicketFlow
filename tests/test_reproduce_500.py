"""
Test to reproduce 500 error on organizer event creation with venue_name
"""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from events.models import Organizer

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


@pytest.mark.django_db
def test_create_event_with_venue_name_reproduces_500(api_client, organizer_user):
    """Reproduce the exact failing request"""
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
    
    # This should succeed with 201, but currently returns 500
    print(f"Status: {response.status_code}")
    print(f"Response: {response.data}")
    
    assert response.status_code == status.HTTP_201_CREATED
