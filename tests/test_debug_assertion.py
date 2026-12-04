"""
Debug test to capture the actual AssertionError traceback
"""

import pytest
import traceback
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
def test_debug_assertion_error(api_client, organizer_user):
    """Capture the full traceback of the AssertionError"""
    from events.views import OrganizerEventCreateView
    from events.serializers import EventCreateUpdateSerializer
    from django.test import RequestFactory
    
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
    
    # Try to trigger the error directly
    try:
        response = api_client.post('/api/organizer/events/create/', payload, format='json')
        print(f"\nStatus: {response.status_code}")
        print(f"Response: {response.data}")
    except Exception as e:
        print(f"\nException caught: {type(e).__name__}: {e}")
        print("\nFull traceback:")
        traceback.print_exc()
        raise
    
    # If we got a 500, let's also test the serializer directly
    if response.status_code == 500:
        print("\n=== Testing serializer directly ===")
        serializer = EventCreateUpdateSerializer(data=payload)
        print(f"Is valid: {serializer.is_valid()}")
        if serializer.is_valid():
            print(f"Validated data: {serializer.validated_data}")
            try:
                # Try to create
                serializer.save(organizer=organizer_user.organizer_profile)
                print("Save succeeded")
                print(f"Instance: {serializer.instance}")
                
                # This is where the error likely happens - accessing serializer.data
                print("\n=== Accessing serializer.data ===")
                data = serializer.data
                print(f"Serializer data: {data}")
            except Exception as e:
                print(f"Error during save or data access: {type(e).__name__}: {e}")
                traceback.print_exc()
                raise
