"""
Serializers for event management, including organizer-specific operations.
"""

from rest_framework import serializers
from .models import Event, Venue, EventSeat, TicketTier, Organizer, EventStaff
from django.contrib.auth import get_user_model

User = get_user_model()


class VenueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Venue
        fields = ['id', 'name', 'address', 'city']


class TicketTierSerializer(serializers.ModelSerializer):
    class Meta:
        model = TicketTier
        fields = ['id', 'name', 'price', 'event']


class EventSeatSerializer(serializers.ModelSerializer):
    seat_row = serializers.CharField(source='seat.row', read_only=True)
    seat_number = serializers.IntegerField(source='seat.number', read_only=True)
    ticket_tier_name = serializers.CharField(source='ticket_tier.name', read_only=True)
    availability_status = serializers.SerializerMethodField()

    class Meta:
        model = EventSeat
        fields = [
            'id', 'seat_row', 'seat_number', 'ticket_tier_name', 'price',
            'availability_status', 'event', 'ticket_tier'
        ]

    def get_availability_status(self, obj):
        # Simple implementation; in production would check bookings
        return 'available'


class OrganizerSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = Organizer
        fields = ['id', 'username', 'email', 'organization_name', 'bio', 'verified', 'created_at']
        read_only_fields = ['id', 'username', 'email', 'verified', 'created_at']


class EventDetailSerializer(serializers.ModelSerializer):
    """Full event details including relationship data - for organizers and admins"""
    venue = VenueSerializer(read_only=True)
    venue_id = serializers.IntegerField(write_only=True)
    organizer = OrganizerSerializer(read_only=True)
    organizer_name = serializers.CharField(source='organizer.organization_name', read_only=True)
    ticket_tiers = TicketTierSerializer(many=True, read_only=True)
    status = serializers.CharField(required=False)

    class Meta:
        model = Event
        fields = [
            'id',
            'name',
            'description',
            'venue',
            'venue_id',
            'organizer',
            'organizer_name',
            'starts_at',
            'ends_at',
            'status',
            'ticket_tiers',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'organizer', 'organizer_name', 'ticket_tiers', 'created_at', 'updated_at']


class EventListSerializer(serializers.ModelSerializer):
    """Simplified event listing - for customers and public browsing"""
    venue_name = serializers.CharField(source='venue.name', read_only=True)
    venue_city = serializers.CharField(source='venue.city', read_only=True)
    organizer_name = serializers.CharField(source='organizer.organization_name', read_only=True)

    class Meta:
        model = Event
        fields = [
            'id',
            'name',
            'description',
            'venue_name',
            'venue_city',
            'organizer_name',
            'starts_at',
            'ends_at',
            'created_at',
        ]
        read_only_fields = fields


class EventCreateUpdateSerializer(serializers.ModelSerializer):
    """For creating and updating events - organizer focused"""
    venue_id = serializers.IntegerField()

    class Meta:
        model = Event
        fields = [
            'name',
            'description',
            'venue_id',
            'starts_at',
            'ends_at',
        ]

    def validate_venue_id(self, value):
        try:
            Venue.objects.get(id=value)
        except Venue.DoesNotExist:
            raise serializers.ValidationError("Venue does not exist.")
        return value

    def validate(self, data):
        if data['ends_at'] <= data['starts_at']:
            raise serializers.ValidationError("Event end time must be after start time.")
        return data


class EventStaffSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    assigned_by_username = serializers.CharField(source='assigned_by.username', read_only=True, allow_null=True)

    class Meta:
        model = EventStaff
        fields = [
            'id',
            'user',
            'username',
            'email',
            'role',
            'assigned_by',
            'assigned_by_username',
            'created_at',
        ]
        read_only_fields = ['id', 'username', 'email', 'assigned_by_username', 'created_at']
