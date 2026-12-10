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
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.utils import timezone
from bookings.models import Booking, BookingItem, Hold, SessionSeat


User = get_user_model()


def event_seat_counts(event):
    """Compute sellable-seat inventory for an event across legacy and session-based seats."""
    cached = getattr(event, "_seat_counts", None)
    if cached is not None:
        return cached

    legacy = (
        EventSeat.objects.filter(event=event)
        .annotate(
            is_sold=Exists(
                BookingItem.objects.filter(
                    event_seat_id=OuterRef("pk"),
                    booking__status=Booking.Status.CONFIRMED,
                )
            ),
            has_active_hold=Exists(
                Hold.objects.filter(
                    event_seat_id=OuterRef("pk"),
                    status=Hold.Status.ACTIVE,
                    expires_at__gt=timezone.now(),
                )
            ),
        )
        .aggregate(
            total=Count("id"),
            sold=Count("id", filter=Q(is_sold=True)),
            held=Count("id", filter=Q(is_sold=False, has_active_hold=True)),
        )
    )
    session = SessionSeat.objects.filter(session__event=event).aggregate(
        total=Count("id"),
        sold=Count("id", filter=Q(status=SessionSeat.Status.SOLD)),
        held=Count("id", filter=Q(status=SessionSeat.Status.HELD)),
    )

    total = (legacy["total"] or 0) + (session["total"] or 0)
    sold = (legacy["sold"] or 0) + (session["sold"] or 0)
    held = (legacy["held"] or 0) + (session["held"] or 0)

    cached = {
        "total_seats": total,
        "available_seats": total - sold - held,
        "held_seats": held,
        "sold_seats": sold,
        "cancelled_seats": 0,
    }
    event._seat_counts = cached
    return cached


class VenueSerializer(serializers.ModelSerializer):
    seat_count = serializers.IntegerField(source='seats.count', read_only=True)
    space_count = serializers.IntegerField(source='spaces.count', read_only=True)

    class Meta:
        model = Venue
        fields = ['id', 'name', 'address', 'city', 'seat_count', 'space_count']


class VenueSpaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = VenueSpace
        fields = ['id', 'venue', 'name', 'capacity', 'is_active']


class SeatSerializer(serializers.ModelSerializer):
    """Serializer for individual seats in a venue"""
    class Meta:
        model = Seat
        fields = ['id', 'venue', 'space', 'row', 'number', 'category']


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
    organizer = OrganizerSerializer(read_only=True)
    organizer_name = serializers.CharField(source='organizer.organization_name', read_only=True)
    ticket_tiers = TicketTierSerializer(many=True, read_only=True)
    status = serializers.ChoiceField(
        choices=Event.Status.choices,
        read_only=True,
    )
    total_seats = serializers.SerializerMethodField()
    available_seats = serializers.SerializerMethodField()
    held_seats = serializers.SerializerMethodField()
    sold_seats = serializers.SerializerMethodField()
    cancelled_seats = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            'id',
            'name',
            'description',
            'venue',
            'organizer',
            'organizer_name',
            'starts_at',
            'ends_at',
            'status',
            'ticket_tiers',
            'total_seats',
            'available_seats',
            'held_seats',
            'sold_seats',
            'cancelled_seats',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'organizer', 'organizer_name', 'ticket_tiers', 'created_at', 'updated_at']

    def _seat_counts(self, obj):
        return event_seat_counts(obj)

    def get_total_seats(self, obj):
        return self._seat_counts(obj)["total_seats"]

    def get_available_seats(self, obj):
        return self._seat_counts(obj)["available_seats"]

    def get_held_seats(self, obj):
        return self._seat_counts(obj)["held_seats"]

    def get_sold_seats(self, obj):
        return self._seat_counts(obj)["sold_seats"]

    def get_cancelled_seats(self, obj):
        return self._seat_counts(obj)["cancelled_seats"]


class EventListSerializer(serializers.ModelSerializer):
    """Simplified event listing - for customers and public browsing"""
    venue_id = serializers.IntegerField(read_only=True)
    venue_name = serializers.CharField(source='venue.name', read_only=True)
    venue_city = serializers.CharField(source='venue.city', read_only=True)
    organizer_name = serializers.CharField(
        source='organizer.organization_name',
        read_only=True,
        allow_null=True,
    )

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


class NestedTicketTierInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.00"))
    seat_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
    )

    def validate_name(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Ticket tier name cannot be blank.")
        return cleaned


class NestedSessionInputSerializer(serializers.Serializer):
    space_id = serializers.IntegerField(min_value=1)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    seating_mode = serializers.ChoiceField(
        choices=EventSession.SeatingMode.choices,
        default=EventSession.SeatingMode.RESERVED,
    )
    ticket_tiers = NestedTicketTierInputSerializer(many=True, allow_empty=False)

    def validate(self, data):
        if data["ends_at"] <= data["starts_at"]:
            raise serializers.ValidationError({
                "ends_at": "Session end time must be after session start time."
            })
        if data["seating_mode"] != EventSession.SeatingMode.RESERVED:
            raise serializers.ValidationError({
                "seating_mode": "General admission is not supported yet. Please use reserved seating."
            })
        return data


class EventCreateUpdateSerializer(serializers.ModelSerializer):
    """For creating and updating events with nested sessions, ticket tiers, and reserved seats."""

    sessions = NestedSessionInputSerializer(many=True, required=False, write_only=True)
    starts_at = serializers.DateTimeField(required=False)
    ends_at = serializers.DateTimeField(required=False)
    status = serializers.ChoiceField(
        choices=[Event.Status.DRAFT, Event.Status.PUBLISHED],
        required=False,
        default=Event.Status.DRAFT,
    )

    class Meta:
        model = Event
        fields = [
            'name',
            'description',
            'starts_at',
            'ends_at',
            'status',
            'sessions',
        ]

    def to_internal_value(self, data):
        """Extract venue fields before validation"""
        data = dict(data)
        self._venue_id = data.pop('venue_id', None)
        self._venue_name = data.pop('venue_name', None)
        self._venue_address = data.pop('venue_address', '')
        self._venue_city = data.pop('venue_city', '')

        return super().to_internal_value(data)

    def validate(self, data):
        is_create = self.instance is None

        # Ensure either venue_id or venue_name is provided on create
        if is_create and not self._venue_id and not self._venue_name:
            raise serializers.ValidationError({
                'venue': 'Either venue_id or venue_name must be provided.'
            })

        venue = None
        if self._venue_id:
            try:
                venue = Venue.objects.get(id=self._venue_id)
            except Venue.DoesNotExist:
                raise serializers.ValidationError({
                    'venue_id': 'Venue does not exist.'
                })

        # Validate event dates
        ends_at = data.get('ends_at', getattr(self.instance, 'ends_at', None))
        starts_at = data.get('starts_at', getattr(self.instance, 'starts_at', None))
        if ends_at and starts_at and ends_at <= starts_at:
            raise serializers.ValidationError({
                'ends_at': 'Event end time must be after start time.'
            })

        sessions = data.get('sessions')
        if is_create:
            if not sessions:
                raise serializers.ValidationError({
                    'sessions': 'At least one session with reserved seats is required.'
                })
            if not starts_at:
                starts_at = min(s['starts_at'] for s in sessions)
                data['starts_at'] = starts_at
            if not ends_at:
                ends_at = max(s['ends_at'] for s in sessions)
                data['ends_at'] = ends_at
            if ends_at <= starts_at:
                raise serializers.ValidationError({
                    'ends_at': 'Event end time must be after start time.'
                })
            if venue is None:
                raise serializers.ValidationError({
                    'venue_id': 'Please select an existing venue with configured spaces and seats.'
                })
            self._validate_sessions(sessions, venue, starts_at, ends_at)

        return data

    def _validate_sessions(self, sessions, venue, event_starts_at, event_ends_at):
        """Validate all sessions, spaces, overlaps, ticket tiers, and physical seats."""
        space_ids = {s['space_id'] for s in sessions}
        spaces_by_id = {
            sp.id: sp
            for sp in VenueSpace.objects.filter(id__in=space_ids, venue=venue)
        }

        # Track in-payload sessions per space to detect overlaps within the same request
        payload_intervals_by_space = {}

        for idx, session_data in enumerate(sessions):
            space_id = session_data['space_id']
            space = spaces_by_id.get(space_id)
            if not space:
                raise serializers.ValidationError({
                    'sessions': f'Session {idx + 1}: Venue space {space_id} does not belong to the selected venue.'
                })
            if not space.is_active:
                raise serializers.ValidationError({
                    'sessions': f'Session {idx + 1}: Venue space "{space.name}" is not active.'
                })

            s_start = session_data['starts_at']
            s_end = session_data['ends_at']

            if event_starts_at and s_start < event_starts_at:
                raise serializers.ValidationError({
                    'sessions': f'Session {idx + 1}: Session start time cannot be before event start time.'
                })
            if event_ends_at and s_end > event_ends_at:
                raise serializers.ValidationError({
                    'sessions': f'Session {idx + 1}: Session end time cannot be after event end time.'
                })

            # Check overlap with other sessions in the same payload
            for prev_start, prev_end in payload_intervals_by_space.get(space_id, []):
                if prev_start < s_end and prev_end > s_start:
                    raise serializers.ValidationError({
                        'sessions': f'Session {idx + 1}: Overlaps with another session in space "{space.name}".'
                    })
            payload_intervals_by_space.setdefault(space_id, []).append((s_start, s_end))

            # Check overlap with existing non-cancelled sessions in DB
            if EventSession.objects.filter(
                space_id=space_id,
                starts_at__lt=s_end,
                ends_at__gt=s_start,
            ).exclude(status=EventSession.Status.CANCELLED).exists():
                raise serializers.ValidationError({
                    'sessions': f'Session {idx + 1}: Space "{space.name}" already has an overlapping session.'
                })

            # Verify space has physical seats configured
            space_seat_ids = set(
                Seat.objects.filter(space_id=space_id, venue=venue).values_list('id', flat=True)
            )
            if not space_seat_ids:
                raise serializers.ValidationError({
                    'sessions': f'Session {idx + 1}: Venue space "{space.name}" has no physical seats configured. Please configure a seat layout first.'
                })

            # Validate ticket tiers and seat_ids within this session
            seen_seat_ids = set()
            for tier_idx, tier_data in enumerate(session_data['ticket_tiers']):
                tier_seat_ids = tier_data['seat_ids']
                if len(tier_seat_ids) != len(set(tier_seat_ids)):
                    raise serializers.ValidationError({
                        'sessions': f'Session {idx + 1}, Tier "{tier_data["name"]}": Duplicate seat IDs in tier.'
                    })

                for seat_id in tier_seat_ids:
                    if seat_id not in space_seat_ids:
                        raise serializers.ValidationError({
                            'sessions': f'Session {idx + 1}, Tier "{tier_data["name"]}": Seat ID {seat_id} does not exist in space "{space.name}".'
                        })
                    if seat_id in seen_seat_ids:
                        raise serializers.ValidationError({
                            'sessions': f'Session {idx + 1}: Seat ID {seat_id} is assigned to multiple tiers.'
                        })
                    seen_seat_ids.add(seat_id)

            if not seen_seat_ids:
                raise serializers.ValidationError({
                    'sessions': f'Session {idx + 1}: At least one seat must be allocated.'
                })

    def create(self, validated_data):
        """Atomically create event, sessions, ticket tiers, and SessionSeat inventory."""
        sessions_data = validated_data.pop('sessions', [])
        venue = Venue.objects.get(id=self._venue_id)
        validated_data['venue'] = venue

        with transaction.atomic():
            event = super().create(validated_data)

            tier_cache = {}
            for session_data in sessions_data:
                try:
                    event_session = EventSession.objects.create(
                        event=event,
                        space_id=session_data['space_id'],
                        starts_at=session_data['starts_at'],
                        ends_at=session_data['ends_at'],
                        seating_mode=EventSession.SeatingMode.RESERVED,
                        status=EventSession.Status.SCHEDULED,
                    )
                except DjangoValidationError as exc:
                    raise serializers.ValidationError(exc.message_dict or exc.messages) from exc

                session_seats_to_create = []
                for tier_data in session_data['ticket_tiers']:
                    tier_key = (tier_data['name'], tier_data['price'])
                    ticket_tier = tier_cache.get(tier_key)
                    if ticket_tier is None:
                        ticket_tier = TicketTier.objects.create(
                            event=event,
                            name=tier_data['name'],
                            price=tier_data['price'],
                        )
                        tier_cache[tier_key] = ticket_tier

                    for seat_id in tier_data['seat_ids']:
                        session_seats_to_create.append(
                            SessionSeat(
                                session=event_session,
                                seat_id=seat_id,
                                tier=ticket_tier,
                                status=SessionSeat.Status.AVAILABLE,
                                price=tier_data['price'],
                            )
                        )

                SessionSeat.objects.bulk_create(session_seats_to_create)

        return event

    def update(self, instance, validated_data):
        validated_data.pop('sessions', None)
        if self._venue_id:
            venue = Venue.objects.get(id=self._venue_id)
            validated_data['venue'] = venue
        elif self._venue_name:
            venue, _ = Venue.objects.get_or_create(
                name=self._venue_name,
                defaults={
                    'address': self._venue_address or 'Address not provided',
                    'city': self._venue_city or 'City not provided',
                }
            )
            validated_data['venue'] = venue

        return super().update(instance, validated_data)


class OrganizerApplicationSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    reviewed_by_username = serializers.CharField(source='reviewed_by.username', read_only=True, allow_null=True)

    class Meta:
        model = OrganizerApplication
        fields = [
            'id',
            'user',
            'username',
            'email',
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
            'id',
            'user',
            'username',
            'email',
            'status',
            'reviewed_by',
            'reviewed_by_username',
            'review_note',
            'reviewed_at',
            'created_at',
        ]


class OrganizerApplicationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrganizerApplication
        fields = ['organization_name', 'phone', 'description']


class OrganizerApplicationApproveSerializer(serializers.Serializer):
    review_note = serializers.CharField(required=False, allow_blank=True, default='')


class OrganizerApplicationRejectSerializer(serializers.Serializer):
    review_note = serializers.CharField(required=True, allow_blank=False)


class EventStaffSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True, allow_null=True)
    event_name = serializers.CharField(source='event.name', read_only=True)

    class Meta:
        model = EventStaff
        fields = [
            'id',
            'event',
            'event_name',
            'user',
            'username',
            'email',
            'role',
            'status',
            'expires_at',
            'accepted_at',
            'revoked_at',
            'created_at',
        ]
        read_only_fields = [
            'id',
            'event',
            'event_name',
            'user',
            'username',
            'status',
            'expires_at',
            'accepted_at',
            'revoked_at',
            'created_at',
        ]


class EventStaffInviteSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(
        choices=EventStaff.Role.choices,
        default=EventStaff.Role.GATE_STAFF,
    )