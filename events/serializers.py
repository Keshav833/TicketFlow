"""
Serializers for event management, including organizer-specific operations.
"""

from rest_framework import serializers
from .models import (
    Event,
    EventSeat,
    EventSession,
    Organizer,
    OrganizerApplication,
    EventStaff,
    Seat,
    TicketTier,
    Venue,
    VenueSpace,
)
from django.contrib.auth import get_user_model

User = get_user_model()


class VenueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Venue
        fields = ['id', 'name', 'address', 'city']


class VenueSpaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = VenueSpace
        fields = ['id', 'venue', 'name', 'capacity', 'is_active']


class SeatSerializer(serializers.ModelSerializer):
    """Serializer for individual seats in a venue"""
    class Meta:
        model = Seat
        fields = ['id', 'venue', 'row', 'number']


class TicketTierSerializer(serializers.ModelSerializer):
    class Meta:
        model = TicketTier
        fields = ['id', 'name', 'price', 'event']


class EventSeatSerializer(serializers.ModelSerializer):
    seat_row = serializers.CharField(source='seat.row', read_only=True)
    seat_number = serializers.IntegerField(source='seat.number', read_only=True)
    ticket_tier_name = serializers.CharField(source='ticket_tier.name', read_only=True)
    price = serializers.DecimalField(
        source='ticket_tier.price',
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )
    availability_status = serializers.SerializerMethodField()

    class Meta:
        model = EventSeat
        fields = [
            'id', 'seat_row', 'seat_number', 'ticket_tier_name', 'price',
            'availability_status', 'event', 'ticket_tier'
        ]

    def get_availability_status(self, obj):
        if getattr(obj, "is_sold", False):
            return "sold"
        if getattr(obj, "has_active_hold", False):
            return "held"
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
    status = serializers.ChoiceField(
        choices=Event.Status.choices,
        read_only=True,
    )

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
    venue_id = serializers.IntegerField(read_only=True)
    venue_name = serializers.CharField(source='venue.name', read_only=True)
    venue_city = serializers.CharField(source='venue.city', read_only=True)
    organizer_name = serializers.CharField(source='organizer.organization_name', read_only=True)

    class Meta:
        model = Event
        fields = [
            'id',
            'name',
            'description',
            'venue_id',
            'venue_name',
            'venue_city',
            'organizer_name',
            'starts_at',
            'ends_at',
            'created_at',
        ]
        read_only_fields = fields


class EventSessionSerializer(serializers.ModelSerializer):
    space = VenueSpaceSerializer(read_only=True)

    class Meta:
        model = EventSession
        fields = [
            'id',
            'starts_at',
            'ends_at',
            'status',
            'seating_mode',
            'space',
        ]
        read_only_fields = fields


class EventPublicDetailSerializer(EventListSerializer):
    sessions = EventSessionSerializer(many=True, read_only=True)

    class Meta(EventListSerializer.Meta):
        fields = [*EventListSerializer.Meta.fields, 'sessions']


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
    username = serializers.CharField(source='user.username', read_only=True, allow_null=True)
    user_email = serializers.EmailField(source='user.email', read_only=True, allow_null=True)
    invited_by_username = serializers.CharField(source='invited_by.username', read_only=True, allow_null=True)

    class Meta:
        model = EventStaff
        fields = [
            'id',
            'user',
            'username',
            'email',
            'user_email',
            'role',
            'status',
            'invited_by',
            'invited_by_username',
            'expires_at',
            'accepted_at',
            'revoked_at',
            'created_at',
        ]
        read_only_fields = [
            'id', 'username', 'user_email', 'invited_by_username',
            'status', 'expires_at', 'accepted_at', 'revoked_at', 'created_at'
        ]


class EventStaffInviteSerializer(serializers.Serializer):
    """Serializer for inviting staff to an event"""
    email = serializers.EmailField()
    role = serializers.ChoiceField(
        choices=EventStaff.Role.choices,
        default=EventStaff.Role.GATE_STAFF
    )

    def validate_email(self, value):
        # Basic email validation beyond the EmailField
        if not value or '@' not in value:
            raise serializers.ValidationError("Invalid email address.")
        return value.lower()


class OrganizerApplicationSerializer(serializers.ModelSerializer):
    """Serializer for organizer applications"""
    username = serializers.CharField(source='user.username', read_only=True)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    reviewed_by_username = serializers.CharField(source='reviewed_by.username', read_only=True, allow_null=True)

    class Meta:
        model = OrganizerApplication
        fields = [
            'id',
            'user',
            'username',
            'user_email',
            'organization_name',
            'phone',
            'description',
            'status',
            'reviewed_by',
            'reviewed_by_username',
            'review_note',
            'reviewed_at',
            'created_at',
        ]
        read_only_fields = [
            'id', 'user', 'username', 'user_email', 'status',
            'reviewed_by', 'reviewed_by_username', 'review_note',
            'reviewed_at', 'created_at'
        ]


class OrganizerApplicationCreateSerializer(serializers.ModelSerializer):
    """Serializer for submitting a new organizer application"""

    class Meta:
        model = OrganizerApplication
        fields = [
            'organization_name',
            'phone',
            'description',
        ]

    def validate_organization_name(self, value):
        if not value or len(value.strip()) < 3:
            raise serializers.ValidationError("Organization name must be at least 3 characters.")
        return value


class OrganizerApplicationApproveSerializer(serializers.Serializer):
    """Serializer for approving an organizer application"""
    review_note = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Optional notes on the approval"
    )


class OrganizerApplicationRejectSerializer(serializers.Serializer):
    """Serializer for rejecting an organizer application"""
    review_note = serializers.CharField(
        required=True,
        help_text="Reason for rejection (shown to applicant)"
    )
