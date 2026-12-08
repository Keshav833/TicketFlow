from django_filters.rest_framework import DjangoFilterBackend
from django.conf import settings
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import Exists, OuterRef, Prefetch
from django.db.models.deletion import ProtectedError
from rest_framework import filters, viewsets, status
from rest_framework.views import APIView
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from django.utils import timezone
from .models import (
    Event,
    EventSeat,
    EventSession,
    Seat,
    Venue,
    VenueSpace,
    Organizer,
    EventStaff,
    OrganizerApplication,
)
from rest_framework import generics
from .filters import BoundedEventSearchFilter, EventFilter
from bookings.models import Booking, BookingItem, Hold, SessionSeat
from drf_spectacular.utils import extend_schema
import hashlib
import secrets
from datetime import timedelta

from .serializers import (
    EventSeatSerializer,
    EventListSerializer,
    EventPublicDetailSerializer,
    EventSessionSerializer,
    SeatSerializer,
    VenueSerializer,
    VenueSpaceSerializer,
    EventDetailSerializer,
    EventCreateUpdateSerializer,
    OrganizerSerializer,
    EventStaffSerializer,
    EventStaffInviteSerializer,
    OrganizerApplicationSerializer,
    OrganizerApplicationCreateSerializer,
    OrganizerApplicationApproveSerializer,
    OrganizerApplicationRejectSerializer,
)
from .cache import (
    CACHE_MISS,
    event_listing_cache_key,
    get_cached_response,
    seat_availability_cache_key,
    set_cached_response,
)
from core.permissions import (
    IsOrganizerRole,
    IsEventOrganizer,
    IsAdminRole,
    IsEventOrganizerOrAdmin,
    IsCustomer,
)
from core.models import AuditLog
from django.contrib.auth import get_user_model

User = get_user_model()

# ReadOnlyModelViewSet automatically provides the list and retrieve actions.
#  It does not provide create, update, or delete actions.
class EventViewSet(viewsets.ReadOnlyModelViewSet):
    # select_related("venue") fetches the related venue in the same SQL query using a join
    # Since our serializer reads venue.name, this helps avoid an extra database query for every event.
    serializer_class = EventListSerializer
    permission_classes = [AllowAny]
    throttle_scope = "event_browsing"

    def get_queryset(self):
        queryset = Event.objects.filter(
            status=Event.Status.PUBLISHED,
        ).select_related("venue", "organizer")
        if self.action == "retrieve":
            queryset = queryset.prefetch_related(
                Prefetch(
                    "sessions",
                    queryset=EventSession.objects.select_related("space"),
                )
            )
        return queryset

    def get_serializer_class(self):
        if self.action == "retrieve":
            return EventPublicDetailSerializer
        return self.serializer_class

    filter_backends = [
        DjangoFilterBackend,
        BoundedEventSearchFilter,
        filters.OrderingFilter,
    ]


    # filterset_fields enables filtering by venue ID
    filterset_class = EventFilter

    # enables text search across event names, descriptions, and venue names.
    search_fields = [
        "name",
        "description",
        "venue__name",
    ]

    # explicitly limits which fields clients can use to sort results.
    ordering_fields = [
        "name",
        "starts_at",
        "created_at",
    ]

    ordering = ["starts_at"]

    def list(self, request, *args, **kwargs):
        key, version_key, version = event_listing_cache_key(request)
        cached_data = get_cached_response(key)
        if cached_data is not CACHE_MISS:
            return Response(cached_data)

        response = super().list(request, *args, **kwargs)
        if response.status_code == 200:
            set_cached_response(
                key,
                version_key,
                version,
                response.data,
                settings.EVENT_LIST_CACHE_TTL,
            )
        return response

    def retrieve(self, request, *args, **kwargs):
        key, version_key, version = event_listing_cache_key(request)
        event_id = kwargs.get(self.lookup_field, kwargs.get("pk"))
        detail_key = f"ticketflow:event-detail:{event_id}:{key}"
        cached_data = get_cached_response(detail_key)
        if cached_data is not CACHE_MISS:
            return Response(cached_data)

        response = super().retrieve(request, *args, **kwargs)
        if response.status_code == 200:
            set_cached_response(
                detail_key,
                version_key,
                version,
                response.data,
                settings.EVENT_LIST_CACHE_TTL,
            )
        return response


class VenueViewSet(viewsets.ModelViewSet):
    queryset = Venue.objects.all().order_by("id")
    serializer_class = VenueSerializer
    throttle_scope = "event_browsing"

    def get_permissions(self):
        if self.action in {"list", "retrieve", "seats"}:
            return [AllowAny()]
        return [IsAdminRole()]

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as exc:
            raise ValidationError(
                {"detail": "This venue is referenced by existing spaces or events."}
            ) from exc

    @action(detail=True, methods=["get"])
    def seats(self, request, pk=None):
        venue = self.get_object()

        seats = Seat.objects.filter(
            venue=venue
        ).order_by("row", "number")

        space_id = self.request.query_params.get("space")
        if space_id:
            seats = seats.filter(space_id=space_id)
            serializer = SeatSerializer(seats, many=True)
            return Response(serializer.data)

        page = self.paginate_queryset(seats)

        if page is not None:
            serializer = SeatSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = SeatSerializer(seats, many=True)
        return Response(serializer.data)


class VenueSpaceViewSet(viewsets.ModelViewSet):
    serializer_class = VenueSpaceSerializer
    throttle_scope = "event_browsing"

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as exc:
            raise ValidationError(
                {"detail": "This space is referenced by seats or sessions."}
            ) from exc

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [IsOrganizerRole()]
        return [IsAdminRole()]

    def get_queryset(self):
        queryset = VenueSpace.objects.select_related("venue")
        if self.request.user.role != User.Role.ADMIN:
            queryset = queryset.filter(is_active=True)

        venue_id = self.request.query_params.get("venue")
        if venue_id:
            queryset = queryset.filter(venue_id=venue_id)
        return queryset.order_by("venue_id", "name")


class EventSessionListView(generics.ListAPIView):
    serializer_class = EventSessionSerializer
    permission_classes = [AllowAny]
    throttle_scope = "event_browsing"
    pagination_class = None

    def get_queryset(self):
        event_id = self.kwargs["event_id"]
        if not Event.objects.filter(
            pk=event_id,
            status=Event.Status.PUBLISHED,
        ).exists():
            raise NotFound("Event not found.")

        return EventSession.objects.filter(
            event_id=event_id,
        ).select_related("space").order_by("starts_at", "id")


# This code creates a read-only list endpoint (like a public API URL) 
# that displays all the available seats and ticket prices for one specific event.
@extend_schema(
    responses={200: EventSeatSerializer(many=True)},
    description="List seats and their availability for a specific event.",
    tags=["Events"],
)
class EventSeatListView(generics.ListAPIView):
    serializer_class = EventSeatSerializer
    permission_classes = [AllowAny]
    throttle_scope = "seat_availability"

    def list(self, request, *args, **kwargs):
        key, version_key, version = seat_availability_cache_key(
            self.kwargs["event_id"],
            request,
        )
        cached_data = get_cached_response(key)
        if cached_data is not CACHE_MISS:
            return Response(cached_data)

        response = super().list(request, *args, **kwargs)
        if response.status_code == 200:
            # Fallback to SessionSeat inventory for session-based events
            results = response.data.get("results", response.data) if isinstance(response.data, dict) else response.data
            session_id = request.query_params.get("session_id")
            if session_id or not results:
                event_id = self.kwargs["event_id"]
                ss_qs = SessionSeat.objects.filter(
                    session__event_id=event_id,
                    session__event__status=Event.Status.PUBLISHED,
                ).exclude(
                    session__status=EventSession.Status.CANCELLED,
                ).select_related("session", "seat", "tier").order_by("seat__row", "seat__number")

                if session_id:
                    ss_qs = ss_qs.filter(session_id=session_id)
                else:
                    first_session_id = (
                        EventSession.objects.filter(
                            event_id=event_id,
                            event__status=Event.Status.PUBLISHED,
                        )
                        .exclude(status=EventSession.Status.CANCELLED)
                        .order_by("starts_at", "id")
                        .values_list("id", flat=True)
                        .first()
                    )
                    if first_session_id:
                        ss_qs = ss_qs.filter(session_id=first_session_id)
                    else:
                        ss_qs = ss_qs.none()

                if ss_qs.exists():
                    page = self.paginate_queryset(ss_qs)
                    items = page if page is not None else ss_qs
                    serialized = [
                        {
                            "id": ss.id,
                            "seat_row": ss.seat.row,
                            "seat_number": ss.seat.number,
                            "ticket_tier_name": ss.tier.name,
                            "category": ss.seat.category,
                            "price": str(ss.price if ss.price is not None else ss.tier.price),
                            "availability_status": ss.status,
                            "event": event_id,
                            "ticket_tier": ss.tier_id,
                            "session_id": ss.session_id,
                        }
                        for ss in items
                    ]
                    if page is not None:
                        response = self.get_paginated_response(serialized)
                    else:
                        response = Response(serialized)

            set_cached_response(
                key,
                version_key,
                version,
                response.data,
                settings.SEAT_AVAILABILITY_CACHE_TTL,
            )
        return response

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return EventSeat.objects.none()

        event_id = self.kwargs["event_id"]

        queryset = EventSeat.objects.filter(
            event_id=event_id,
            event__status=Event.Status.PUBLISHED,
        ).select_related(
            "event",
            "seat",
            "ticket_tier",
        ).annotate(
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
        ).order_by(
            "seat__row",
            "seat__number",
        )

        if not Event.objects.filter(
            pk=event_id,
            status=Event.Status.PUBLISHED,
        ).exists():
            raise NotFound("Event not found.")

        return queryset



# ============================================================================
# ORGANIZER EVENT MANAGEMENT ENDPOINTS
# ============================================================================


@extend_schema(
    request=EventCreateUpdateSerializer,
    responses={201: EventDetailSerializer},
    description="Create a new event. Requires ORGANIZER role.",
    tags=["Organizer Events"],
)
class OrganizerEventCreateView(generics.CreateAPIView):
    """Create a new event as an organizer"""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = EventCreateUpdateSerializer
    throttle_scope = "event_create"

    def get_serializer_class(self):
        """Use EventDetailSerializer for responses"""
        if self.request.method == 'GET' or getattr(self, 'swagger_fake_view', False):
            return EventDetailSerializer
        return EventCreateUpdateSerializer

    def create(self, request, *args, **kwargs):
        """Override to use EventDetailSerializer for the response"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        
        # Use EventDetailSerializer for response
        instance = serializer.instance
        response_serializer = EventDetailSerializer(instance, context={'request': request})
        headers = self.get_success_headers(response_serializer.data)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    def perform_create(self, serializer):
        # Check if user has organizer profile
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create events.")

        # Serializer handles venue creation/lookup in its create() method
        event = serializer.save(organizer=organizer)

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.EVENT_CREATED,
            actor=self.request.user,
            target_type='event',
            target_id=event.id,
            metadata={
                'event_name': event.name,
                'venue_name': event.venue.name,
            },
            ip_address=self._get_client_ip(),
        )

    def _get_client_ip(self):
        """Extract client IP from request"""
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return self.request.META.get('REMOTE_ADDR')


def _get_owned_venue(user, venue_id):
    venue = get_object_or_404(Venue, pk=venue_id)
    if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
        return venue
    try:
        organizer = user.organizer_profile
    except Organizer.DoesNotExist:
        raise PermissionDenied("You must have an organizer profile to manage venues.")
    if venue.organizer_id != organizer.id:
        raise PermissionDenied("You do not have permission to manage this venue.")
    return venue


class OrganizerVenueCreateView(generics.ListCreateAPIView):
    """List organizer's own venues or create a new venue owned by the organizer."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
            return Venue.objects.all().order_by("id")
        try:
            organizer = user.organizer_profile
        except Organizer.DoesNotExist:
            return Venue.objects.none()
        return Venue.objects.filter(organizer=organizer).order_by("id")

    def perform_create(self, serializer):
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create venues.")
        serializer.save(organizer=organizer)


class OrganizerVenueUpdateView(generics.UpdateAPIView):
    """Allow organizers to update their own venue details."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer
    queryset = Venue.objects.all()
    lookup_url_kwarg = 'venue_id'

    def get_object(self):
        return _get_owned_venue(self.request.user, self.kwargs[self.lookup_url_kwarg])


class OrganizerVenueSpaceCreateView(APIView):
    """Allow organizers to add a space to their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id):
        venue = _get_owned_venue(request.user, venue_id)
        data = dict(request.data)
        data['venue'] = venue.id
        serializer = VenueSpaceSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        space = serializer.save()
        return Response(VenueSpaceSerializer(space).data, status=status.HTTP_201_CREATED)


class OrganizerVenueSpaceUpdateView(APIView):
    """Allow organizers to update a space on their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)
        serializer = VenueSpaceSerializer(space, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class OrganizerSpaceGenerateSeatsView(APIView):
    """Automatically generate physical Seat records for a reserved-seating VenueSpace."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        try:
            rows = int(request.data.get('rows', 0))
            seats_per_row = int(request.data.get('seats_per_row', 0))
            start_number = int(request.data.get('start_number', 1))
        except (TypeError, ValueError):
            raise ValidationError({'detail': 'rows, seats_per_row, and start_number must be integers.'})

        start_row = str(request.data.get('start_row', 'A')).strip().upper() or 'A'
        raw_category = request.data.get('category')
        category = str(raw_category).strip() if raw_category is not None else ''
        if not category:
            category = 'Standard'
        if rows < 1 or rows > 50:
            raise ValidationError({'rows': 'Rows must be between 1 and 50.'})
        if seats_per_row < 1 or seats_per_row > 100:
            raise ValidationError({'seats_per_row': 'Seats per row must be between 1 and 100.'})
        if start_number < 1:
            raise ValidationError({'start_number': 'Starting seat number must be at least 1.'})
        if len(start_row) != 1 or not ('A' <= start_row <= 'Z'):
            raise ValidationError({'start_row': 'Starting row must be a single letter A-Z.'})

        total_requested = rows * seats_per_row
        existing_space_count = space.seats.count()
        if existing_space_count + total_requested > space.capacity:
            raise ValidationError({
                'detail': f'Generating {total_requested} seats would exceed space capacity ({space.capacity}). Current seats: {existing_space_count}.'
            })

        existing_venue_seats = set(
            Seat.objects.filter(venue=venue).values_list('row', 'number')
        )

        seats_to_create = []
        base_ord = ord(start_row)
        for r in range(rows):
            row_idx = base_ord - ord('A') + r
            if row_idx < 26:
                row_label = chr(ord('A') + row_idx)
            else:
                first = chr(ord('A') + (row_idx // 26) - 1)
                second = chr(ord('A') + (row_idx % 26))
                row_label = f'{first}{second}'

            for s in range(seats_per_row):
                seat_num = start_number + s
                if (row_label, seat_num) not in existing_venue_seats:
                    seats_to_create.append(
                        Seat(
                            venue=venue,
                            space=space,
                            row=row_label,
                            number=seat_num,
                            category=category,
                        )
                    )
                    existing_venue_seats.add((row_label, seat_num))

        with transaction.atomic():
            Seat.objects.bulk_create(seats_to_create)

        return Response(
            {
                'created_count': len(seats_to_create),
                'total_space_seats': space.seats.count(),
            },
            status=status.HTTP_201_CREATED,
        )


class OrganizerSpaceBulkAssignCategoryView(APIView):
    """Assign a permanent venue-level category to selected physical seats in a space."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        seat_ids = request.data.get('seat_ids')
        category = str(request.data.get('category', '')).strip()
        if not isinstance(seat_ids, list) or not seat_ids:
            raise ValidationError({'seat_ids': 'Provide a non-empty list of seat IDs.'})
        if not category:
            raise ValidationError({'category': 'Category name cannot be blank.'})

        updated = Seat.objects.filter(id__in=seat_ids, space=space).update(category=category)
        return Response({'updated_count': updated, 'category': category}, status=status.HTTP_200_OK)


class OrganizerVenueSpaceAvailabilityView(APIView):
    """Check availability of all active spaces in a venue for a given [starts_at, ends_at) interval."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def get(self, request):
        venue_id = request.query_params.get('venue_id')
        starts_at_raw = request.query_params.get('starts_at')
        ends_at_raw = request.query_params.get('ends_at')

        if not venue_id or not starts_at_raw or not ends_at_raw:
            raise ValidationError({'detail': 'venue_id, starts_at, and ends_at are required.'})

        from django.utils.dateparse import parse_datetime
        starts_at = parse_datetime(starts_at_raw)
        ends_at = parse_datetime(ends_at_raw)
        if not starts_at or not ends_at:
            raise ValidationError({'detail': 'Invalid ISO datetime format for starts_at or ends_at.'})
        if timezone.is_naive(starts_at):
            starts_at = timezone.make_aware(starts_at)
        if timezone.is_naive(ends_at):
            ends_at = timezone.make_aware(ends_at)
        if ends_at <= starts_at:
            raise ValidationError({'ends_at': 'ends_at must be after starts_at.'})

        spaces = VenueSpace.objects.filter(venue_id=venue_id, is_active=True).order_by('name')
        conflicting_sessions = (
            EventSession.objects.filter(
                space__venue_id=venue_id,
                starts_at__lt=ends_at,
                ends_at__gt=starts_at,
            )
            .exclude(status=EventSession.Status.CANCELLED)
            .exclude(event__status=Event.Status.CANCELLED)
            .select_related('event')
        )

        conflicts_by_space = {}
        for sess in conflicting_sessions:
            conflicts_by_space.setdefault(sess.space_id, []).append({
                'session_id': sess.id,
                'event_id': sess.event_id,
                'event_name': sess.event.name,
                'starts_at': sess.starts_at.isoformat(),
                'ends_at': sess.ends_at.isoformat(),
                'status': sess.status,
            })

        result = []
        for sp in spaces:
            sp_conflicts = conflicts_by_space.get(sp.id, [])
            result.append({
                'id': sp.id,
                'name': sp.name,
                'capacity': sp.capacity,
                'is_available': len(sp_conflicts) == 0,
                'conflicts': sp_conflicts,
            })

        return Response(result, status=status.HTTP_200_OK)


@extend_schema(
    request=EventCreateUpdateSerializer,
    responses={200: EventDetailSerializer},
    description="Update an event. Only event organizer or admin can update.",
    tags=["Organizer Events"],
)
class OrganizerEventUpdateView(generics.UpdateAPIView):
    """Update an event as its organizer"""
    permission_classes = [IsAuthenticated, IsEventOrganizer]
    serializer_class = EventCreateUpdateSerializer
    queryset = Event.objects.all()
    throttle_scope = "event_update"
    lookup_field = 'id'
    lookup_url_kwarg = 'event_id'

    def perform_update(self, serializer):
        event = self.get_object()
        
        # Serializer handles venue update/lookup in its update() method
        updated_event = serializer.save()

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.EVENT_UPDATED,
            actor=self.request.user,
            target_type='event',
            target_id=event.id,
            metadata={
                'event_name': event.name,
                'changes': list(serializer.validated_data.keys()),
            },
            ip_address=self._get_client_ip(),
        )

    def _get_client_ip(self):
        """Extract client IP from request"""
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return self.request.META.get('REMOTE_ADDR')


def _get_owned_venue(user, venue_id):
    venue = get_object_or_404(Venue, pk=venue_id)
    if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
        return venue
    try:
        organizer = user.organizer_profile
    except Organizer.DoesNotExist:
        raise PermissionDenied("You must have an organizer profile to manage venues.")
    if venue.organizer_id != organizer.id:
        raise PermissionDenied("You do not have permission to manage this venue.")
    return venue


class OrganizerVenueCreateView(generics.ListCreateAPIView):
    """List organizer's own venues or create a new venue owned by the organizer."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
            return Venue.objects.all().order_by("id")
        try:
            organizer = user.organizer_profile
        except Organizer.DoesNotExist:
            return Venue.objects.none()
        return Venue.objects.filter(organizer=organizer).order_by("id")

    def perform_create(self, serializer):
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create venues.")
        serializer.save(organizer=organizer)


class OrganizerVenueUpdateView(generics.UpdateAPIView):
    """Allow organizers to update their own venue details."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer
    queryset = Venue.objects.all()
    lookup_url_kwarg = 'venue_id'

    def get_object(self):
        return _get_owned_venue(self.request.user, self.kwargs[self.lookup_url_kwarg])


class OrganizerVenueSpaceCreateView(APIView):
    """Allow organizers to add a space to their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id):
        venue = _get_owned_venue(request.user, venue_id)
        data = dict(request.data)
        data['venue'] = venue.id
        serializer = VenueSpaceSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        space = serializer.save()
        return Response(VenueSpaceSerializer(space).data, status=status.HTTP_201_CREATED)


class OrganizerVenueSpaceUpdateView(APIView):
    """Allow organizers to update a space on their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)
        serializer = VenueSpaceSerializer(space, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class OrganizerSpaceGenerateSeatsView(APIView):
    """Automatically generate physical Seat records for a reserved-seating VenueSpace."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        try:
            rows = int(request.data.get('rows', 0))
            seats_per_row = int(request.data.get('seats_per_row', 0))
            start_number = int(request.data.get('start_number', 1))
        except (TypeError, ValueError):
            raise ValidationError({'detail': 'rows, seats_per_row, and start_number must be integers.'})

        start_row = str(request.data.get('start_row', 'A')).strip().upper() or 'A'
        raw_category = request.data.get('category')
        category = str(raw_category).strip() if raw_category is not None else ''
        if not category:
            category = 'Standard'
        if rows < 1 or rows > 50:
            raise ValidationError({'rows': 'Rows must be between 1 and 50.'})
        if seats_per_row < 1 or seats_per_row > 100:
            raise ValidationError({'seats_per_row': 'Seats per row must be between 1 and 100.'})
        if start_number < 1:
            raise ValidationError({'start_number': 'Starting seat number must be at least 1.'})
        if len(start_row) != 1 or not ('A' <= start_row <= 'Z'):
            raise ValidationError({'start_row': 'Starting row must be a single letter A-Z.'})

        total_requested = rows * seats_per_row
        existing_space_count = space.seats.count()
        if existing_space_count + total_requested > space.capacity:
            raise ValidationError({
                'detail': f'Generating {total_requested} seats would exceed space capacity ({space.capacity}). Current seats: {existing_space_count}.'
            })

        existing_venue_seats = set(
            Seat.objects.filter(venue=venue).values_list('row', 'number')
        )

        seats_to_create = []
        base_ord = ord(start_row)
        for r in range(rows):
            row_idx = base_ord - ord('A') + r
            if row_idx < 26:
                row_label = chr(ord('A') + row_idx)
            else:
                first = chr(ord('A') + (row_idx // 26) - 1)
                second = chr(ord('A') + (row_idx % 26))
                row_label = f'{first}{second}'

            for s in range(seats_per_row):
                seat_num = start_number + s
                if (row_label, seat_num) not in existing_venue_seats:
                    seats_to_create.append(
                        Seat(
                            venue=venue,
                            space=space,
                            row=row_label,
                            number=seat_num,
                            category=category,
                        )
                    )
                    existing_venue_seats.add((row_label, seat_num))

        with transaction.atomic():
            Seat.objects.bulk_create(seats_to_create)

        return Response(
            {
                'created_count': len(seats_to_create),
                'total_space_seats': space.seats.count(),
            },
            status=status.HTTP_201_CREATED,
        )


class OrganizerSpaceBulkAssignCategoryView(APIView):
    """Assign a permanent venue-level category to selected physical seats in a space."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        seat_ids = request.data.get('seat_ids')
        category = str(request.data.get('category', '')).strip()
        if not isinstance(seat_ids, list) or not seat_ids:
            raise ValidationError({'seat_ids': 'Provide a non-empty list of seat IDs.'})
        if not category:
            raise ValidationError({'category': 'Category name cannot be blank.'})

        updated = Seat.objects.filter(id__in=seat_ids, space=space).update(category=category)
        return Response({'updated_count': updated, 'category': category}, status=status.HTTP_200_OK)


class OrganizerVenueSpaceAvailabilityView(APIView):
    """Check availability of all active spaces in a venue for a given [starts_at, ends_at) interval."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def get(self, request):
        venue_id = request.query_params.get('venue_id')
        starts_at_raw = request.query_params.get('starts_at')
        ends_at_raw = request.query_params.get('ends_at')

        if not venue_id or not starts_at_raw or not ends_at_raw:
            raise ValidationError({'detail': 'venue_id, starts_at, and ends_at are required.'})

        from django.utils.dateparse import parse_datetime
        starts_at = parse_datetime(starts_at_raw)
        ends_at = parse_datetime(ends_at_raw)
        if not starts_at or not ends_at:
            raise ValidationError({'detail': 'Invalid ISO datetime format for starts_at or ends_at.'})
        if timezone.is_naive(starts_at):
            starts_at = timezone.make_aware(starts_at)
        if timezone.is_naive(ends_at):
            ends_at = timezone.make_aware(ends_at)
        if ends_at <= starts_at:
            raise ValidationError({'ends_at': 'ends_at must be after starts_at.'})

        spaces = VenueSpace.objects.filter(venue_id=venue_id, is_active=True).order_by('name')
        conflicting_sessions = (
            EventSession.objects.filter(
                space__venue_id=venue_id,
                starts_at__lt=ends_at,
                ends_at__gt=starts_at,
            )
            .exclude(status=EventSession.Status.CANCELLED)
            .exclude(event__status=Event.Status.CANCELLED)
            .select_related('event')
        )

        conflicts_by_space = {}
        for sess in conflicting_sessions:
            conflicts_by_space.setdefault(sess.space_id, []).append({
                'session_id': sess.id,
                'event_id': sess.event_id,
                'event_name': sess.event.name,
                'starts_at': sess.starts_at.isoformat(),
                'ends_at': sess.ends_at.isoformat(),
                'status': sess.status,
            })

        result = []
        for sp in spaces:
            sp_conflicts = conflicts_by_space.get(sp.id, [])
            result.append({
                'id': sp.id,
                'name': sp.name,
                'capacity': sp.capacity,
                'is_available': len(sp_conflicts) == 0,
                'conflicts': sp_conflicts,
            })

        return Response(result, status=status.HTTP_200_OK)


@extend_schema(
    responses={204: None},
    description="Delete/cancel an event. Only organizer or admin can cancel.",
    tags=["Organizer Events"],
)
class OrganizerEventDeleteView(generics.DestroyAPIView):
    """Soft-delete (cancel) an event"""
    permission_classes = [IsAuthenticated, IsEventOrganizer]
    queryset = Event.objects.all()
    throttle_scope = "event_delete"
    lookup_field = 'id'
    lookup_url_kwarg = 'event_id'

    def perform_destroy(self, instance):
        # Soft delete: mark as cancelled (if status field exists in future)
        # For now, just log the action
        AuditLog.log_action(
            action=AuditLog.Action.EVENT_CANCELLED,
            actor=self.request.user,
            target_type='event',
            target_id=instance.id,
            metadata={
                'event_name': instance.name,
                'reason': self.request.data.get('reason', 'No reason provided'),
            },
            ip_address=self._get_client_ip(),
        )

        # Actually delete for now (can be changed to soft-delete later)
        instance.delete()

    def _get_client_ip(self):
        """Extract client IP from request"""
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return self.request.META.get('REMOTE_ADDR')


def _get_owned_venue(user, venue_id):
    venue = get_object_or_404(Venue, pk=venue_id)
    if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
        return venue
    try:
        organizer = user.organizer_profile
    except Organizer.DoesNotExist:
        raise PermissionDenied("You must have an organizer profile to manage venues.")
    if venue.organizer_id != organizer.id:
        raise PermissionDenied("You do not have permission to manage this venue.")
    return venue


class OrganizerVenueCreateView(generics.ListCreateAPIView):
    """List organizer's own venues or create a new venue owned by the organizer."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
            return Venue.objects.all().order_by("id")
        try:
            organizer = user.organizer_profile
        except Organizer.DoesNotExist:
            return Venue.objects.none()
        return Venue.objects.filter(organizer=organizer).order_by("id")

    def perform_create(self, serializer):
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create venues.")
        serializer.save(organizer=organizer)


class OrganizerVenueUpdateView(generics.UpdateAPIView):
    """Allow organizers to update their own venue details."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer
    queryset = Venue.objects.all()
    lookup_url_kwarg = 'venue_id'

    def get_object(self):
        return _get_owned_venue(self.request.user, self.kwargs[self.lookup_url_kwarg])


class OrganizerVenueSpaceCreateView(APIView):
    """Allow organizers to add a space to their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id):
        venue = _get_owned_venue(request.user, venue_id)
        data = dict(request.data)
        data['venue'] = venue.id
        serializer = VenueSpaceSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        space = serializer.save()
        return Response(VenueSpaceSerializer(space).data, status=status.HTTP_201_CREATED)


class OrganizerVenueSpaceUpdateView(APIView):
    """Allow organizers to update a space on their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)
        serializer = VenueSpaceSerializer(space, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class OrganizerSpaceGenerateSeatsView(APIView):
    """Automatically generate physical Seat records for a reserved-seating VenueSpace."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        try:
            rows = int(request.data.get('rows', 0))
            seats_per_row = int(request.data.get('seats_per_row', 0))
            start_number = int(request.data.get('start_number', 1))
        except (TypeError, ValueError):
            raise ValidationError({'detail': 'rows, seats_per_row, and start_number must be integers.'})

        start_row = str(request.data.get('start_row', 'A')).strip().upper() or 'A'
        raw_category = request.data.get('category')
        category = str(raw_category).strip() if raw_category is not None else ''
        if not category:
            category = 'Standard'
        if rows < 1 or rows > 50:
            raise ValidationError({'rows': 'Rows must be between 1 and 50.'})
        if seats_per_row < 1 or seats_per_row > 100:
            raise ValidationError({'seats_per_row': 'Seats per row must be between 1 and 100.'})
        if start_number < 1:
            raise ValidationError({'start_number': 'Starting seat number must be at least 1.'})
        if len(start_row) != 1 or not ('A' <= start_row <= 'Z'):
            raise ValidationError({'start_row': 'Starting row must be a single letter A-Z.'})

        total_requested = rows * seats_per_row
        existing_space_count = space.seats.count()
        if existing_space_count + total_requested > space.capacity:
            raise ValidationError({
                'detail': f'Generating {total_requested} seats would exceed space capacity ({space.capacity}). Current seats: {existing_space_count}.'
            })

        existing_venue_seats = set(
            Seat.objects.filter(venue=venue).values_list('row', 'number')
        )

        seats_to_create = []
        base_ord = ord(start_row)
        for r in range(rows):
            row_idx = base_ord - ord('A') + r
            if row_idx < 26:
                row_label = chr(ord('A') + row_idx)
            else:
                first = chr(ord('A') + (row_idx // 26) - 1)
                second = chr(ord('A') + (row_idx % 26))
                row_label = f'{first}{second}'

            for s in range(seats_per_row):
                seat_num = start_number + s
                if (row_label, seat_num) not in existing_venue_seats:
                    seats_to_create.append(
                        Seat(
                            venue=venue,
                            space=space,
                            row=row_label,
                            number=seat_num,
                            category=category,
                        )
                    )
                    existing_venue_seats.add((row_label, seat_num))

        with transaction.atomic():
            Seat.objects.bulk_create(seats_to_create)

        return Response(
            {
                'created_count': len(seats_to_create),
                'total_space_seats': space.seats.count(),
            },
            status=status.HTTP_201_CREATED,
        )


class OrganizerSpaceBulkAssignCategoryView(APIView):
    """Assign a permanent venue-level category to selected physical seats in a space."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        seat_ids = request.data.get('seat_ids')
        category = str(request.data.get('category', '')).strip()
        if not isinstance(seat_ids, list) or not seat_ids:
            raise ValidationError({'seat_ids': 'Provide a non-empty list of seat IDs.'})
        if not category:
            raise ValidationError({'category': 'Category name cannot be blank.'})

        updated = Seat.objects.filter(id__in=seat_ids, space=space).update(category=category)
        return Response({'updated_count': updated, 'category': category}, status=status.HTTP_200_OK)


class OrganizerVenueSpaceAvailabilityView(APIView):
    """Check availability of all active spaces in a venue for a given [starts_at, ends_at) interval."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def get(self, request):
        venue_id = request.query_params.get('venue_id')
        starts_at_raw = request.query_params.get('starts_at')
        ends_at_raw = request.query_params.get('ends_at')

        if not venue_id or not starts_at_raw or not ends_at_raw:
            raise ValidationError({'detail': 'venue_id, starts_at, and ends_at are required.'})

        from django.utils.dateparse import parse_datetime
        starts_at = parse_datetime(starts_at_raw)
        ends_at = parse_datetime(ends_at_raw)
        if not starts_at or not ends_at:
            raise ValidationError({'detail': 'Invalid ISO datetime format for starts_at or ends_at.'})
        if timezone.is_naive(starts_at):
            starts_at = timezone.make_aware(starts_at)
        if timezone.is_naive(ends_at):
            ends_at = timezone.make_aware(ends_at)
        if ends_at <= starts_at:
            raise ValidationError({'ends_at': 'ends_at must be after starts_at.'})

        spaces = VenueSpace.objects.filter(venue_id=venue_id, is_active=True).order_by('name')
        conflicting_sessions = (
            EventSession.objects.filter(
                space__venue_id=venue_id,
                starts_at__lt=ends_at,
                ends_at__gt=starts_at,
            )
            .exclude(status=EventSession.Status.CANCELLED)
            .exclude(event__status=Event.Status.CANCELLED)
            .select_related('event')
        )

        conflicts_by_space = {}
        for sess in conflicting_sessions:
            conflicts_by_space.setdefault(sess.space_id, []).append({
                'session_id': sess.id,
                'event_id': sess.event_id,
                'event_name': sess.event.name,
                'starts_at': sess.starts_at.isoformat(),
                'ends_at': sess.ends_at.isoformat(),
                'status': sess.status,
            })

        result = []
        for sp in spaces:
            sp_conflicts = conflicts_by_space.get(sp.id, [])
            result.append({
                'id': sp.id,
                'name': sp.name,
                'capacity': sp.capacity,
                'is_available': len(sp_conflicts) == 0,
                'conflicts': sp_conflicts,
            })

        return Response(result, status=status.HTTP_200_OK)


@extend_schema(
    responses={200: EventDetailSerializer},
    description="Get organizer's event details with all metadata.",
    tags=["Organizer Events"],
)
class OrganizerEventDetailView(generics.RetrieveAPIView):
    """Retrieve event details as organizer"""
    permission_classes = [IsAuthenticated, IsEventOrganizer]
    serializer_class = EventDetailSerializer
    queryset = Event.objects.select_related('organizer', 'venue').prefetch_related('ticket_tiers')
    lookup_field = 'id'
    lookup_url_kwarg = 'event_id'


@extend_schema(
    responses={200: EventDetailSerializer(many=True)},
    description="List all events created by the authenticated organizer.",
    tags=["Organizer Events"],
)
class OrganizerEventListView(generics.ListAPIView):
    """List all events for the authenticated organizer"""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = EventDetailSerializer
    throttle_scope = "event_browsing"

    def get_queryset(self):
        # Prevent schema generation from querying with AnonymousUser
        if getattr(self, "swagger_fake_view", False):
            return Event.objects.none()

        if self.request.user.role == User.Role.ADMIN:
            events = Event.objects.all()
        else:
            try:
                organizer = self.request.user.organizer_profile
            except Organizer.DoesNotExist:
                return Event.objects.none()
            events = Event.objects.filter(organizer=organizer)

        return events.select_related(
            'organizer',
            'venue',
        ).prefetch_related('ticket_tiers').order_by('-created_at')


@extend_schema(
    responses={200: {
        "type": "object",
        "properties": {
            "total_events": {"type": "integer"},
            "total_bookings": {"type": "integer"},
            "total_revenue": {"type": "string"},
            "bookings_by_status": {"type": "object"},
            "tickets_by_status": {"type": "object"},
        },
    }},
    description="Get dashboard statistics for all organizer events.",
    tags=["Organizer Dashboard"],
)
class OrganizerDashboardStatsView(generics.GenericAPIView):
    """Dashboard statistics for organizer"""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    throttle_scope = "organizer_dashboard"

    def get(self, request):
        from django.db.models import Count, Q, Sum
        from bookings.models import Booking, Payment, Ticket
        from decimal import Decimal

        if request.user.role == User.Role.ADMIN:
            events = Event.objects.all()
        else:
            try:
                organizer = request.user.organizer_profile
            except Organizer.DoesNotExist:
                raise PermissionDenied("You must have an organizer profile.")
            events = Event.objects.filter(organizer=organizer)

        event_ids = events.values_list('id', flat=True)

        # Count bookings by status for this organizer's events
        booking_stats = Booking.objects.filter(
            items__event_seat__event_id__in=event_ids
        ).values('status').annotate(count=Count('id')).order_by('status')

        booking_by_status = {item['status']: item['count'] for item in booking_stats}

        # Count tickets by status
        ticket_stats = Ticket.objects.filter(
            booking_item__event_seat__event_id__in=event_ids
        ).values('status').annotate(count=Count('id')).order_by('status')

        ticket_by_status = {item['status']: item['count'] for item in ticket_stats}

        # Calculate revenue
        revenue = Payment.objects.filter(
            booking__items__event_seat__event_id__in=event_ids,
            status=Payment.Status.SUCCEEDED,
            booking__status=Booking.Status.CONFIRMED,
        ).aggregate(
            total=Sum('amount'),
        )

        return Response({
            'total_events': events.count(),
            'total_bookings': Booking.objects.filter(
                items__event_seat__event_id__in=event_ids
            ).distinct().count(),
            'total_revenue': str(revenue['total'] or Decimal('0.00')),
            'bookings_by_status': booking_by_status,
            'tickets_by_status': ticket_by_status,
        })


# ============================================================================
# PHASE 2: ORGANIZER APPLICATION & STAFF INVITE ENDPOINTS
# ============================================================================


@extend_schema(
    request=OrganizerApplicationCreateSerializer,
    responses={201: OrganizerApplicationSerializer, 200: OrganizerApplicationSerializer},
    description="Apply to become an event organizer, or view your current application.",
    tags=["Organizer Applications"],
)
class OrganizerApplicationCreateView(generics.GenericAPIView):
    """Submit an application to become an event organizer, or retrieve current user's application"""
    permission_classes = [IsAuthenticated]
    serializer_class = OrganizerApplicationCreateSerializer
    throttle_scope = "organizer_apply"

    def get(self, request, *args, **kwargs):
        app = OrganizerApplication.objects.filter(user=request.user).first()
        if not app:
            return Response(None, status=status.HTTP_200_OK)
        return Response(OrganizerApplicationSerializer(app).data, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        if request.user.role != User.Role.CUSTOMER:
            raise PermissionDenied("Only customers can apply to become organizers.")

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Check if user already has a pending or approved application
        existing_app = OrganizerApplication.objects.filter(
            user=self.request.user,
            status__in=[OrganizerApplication.Status.PENDING, OrganizerApplication.Status.APPROVED]
        ).first()

        if existing_app:
            if existing_app.status == OrganizerApplication.Status.PENDING:
                raise ValidationError("You already have a pending application.")
            else:
                raise ValidationError("Your application has already been approved.")

        # Create the application
        app = serializer.save(user=self.request.user)

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.APPLICATION_SUBMITTED,
            actor=self.request.user,
            target_type='organizer_application',
            target_id=app.id,
            metadata={
                'organization_name': app.organization_name,
            },
            ip_address=self._get_client_ip(),
        )

        return Response(
            OrganizerApplicationSerializer(app).data,
            status=status.HTTP_201_CREATED,
        )

    def get_serializer(self, *args, **kwargs):
        return super().get_serializer(*args, **kwargs)

    def _get_client_ip(self):
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return self.request.META.get('REMOTE_ADDR')


def _get_owned_venue(user, venue_id):
    venue = get_object_or_404(Venue, pk=venue_id)
    if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
        return venue
    try:
        organizer = user.organizer_profile
    except Organizer.DoesNotExist:
        raise PermissionDenied("You must have an organizer profile to manage venues.")
    if venue.organizer_id != organizer.id:
        raise PermissionDenied("You do not have permission to manage this venue.")
    return venue


class OrganizerVenueCreateView(generics.ListCreateAPIView):
    """List organizer's own venues or create a new venue owned by the organizer."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
            return Venue.objects.all().order_by("id")
        try:
            organizer = user.organizer_profile
        except Organizer.DoesNotExist:
            return Venue.objects.none()
        return Venue.objects.filter(organizer=organizer).order_by("id")

    def perform_create(self, serializer):
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create venues.")
        serializer.save(organizer=organizer)


class OrganizerVenueUpdateView(generics.UpdateAPIView):
    """Allow organizers to update their own venue details."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer
    queryset = Venue.objects.all()
    lookup_url_kwarg = 'venue_id'

    def get_object(self):
        return _get_owned_venue(self.request.user, self.kwargs[self.lookup_url_kwarg])


class OrganizerVenueSpaceCreateView(APIView):
    """Allow organizers to add a space to their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id):
        venue = _get_owned_venue(request.user, venue_id)
        data = dict(request.data)
        data['venue'] = venue.id
        serializer = VenueSpaceSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        space = serializer.save()
        return Response(VenueSpaceSerializer(space).data, status=status.HTTP_201_CREATED)


class OrganizerVenueSpaceUpdateView(APIView):
    """Allow organizers to update a space on their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)
        serializer = VenueSpaceSerializer(space, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class OrganizerSpaceGenerateSeatsView(APIView):
    """Automatically generate physical Seat records for a reserved-seating VenueSpace."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        try:
            rows = int(request.data.get('rows', 0))
            seats_per_row = int(request.data.get('seats_per_row', 0))
            start_number = int(request.data.get('start_number', 1))
        except (TypeError, ValueError):
            raise ValidationError({'detail': 'rows, seats_per_row, and start_number must be integers.'})

        start_row = str(request.data.get('start_row', 'A')).strip().upper() or 'A'
        raw_category = request.data.get('category')
        category = str(raw_category).strip() if raw_category is not None else ''
        if not category:
            category = 'Standard'
        if rows < 1 or rows > 50:
            raise ValidationError({'rows': 'Rows must be between 1 and 50.'})
        if seats_per_row < 1 or seats_per_row > 100:
            raise ValidationError({'seats_per_row': 'Seats per row must be between 1 and 100.'})
        if start_number < 1:
            raise ValidationError({'start_number': 'Starting seat number must be at least 1.'})
        if len(start_row) != 1 or not ('A' <= start_row <= 'Z'):
            raise ValidationError({'start_row': 'Starting row must be a single letter A-Z.'})

        total_requested = rows * seats_per_row
        existing_space_count = space.seats.count()
        if existing_space_count + total_requested > space.capacity:
            raise ValidationError({
                'detail': f'Generating {total_requested} seats would exceed space capacity ({space.capacity}). Current seats: {existing_space_count}.'
            })

        existing_venue_seats = set(
            Seat.objects.filter(venue=venue).values_list('row', 'number')
        )

        seats_to_create = []
        base_ord = ord(start_row)
        for r in range(rows):
            row_idx = base_ord - ord('A') + r
            if row_idx < 26:
                row_label = chr(ord('A') + row_idx)
            else:
                first = chr(ord('A') + (row_idx // 26) - 1)
                second = chr(ord('A') + (row_idx % 26))
                row_label = f'{first}{second}'

            for s in range(seats_per_row):
                seat_num = start_number + s
                if (row_label, seat_num) not in existing_venue_seats:
                    seats_to_create.append(
                        Seat(
                            venue=venue,
                            space=space,
                            row=row_label,
                            number=seat_num,
                            category=category,
                        )
                    )
                    existing_venue_seats.add((row_label, seat_num))

        with transaction.atomic():
            Seat.objects.bulk_create(seats_to_create)

        return Response(
            {
                'created_count': len(seats_to_create),
                'total_space_seats': space.seats.count(),
            },
            status=status.HTTP_201_CREATED,
        )


class OrganizerSpaceBulkAssignCategoryView(APIView):
    """Assign a permanent venue-level category to selected physical seats in a space."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        seat_ids = request.data.get('seat_ids')
        category = str(request.data.get('category', '')).strip()
        if not isinstance(seat_ids, list) or not seat_ids:
            raise ValidationError({'seat_ids': 'Provide a non-empty list of seat IDs.'})
        if not category:
            raise ValidationError({'category': 'Category name cannot be blank.'})

        updated = Seat.objects.filter(id__in=seat_ids, space=space).update(category=category)
        return Response({'updated_count': updated, 'category': category}, status=status.HTTP_200_OK)


class OrganizerVenueSpaceAvailabilityView(APIView):
    """Check availability of all active spaces in a venue for a given [starts_at, ends_at) interval."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def get(self, request):
        venue_id = request.query_params.get('venue_id')
        starts_at_raw = request.query_params.get('starts_at')
        ends_at_raw = request.query_params.get('ends_at')

        if not venue_id or not starts_at_raw or not ends_at_raw:
            raise ValidationError({'detail': 'venue_id, starts_at, and ends_at are required.'})

        from django.utils.dateparse import parse_datetime
        starts_at = parse_datetime(starts_at_raw)
        ends_at = parse_datetime(ends_at_raw)
        if not starts_at or not ends_at:
            raise ValidationError({'detail': 'Invalid ISO datetime format for starts_at or ends_at.'})
        if timezone.is_naive(starts_at):
            starts_at = timezone.make_aware(starts_at)
        if timezone.is_naive(ends_at):
            ends_at = timezone.make_aware(ends_at)
        if ends_at <= starts_at:
            raise ValidationError({'ends_at': 'ends_at must be after starts_at.'})

        spaces = VenueSpace.objects.filter(venue_id=venue_id, is_active=True).order_by('name')
        conflicting_sessions = (
            EventSession.objects.filter(
                space__venue_id=venue_id,
                starts_at__lt=ends_at,
                ends_at__gt=starts_at,
            )
            .exclude(status=EventSession.Status.CANCELLED)
            .exclude(event__status=Event.Status.CANCELLED)
            .select_related('event')
        )

        conflicts_by_space = {}
        for sess in conflicting_sessions:
            conflicts_by_space.setdefault(sess.space_id, []).append({
                'session_id': sess.id,
                'event_id': sess.event_id,
                'event_name': sess.event.name,
                'starts_at': sess.starts_at.isoformat(),
                'ends_at': sess.ends_at.isoformat(),
                'status': sess.status,
            })

        result = []
        for sp in spaces:
            sp_conflicts = conflicts_by_space.get(sp.id, [])
            result.append({
                'id': sp.id,
                'name': sp.name,
                'capacity': sp.capacity,
                'is_available': len(sp_conflicts) == 0,
                'conflicts': sp_conflicts,
            })

        return Response(result, status=status.HTTP_200_OK)


@extend_schema(
    responses={200: OrganizerApplicationSerializer(many=True)},
    description="List all organizer applications. Admins only.",
    tags=["Admin - Applications"],
)
class OrganizerApplicationListView(generics.ListAPIView):
    """List organizer applications (admin only)"""
    permission_classes = [IsAuthenticated, IsAdminRole]
    serializer_class = OrganizerApplicationSerializer
    queryset = OrganizerApplication.objects.all().select_related('user', 'reviewed_by').order_by('-created_at')
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['status']
    ordering_fields = ['created_at', 'status']
    throttle_scope = "admin_browse"


@extend_schema(
    request=OrganizerApplicationApproveSerializer,
    responses={200: OrganizerApplicationSerializer},
    description="Approve an organizer application. Creates Organizer profile and sets role to ORGANIZER.",
    tags=["Admin - Applications"],
)
class OrganizerApplicationApproveView(generics.GenericAPIView):
    """Approve an organizer application"""
    permission_classes = [IsAuthenticated, IsAdminRole]
    serializer_class = OrganizerApplicationApproveSerializer
    queryset = OrganizerApplication.objects.all()
    lookup_field = 'id'
    lookup_url_kwarg = 'app_id'

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        app = self.get_object()

        # Check if already approved
        if app.status != OrganizerApplication.Status.PENDING:
            raise ValidationError(f"Application is already {app.status}.")

        # Check if Organizer profile already exists (shouldn't happen, but be safe)
        if hasattr(app.user, 'organizer_profile'):
            raise ValidationError("User already has an organizer profile.")

        # Create Organizer profile
        organizer = Organizer.objects.create(
            user=app.user,
            organization_name=app.organization_name,
            bio=app.description,
            verified=True  # Admin approval means verified
        )

        # Update user role to ORGANIZER
        app.user.role = User.Role.ORGANIZER
        app.user.save()

        # Mark application as approved
        app.status = OrganizerApplication.Status.APPROVED
        app.reviewed_by = request.user
        app.review_note = serializer.validated_data.get('review_note', '')
        app.reviewed_at = timezone.now()
        app.save()

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.APPLICATION_APPROVED,
            actor=request.user,
            target_type='organizer_application',
            target_id=app.id,
            metadata={
                'user': app.user.username,
                'organization': app.organization_name,
            },
            ip_address=self._get_client_ip(),
        )

        return Response(
            OrganizerApplicationSerializer(app).data,
            status=status.HTTP_200_OK
        )

    def _get_client_ip(self):
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return self.request.META.get('REMOTE_ADDR')


def _get_owned_venue(user, venue_id):
    venue = get_object_or_404(Venue, pk=venue_id)
    if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
        return venue
    try:
        organizer = user.organizer_profile
    except Organizer.DoesNotExist:
        raise PermissionDenied("You must have an organizer profile to manage venues.")
    if venue.organizer_id != organizer.id:
        raise PermissionDenied("You do not have permission to manage this venue.")
    return venue


class OrganizerVenueCreateView(generics.ListCreateAPIView):
    """List organizer's own venues or create a new venue owned by the organizer."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
            return Venue.objects.all().order_by("id")
        try:
            organizer = user.organizer_profile
        except Organizer.DoesNotExist:
            return Venue.objects.none()
        return Venue.objects.filter(organizer=organizer).order_by("id")

    def perform_create(self, serializer):
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create venues.")
        serializer.save(organizer=organizer)


class OrganizerVenueUpdateView(generics.UpdateAPIView):
    """Allow organizers to update their own venue details."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer
    queryset = Venue.objects.all()
    lookup_url_kwarg = 'venue_id'

    def get_object(self):
        return _get_owned_venue(self.request.user, self.kwargs[self.lookup_url_kwarg])


class OrganizerVenueSpaceCreateView(APIView):
    """Allow organizers to add a space to their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id):
        venue = _get_owned_venue(request.user, venue_id)
        data = dict(request.data)
        data['venue'] = venue.id
        serializer = VenueSpaceSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        space = serializer.save()
        return Response(VenueSpaceSerializer(space).data, status=status.HTTP_201_CREATED)


class OrganizerVenueSpaceUpdateView(APIView):
    """Allow organizers to update a space on their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)
        serializer = VenueSpaceSerializer(space, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class OrganizerSpaceGenerateSeatsView(APIView):
    """Automatically generate physical Seat records for a reserved-seating VenueSpace."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        try:
            rows = int(request.data.get('rows', 0))
            seats_per_row = int(request.data.get('seats_per_row', 0))
            start_number = int(request.data.get('start_number', 1))
        except (TypeError, ValueError):
            raise ValidationError({'detail': 'rows, seats_per_row, and start_number must be integers.'})

        start_row = str(request.data.get('start_row', 'A')).strip().upper() or 'A'
        raw_category = request.data.get('category')
        category = str(raw_category).strip() if raw_category is not None else ''
        if not category:
            category = 'Standard'
        if rows < 1 or rows > 50:
            raise ValidationError({'rows': 'Rows must be between 1 and 50.'})
        if seats_per_row < 1 or seats_per_row > 100:
            raise ValidationError({'seats_per_row': 'Seats per row must be between 1 and 100.'})
        if start_number < 1:
            raise ValidationError({'start_number': 'Starting seat number must be at least 1.'})
        if len(start_row) != 1 or not ('A' <= start_row <= 'Z'):
            raise ValidationError({'start_row': 'Starting row must be a single letter A-Z.'})

        total_requested = rows * seats_per_row
        existing_space_count = space.seats.count()
        if existing_space_count + total_requested > space.capacity:
            raise ValidationError({
                'detail': f'Generating {total_requested} seats would exceed space capacity ({space.capacity}). Current seats: {existing_space_count}.'
            })

        existing_venue_seats = set(
            Seat.objects.filter(venue=venue).values_list('row', 'number')
        )

        seats_to_create = []
        base_ord = ord(start_row)
        for r in range(rows):
            row_idx = base_ord - ord('A') + r
            if row_idx < 26:
                row_label = chr(ord('A') + row_idx)
            else:
                first = chr(ord('A') + (row_idx // 26) - 1)
                second = chr(ord('A') + (row_idx % 26))
                row_label = f'{first}{second}'

            for s in range(seats_per_row):
                seat_num = start_number + s
                if (row_label, seat_num) not in existing_venue_seats:
                    seats_to_create.append(
                        Seat(
                            venue=venue,
                            space=space,
                            row=row_label,
                            number=seat_num,
                            category=category,
                        )
                    )
                    existing_venue_seats.add((row_label, seat_num))

        with transaction.atomic():
            Seat.objects.bulk_create(seats_to_create)

        return Response(
            {
                'created_count': len(seats_to_create),
                'total_space_seats': space.seats.count(),
            },
            status=status.HTTP_201_CREATED,
        )


class OrganizerSpaceBulkAssignCategoryView(APIView):
    """Assign a permanent venue-level category to selected physical seats in a space."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        seat_ids = request.data.get('seat_ids')
        category = str(request.data.get('category', '')).strip()
        if not isinstance(seat_ids, list) or not seat_ids:
            raise ValidationError({'seat_ids': 'Provide a non-empty list of seat IDs.'})
        if not category:
            raise ValidationError({'category': 'Category name cannot be blank.'})

        updated = Seat.objects.filter(id__in=seat_ids, space=space).update(category=category)
        return Response({'updated_count': updated, 'category': category}, status=status.HTTP_200_OK)


class OrganizerVenueSpaceAvailabilityView(APIView):
    """Check availability of all active spaces in a venue for a given [starts_at, ends_at) interval."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def get(self, request):
        venue_id = request.query_params.get('venue_id')
        starts_at_raw = request.query_params.get('starts_at')
        ends_at_raw = request.query_params.get('ends_at')

        if not venue_id or not starts_at_raw or not ends_at_raw:
            raise ValidationError({'detail': 'venue_id, starts_at, and ends_at are required.'})

        from django.utils.dateparse import parse_datetime
        starts_at = parse_datetime(starts_at_raw)
        ends_at = parse_datetime(ends_at_raw)
        if not starts_at or not ends_at:
            raise ValidationError({'detail': 'Invalid ISO datetime format for starts_at or ends_at.'})
        if timezone.is_naive(starts_at):
            starts_at = timezone.make_aware(starts_at)
        if timezone.is_naive(ends_at):
            ends_at = timezone.make_aware(ends_at)
        if ends_at <= starts_at:
            raise ValidationError({'ends_at': 'ends_at must be after starts_at.'})

        spaces = VenueSpace.objects.filter(venue_id=venue_id, is_active=True).order_by('name')
        conflicting_sessions = (
            EventSession.objects.filter(
                space__venue_id=venue_id,
                starts_at__lt=ends_at,
                ends_at__gt=starts_at,
            )
            .exclude(status=EventSession.Status.CANCELLED)
            .exclude(event__status=Event.Status.CANCELLED)
            .select_related('event')
        )

        conflicts_by_space = {}
        for sess in conflicting_sessions:
            conflicts_by_space.setdefault(sess.space_id, []).append({
                'session_id': sess.id,
                'event_id': sess.event_id,
                'event_name': sess.event.name,
                'starts_at': sess.starts_at.isoformat(),
                'ends_at': sess.ends_at.isoformat(),
                'status': sess.status,
            })

        result = []
        for sp in spaces:
            sp_conflicts = conflicts_by_space.get(sp.id, [])
            result.append({
                'id': sp.id,
                'name': sp.name,
                'capacity': sp.capacity,
                'is_available': len(sp_conflicts) == 0,
                'conflicts': sp_conflicts,
            })

        return Response(result, status=status.HTTP_200_OK)


@extend_schema(
    request=OrganizerApplicationRejectSerializer,
    responses={200: OrganizerApplicationSerializer},
    description="Reject an organizer application.",
    tags=["Admin - Applications"],
)
class OrganizerApplicationRejectView(generics.GenericAPIView):
    """Reject an organizer application"""
    permission_classes = [IsAuthenticated, IsAdminRole]
    serializer_class = OrganizerApplicationRejectSerializer
    queryset = OrganizerApplication.objects.all()
    lookup_field = 'id'
    lookup_url_kwarg = 'app_id'

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        app = self.get_object()

        # Check if already reviewed
        if app.status != OrganizerApplication.Status.PENDING:
            raise ValidationError(f"Application is already {app.status}.")

        # Mark application as rejected
        app.status = OrganizerApplication.Status.REJECTED
        app.reviewed_by = request.user
        app.review_note = serializer.validated_data['review_note']
        app.reviewed_at = timezone.now()
        app.save()

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.APPLICATION_REJECTED,
            actor=request.user,
            target_type='organizer_application',
            target_id=app.id,
            metadata={
                'user': app.user.username,
                'reason': app.review_note,
            },
            ip_address=self._get_client_ip(),
        )

        return Response(
            OrganizerApplicationSerializer(app).data,
            status=status.HTTP_200_OK
        )

    def _get_client_ip(self):
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return self.request.META.get('REMOTE_ADDR')


def _get_owned_venue(user, venue_id):
    venue = get_object_or_404(Venue, pk=venue_id)
    if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
        return venue
    try:
        organizer = user.organizer_profile
    except Organizer.DoesNotExist:
        raise PermissionDenied("You must have an organizer profile to manage venues.")
    if venue.organizer_id != organizer.id:
        raise PermissionDenied("You do not have permission to manage this venue.")
    return venue


class OrganizerVenueCreateView(generics.ListCreateAPIView):
    """List organizer's own venues or create a new venue owned by the organizer."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
            return Venue.objects.all().order_by("id")
        try:
            organizer = user.organizer_profile
        except Organizer.DoesNotExist:
            return Venue.objects.none()
        return Venue.objects.filter(organizer=organizer).order_by("id")

    def perform_create(self, serializer):
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create venues.")
        serializer.save(organizer=organizer)


class OrganizerVenueUpdateView(generics.UpdateAPIView):
    """Allow organizers to update their own venue details."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer
    queryset = Venue.objects.all()
    lookup_url_kwarg = 'venue_id'

    def get_object(self):
        return _get_owned_venue(self.request.user, self.kwargs[self.lookup_url_kwarg])


class OrganizerVenueSpaceCreateView(APIView):
    """Allow organizers to add a space to their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id):
        venue = _get_owned_venue(request.user, venue_id)
        data = dict(request.data)
        data['venue'] = venue.id
        serializer = VenueSpaceSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        space = serializer.save()
        return Response(VenueSpaceSerializer(space).data, status=status.HTTP_201_CREATED)


class OrganizerVenueSpaceUpdateView(APIView):
    """Allow organizers to update a space on their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)
        serializer = VenueSpaceSerializer(space, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class OrganizerSpaceGenerateSeatsView(APIView):
    """Automatically generate physical Seat records for a reserved-seating VenueSpace."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        try:
            rows = int(request.data.get('rows', 0))
            seats_per_row = int(request.data.get('seats_per_row', 0))
            start_number = int(request.data.get('start_number', 1))
        except (TypeError, ValueError):
            raise ValidationError({'detail': 'rows, seats_per_row, and start_number must be integers.'})

        start_row = str(request.data.get('start_row', 'A')).strip().upper() or 'A'
        raw_category = request.data.get('category')
        category = str(raw_category).strip() if raw_category is not None else ''
        if not category:
            category = 'Standard'
        if rows < 1 or rows > 50:
            raise ValidationError({'rows': 'Rows must be between 1 and 50.'})
        if seats_per_row < 1 or seats_per_row > 100:
            raise ValidationError({'seats_per_row': 'Seats per row must be between 1 and 100.'})
        if start_number < 1:
            raise ValidationError({'start_number': 'Starting seat number must be at least 1.'})
        if len(start_row) != 1 or not ('A' <= start_row <= 'Z'):
            raise ValidationError({'start_row': 'Starting row must be a single letter A-Z.'})

        total_requested = rows * seats_per_row
        existing_space_count = space.seats.count()
        if existing_space_count + total_requested > space.capacity:
            raise ValidationError({
                'detail': f'Generating {total_requested} seats would exceed space capacity ({space.capacity}). Current seats: {existing_space_count}.'
            })

        existing_venue_seats = set(
            Seat.objects.filter(venue=venue).values_list('row', 'number')
        )

        seats_to_create = []
        base_ord = ord(start_row)
        for r in range(rows):
            row_idx = base_ord - ord('A') + r
            if row_idx < 26:
                row_label = chr(ord('A') + row_idx)
            else:
                first = chr(ord('A') + (row_idx // 26) - 1)
                second = chr(ord('A') + (row_idx % 26))
                row_label = f'{first}{second}'

            for s in range(seats_per_row):
                seat_num = start_number + s
                if (row_label, seat_num) not in existing_venue_seats:
                    seats_to_create.append(
                        Seat(
                            venue=venue,
                            space=space,
                            row=row_label,
                            number=seat_num,
                            category=category,
                        )
                    )
                    existing_venue_seats.add((row_label, seat_num))

        with transaction.atomic():
            Seat.objects.bulk_create(seats_to_create)

        return Response(
            {
                'created_count': len(seats_to_create),
                'total_space_seats': space.seats.count(),
            },
            status=status.HTTP_201_CREATED,
        )


class OrganizerSpaceBulkAssignCategoryView(APIView):
    """Assign a permanent venue-level category to selected physical seats in a space."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        seat_ids = request.data.get('seat_ids')
        category = str(request.data.get('category', '')).strip()
        if not isinstance(seat_ids, list) or not seat_ids:
            raise ValidationError({'seat_ids': 'Provide a non-empty list of seat IDs.'})
        if not category:
            raise ValidationError({'category': 'Category name cannot be blank.'})

        updated = Seat.objects.filter(id__in=seat_ids, space=space).update(category=category)
        return Response({'updated_count': updated, 'category': category}, status=status.HTTP_200_OK)


class OrganizerVenueSpaceAvailabilityView(APIView):
    """Check availability of all active spaces in a venue for a given [starts_at, ends_at) interval."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def get(self, request):
        venue_id = request.query_params.get('venue_id')
        starts_at_raw = request.query_params.get('starts_at')
        ends_at_raw = request.query_params.get('ends_at')

        if not venue_id or not starts_at_raw or not ends_at_raw:
            raise ValidationError({'detail': 'venue_id, starts_at, and ends_at are required.'})

        from django.utils.dateparse import parse_datetime
        starts_at = parse_datetime(starts_at_raw)
        ends_at = parse_datetime(ends_at_raw)
        if not starts_at or not ends_at:
            raise ValidationError({'detail': 'Invalid ISO datetime format for starts_at or ends_at.'})
        if timezone.is_naive(starts_at):
            starts_at = timezone.make_aware(starts_at)
        if timezone.is_naive(ends_at):
            ends_at = timezone.make_aware(ends_at)
        if ends_at <= starts_at:
            raise ValidationError({'ends_at': 'ends_at must be after starts_at.'})

        spaces = VenueSpace.objects.filter(venue_id=venue_id, is_active=True).order_by('name')
        conflicting_sessions = (
            EventSession.objects.filter(
                space__venue_id=venue_id,
                starts_at__lt=ends_at,
                ends_at__gt=starts_at,
            )
            .exclude(status=EventSession.Status.CANCELLED)
            .exclude(event__status=Event.Status.CANCELLED)
            .select_related('event')
        )

        conflicts_by_space = {}
        for sess in conflicting_sessions:
            conflicts_by_space.setdefault(sess.space_id, []).append({
                'session_id': sess.id,
                'event_id': sess.event_id,
                'event_name': sess.event.name,
                'starts_at': sess.starts_at.isoformat(),
                'ends_at': sess.ends_at.isoformat(),
                'status': sess.status,
            })

        result = []
        for sp in spaces:
            sp_conflicts = conflicts_by_space.get(sp.id, [])
            result.append({
                'id': sp.id,
                'name': sp.name,
                'capacity': sp.capacity,
                'is_available': len(sp_conflicts) == 0,
                'conflicts': sp_conflicts,
            })

        return Response(result, status=status.HTTP_200_OK)


def _hash_invite_token(token):
    """Hash an invite token using SHA-256"""
    return hashlib.sha256(token.encode()).hexdigest()


def _generate_invite_token():
    """Generate a secure 32-character hex token"""
    return secrets.token_hex(16)


@extend_schema(
    request=EventStaffInviteSerializer,
    responses={201: EventStaffSerializer},
    description="Invite a staff member to an event. Event organizer or admin only.",
    tags=["Event Staff"],
)
class EventStaffInviteView(generics.CreateAPIView):
    """Invite a staff member to an event"""
    permission_classes = [IsAuthenticated, IsEventOrganizerOrAdmin]
    serializer_class = EventStaffInviteSerializer
    throttle_scope = "staff_invite"

    def get_event(self):
        """Get the event from URL kwargs and check permissions"""
        try:
            event = Event.objects.get(id=self.kwargs['event_id'])
        except Event.DoesNotExist:
            raise NotFound("Event not found.")

        # Check permission
        self.check_object_permissions(self.request, event)
        return event

    def perform_create(self, serializer):
        event = self.get_event()
        email = serializer.validated_data['email']
        role = serializer.validated_data.get('role', EventStaff.Role.GATE_STAFF)

        # Check if an active invite already exists for this email/event
        existing = EventStaff.objects.filter(
            event=event,
            email=email,
            status__in=[EventStaff.Status.INVITED, EventStaff.Status.ACTIVE]
        ).first()

        if existing:
            raise ValidationError(
                f"This email already has a {existing.get_status_display().lower()} invitation for this event."
            )

        # Generate invite token and hash
        token = _generate_invite_token()
        token_hash = _hash_invite_token(token)
        expires_at = timezone.now() + timedelta(hours=48)

        # Create EventStaff record
        staff = EventStaff.objects.create(
            event=event,
            email=email,
            role=role,
            status=EventStaff.Status.INVITED,
            invite_token_hash=token_hash,
            invited_by=self.request.user,
            expires_at=expires_at,
        )

        # Store raw token in response (only shown once, never stored)
        # We'll handle this in get_serializer_context
        self.invite_token = token

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.STAFF_INVITED,
            actor=self.request.user,
            target_type='event_staff',
            target_id=staff.id,
            metadata={
                'event_id': event.id,
                'event_name': event.name,
                'invited_email': email,
                'role': role,
            },
            ip_address=self._get_client_ip(),
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)

        # Get the created staff object (most recent for this email/event)
        event = self.get_event()
        staff = EventStaff.objects.filter(
            event=event,
            email=serializer.validated_data['email'],
            status=EventStaff.Status.INVITED
        ).latest('created_at')

        response_data = EventStaffSerializer(staff).data
        # Include the raw token in the response (warning: only shown once)
        response_data['invite_token'] = getattr(self, 'invite_token', None)
        response_data['_note'] = 'Save the invite_token; it will not be shown again. Share it with the staff member to accept.'

        return Response(response_data, status=status.HTTP_201_CREATED)

    def _get_client_ip(self):
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return self.request.META.get('REMOTE_ADDR')


def _get_owned_venue(user, venue_id):
    venue = get_object_or_404(Venue, pk=venue_id)
    if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
        return venue
    try:
        organizer = user.organizer_profile
    except Organizer.DoesNotExist:
        raise PermissionDenied("You must have an organizer profile to manage venues.")
    if venue.organizer_id != organizer.id:
        raise PermissionDenied("You do not have permission to manage this venue.")
    return venue


class OrganizerVenueCreateView(generics.ListCreateAPIView):
    """List organizer's own venues or create a new venue owned by the organizer."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
            return Venue.objects.all().order_by("id")
        try:
            organizer = user.organizer_profile
        except Organizer.DoesNotExist:
            return Venue.objects.none()
        return Venue.objects.filter(organizer=organizer).order_by("id")

    def perform_create(self, serializer):
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create venues.")
        serializer.save(organizer=organizer)


class OrganizerVenueUpdateView(generics.UpdateAPIView):
    """Allow organizers to update their own venue details."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer
    queryset = Venue.objects.all()
    lookup_url_kwarg = 'venue_id'

    def get_object(self):
        return _get_owned_venue(self.request.user, self.kwargs[self.lookup_url_kwarg])


class OrganizerVenueSpaceCreateView(APIView):
    """Allow organizers to add a space to their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id):
        venue = _get_owned_venue(request.user, venue_id)
        data = dict(request.data)
        data['venue'] = venue.id
        serializer = VenueSpaceSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        space = serializer.save()
        return Response(VenueSpaceSerializer(space).data, status=status.HTTP_201_CREATED)


class OrganizerVenueSpaceUpdateView(APIView):
    """Allow organizers to update a space on their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)
        serializer = VenueSpaceSerializer(space, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class OrganizerSpaceGenerateSeatsView(APIView):
    """Automatically generate physical Seat records for a reserved-seating VenueSpace."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        try:
            rows = int(request.data.get('rows', 0))
            seats_per_row = int(request.data.get('seats_per_row', 0))
            start_number = int(request.data.get('start_number', 1))
        except (TypeError, ValueError):
            raise ValidationError({'detail': 'rows, seats_per_row, and start_number must be integers.'})

        start_row = str(request.data.get('start_row', 'A')).strip().upper() or 'A'
        raw_category = request.data.get('category')
        category = str(raw_category).strip() if raw_category is not None else ''
        if not category:
            category = 'Standard'
        if rows < 1 or rows > 50:
            raise ValidationError({'rows': 'Rows must be between 1 and 50.'})
        if seats_per_row < 1 or seats_per_row > 100:
            raise ValidationError({'seats_per_row': 'Seats per row must be between 1 and 100.'})
        if start_number < 1:
            raise ValidationError({'start_number': 'Starting seat number must be at least 1.'})
        if len(start_row) != 1 or not ('A' <= start_row <= 'Z'):
            raise ValidationError({'start_row': 'Starting row must be a single letter A-Z.'})

        total_requested = rows * seats_per_row
        existing_space_count = space.seats.count()
        if existing_space_count + total_requested > space.capacity:
            raise ValidationError({
                'detail': f'Generating {total_requested} seats would exceed space capacity ({space.capacity}). Current seats: {existing_space_count}.'
            })

        existing_venue_seats = set(
            Seat.objects.filter(venue=venue).values_list('row', 'number')
        )

        seats_to_create = []
        base_ord = ord(start_row)
        for r in range(rows):
            row_idx = base_ord - ord('A') + r
            if row_idx < 26:
                row_label = chr(ord('A') + row_idx)
            else:
                first = chr(ord('A') + (row_idx // 26) - 1)
                second = chr(ord('A') + (row_idx % 26))
                row_label = f'{first}{second}'

            for s in range(seats_per_row):
                seat_num = start_number + s
                if (row_label, seat_num) not in existing_venue_seats:
                    seats_to_create.append(
                        Seat(
                            venue=venue,
                            space=space,
                            row=row_label,
                            number=seat_num,
                            category=category,
                        )
                    )
                    existing_venue_seats.add((row_label, seat_num))

        with transaction.atomic():
            Seat.objects.bulk_create(seats_to_create)

        return Response(
            {
                'created_count': len(seats_to_create),
                'total_space_seats': space.seats.count(),
            },
            status=status.HTTP_201_CREATED,
        )


class OrganizerSpaceBulkAssignCategoryView(APIView):
    """Assign a permanent venue-level category to selected physical seats in a space."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        seat_ids = request.data.get('seat_ids')
        category = str(request.data.get('category', '')).strip()
        if not isinstance(seat_ids, list) or not seat_ids:
            raise ValidationError({'seat_ids': 'Provide a non-empty list of seat IDs.'})
        if not category:
            raise ValidationError({'category': 'Category name cannot be blank.'})

        updated = Seat.objects.filter(id__in=seat_ids, space=space).update(category=category)
        return Response({'updated_count': updated, 'category': category}, status=status.HTTP_200_OK)


class OrganizerVenueSpaceAvailabilityView(APIView):
    """Check availability of all active spaces in a venue for a given [starts_at, ends_at) interval."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def get(self, request):
        venue_id = request.query_params.get('venue_id')
        starts_at_raw = request.query_params.get('starts_at')
        ends_at_raw = request.query_params.get('ends_at')

        if not venue_id or not starts_at_raw or not ends_at_raw:
            raise ValidationError({'detail': 'venue_id, starts_at, and ends_at are required.'})

        from django.utils.dateparse import parse_datetime
        starts_at = parse_datetime(starts_at_raw)
        ends_at = parse_datetime(ends_at_raw)
        if not starts_at or not ends_at:
            raise ValidationError({'detail': 'Invalid ISO datetime format for starts_at or ends_at.'})
        if timezone.is_naive(starts_at):
            starts_at = timezone.make_aware(starts_at)
        if timezone.is_naive(ends_at):
            ends_at = timezone.make_aware(ends_at)
        if ends_at <= starts_at:
            raise ValidationError({'ends_at': 'ends_at must be after starts_at.'})

        spaces = VenueSpace.objects.filter(venue_id=venue_id, is_active=True).order_by('name')
        conflicting_sessions = (
            EventSession.objects.filter(
                space__venue_id=venue_id,
                starts_at__lt=ends_at,
                ends_at__gt=starts_at,
            )
            .exclude(status=EventSession.Status.CANCELLED)
            .exclude(event__status=Event.Status.CANCELLED)
            .select_related('event')
        )

        conflicts_by_space = {}
        for sess in conflicting_sessions:
            conflicts_by_space.setdefault(sess.space_id, []).append({
                'session_id': sess.id,
                'event_id': sess.event_id,
                'event_name': sess.event.name,
                'starts_at': sess.starts_at.isoformat(),
                'ends_at': sess.ends_at.isoformat(),
                'status': sess.status,
            })

        result = []
        for sp in spaces:
            sp_conflicts = conflicts_by_space.get(sp.id, [])
            result.append({
                'id': sp.id,
                'name': sp.name,
                'capacity': sp.capacity,
                'is_available': len(sp_conflicts) == 0,
                'conflicts': sp_conflicts,
            })

        return Response(result, status=status.HTTP_200_OK)


@extend_schema(
    responses={200: EventStaffSerializer},
    description="Accept a staff invite using an invite token.",
    tags=["Event Staff"],
)
class EventStaffAcceptInviteView(generics.GenericAPIView):
    """Accept a staff invite by token"""
    permission_classes = [IsAuthenticated]
    throttle_scope = "staff_accept_invite"

    def post(self, request, *args, **kwargs):
        token = request.data.get('token', '')

        if not token:
            raise ValidationError({"token": "Invite token is required."})

        # Hash the token
        token_hash = _hash_invite_token(token)

        # Find the EventStaff record
        try:
            staff = EventStaff.objects.get(
                invite_token_hash=token_hash,
                status=EventStaff.Status.INVITED
            )
        except EventStaff.DoesNotExist:
            raise ValidationError({"token": "Invalid or expired invite token."})

        # Check if invite has expired
        if staff.expires_at and staff.expires_at < timezone.now():
            raise ValidationError({"token": "This invite has expired."})

        # Check if the email matches the user's email (security: prevent transferring invites)
        if staff.email.lower() != request.user.email.lower():
            raise ValidationError({"email": "This invite was not sent to your email address."})

        # Check if user's role allows staff assignment (don't override existing roles)
        # Allow CUSTOMER or STAFF to accept; ORGANIZER and ADMIN shouldn't need staff invites
        if request.user.role not in (User.Role.CUSTOMER, User.Role.STAFF):
            raise PermissionDenied("You cannot accept a staff invite with your current role.")

        # Update EventStaff record
        staff.user = request.user
        staff.status = EventStaff.Status.ACTIVE
        staff.accepted_at = timezone.now()
        staff.invite_token_hash = None  # Clear token hash after acceptance
        staff.save()

        # Update user role to STAFF if not already
        if request.user.role != User.Role.STAFF:
            request.user.role = User.Role.STAFF
            request.user.save()

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.STAFF_ACCEPTED,
            actor=request.user,
            target_type='event_staff',
            target_id=staff.id,
            metadata={
                'event_id': staff.event.id,
                'event_name': staff.event.name,
            },
            ip_address=self._get_client_ip(),
        )

        return Response(
            EventStaffSerializer(staff).data,
            status=status.HTTP_200_OK
        )

    def _get_client_ip(self):
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return self.request.META.get('REMOTE_ADDR')


def _get_owned_venue(user, venue_id):
    venue = get_object_or_404(Venue, pk=venue_id)
    if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
        return venue
    try:
        organizer = user.organizer_profile
    except Organizer.DoesNotExist:
        raise PermissionDenied("You must have an organizer profile to manage venues.")
    if venue.organizer_id != organizer.id:
        raise PermissionDenied("You do not have permission to manage this venue.")
    return venue


class OrganizerVenueCreateView(generics.ListCreateAPIView):
    """List organizer's own venues or create a new venue owned by the organizer."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
            return Venue.objects.all().order_by("id")
        try:
            organizer = user.organizer_profile
        except Organizer.DoesNotExist:
            return Venue.objects.none()
        return Venue.objects.filter(organizer=organizer).order_by("id")

    def perform_create(self, serializer):
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create venues.")
        serializer.save(organizer=organizer)


class OrganizerVenueUpdateView(generics.UpdateAPIView):
    """Allow organizers to update their own venue details."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer
    queryset = Venue.objects.all()
    lookup_url_kwarg = 'venue_id'

    def get_object(self):
        return _get_owned_venue(self.request.user, self.kwargs[self.lookup_url_kwarg])


class OrganizerVenueSpaceCreateView(APIView):
    """Allow organizers to add a space to their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id):
        venue = _get_owned_venue(request.user, venue_id)
        data = dict(request.data)
        data['venue'] = venue.id
        serializer = VenueSpaceSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        space = serializer.save()
        return Response(VenueSpaceSerializer(space).data, status=status.HTTP_201_CREATED)


class OrganizerVenueSpaceUpdateView(APIView):
    """Allow organizers to update a space on their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)
        serializer = VenueSpaceSerializer(space, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class OrganizerSpaceGenerateSeatsView(APIView):
    """Automatically generate physical Seat records for a reserved-seating VenueSpace."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        try:
            rows = int(request.data.get('rows', 0))
            seats_per_row = int(request.data.get('seats_per_row', 0))
            start_number = int(request.data.get('start_number', 1))
        except (TypeError, ValueError):
            raise ValidationError({'detail': 'rows, seats_per_row, and start_number must be integers.'})

        start_row = str(request.data.get('start_row', 'A')).strip().upper() or 'A'
        raw_category = request.data.get('category')
        category = str(raw_category).strip() if raw_category is not None else ''
        if not category:
            category = 'Standard'
        if rows < 1 or rows > 50:
            raise ValidationError({'rows': 'Rows must be between 1 and 50.'})
        if seats_per_row < 1 or seats_per_row > 100:
            raise ValidationError({'seats_per_row': 'Seats per row must be between 1 and 100.'})
        if start_number < 1:
            raise ValidationError({'start_number': 'Starting seat number must be at least 1.'})
        if len(start_row) != 1 or not ('A' <= start_row <= 'Z'):
            raise ValidationError({'start_row': 'Starting row must be a single letter A-Z.'})

        total_requested = rows * seats_per_row
        existing_space_count = space.seats.count()
        if existing_space_count + total_requested > space.capacity:
            raise ValidationError({
                'detail': f'Generating {total_requested} seats would exceed space capacity ({space.capacity}). Current seats: {existing_space_count}.'
            })

        existing_venue_seats = set(
            Seat.objects.filter(venue=venue).values_list('row', 'number')
        )

        seats_to_create = []
        base_ord = ord(start_row)
        for r in range(rows):
            row_idx = base_ord - ord('A') + r
            if row_idx < 26:
                row_label = chr(ord('A') + row_idx)
            else:
                first = chr(ord('A') + (row_idx // 26) - 1)
                second = chr(ord('A') + (row_idx % 26))
                row_label = f'{first}{second}'

            for s in range(seats_per_row):
                seat_num = start_number + s
                if (row_label, seat_num) not in existing_venue_seats:
                    seats_to_create.append(
                        Seat(
                            venue=venue,
                            space=space,
                            row=row_label,
                            number=seat_num,
                            category=category,
                        )
                    )
                    existing_venue_seats.add((row_label, seat_num))

        with transaction.atomic():
            Seat.objects.bulk_create(seats_to_create)

        return Response(
            {
                'created_count': len(seats_to_create),
                'total_space_seats': space.seats.count(),
            },
            status=status.HTTP_201_CREATED,
        )


class OrganizerSpaceBulkAssignCategoryView(APIView):
    """Assign a permanent venue-level category to selected physical seats in a space."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        seat_ids = request.data.get('seat_ids')
        category = str(request.data.get('category', '')).strip()
        if not isinstance(seat_ids, list) or not seat_ids:
            raise ValidationError({'seat_ids': 'Provide a non-empty list of seat IDs.'})
        if not category:
            raise ValidationError({'category': 'Category name cannot be blank.'})

        updated = Seat.objects.filter(id__in=seat_ids, space=space).update(category=category)
        return Response({'updated_count': updated, 'category': category}, status=status.HTTP_200_OK)


class OrganizerVenueSpaceAvailabilityView(APIView):
    """Check availability of all active spaces in a venue for a given [starts_at, ends_at) interval."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def get(self, request):
        venue_id = request.query_params.get('venue_id')
        starts_at_raw = request.query_params.get('starts_at')
        ends_at_raw = request.query_params.get('ends_at')

        if not venue_id or not starts_at_raw or not ends_at_raw:
            raise ValidationError({'detail': 'venue_id, starts_at, and ends_at are required.'})

        from django.utils.dateparse import parse_datetime
        starts_at = parse_datetime(starts_at_raw)
        ends_at = parse_datetime(ends_at_raw)
        if not starts_at or not ends_at:
            raise ValidationError({'detail': 'Invalid ISO datetime format for starts_at or ends_at.'})
        if timezone.is_naive(starts_at):
            starts_at = timezone.make_aware(starts_at)
        if timezone.is_naive(ends_at):
            ends_at = timezone.make_aware(ends_at)
        if ends_at <= starts_at:
            raise ValidationError({'ends_at': 'ends_at must be after starts_at.'})

        spaces = VenueSpace.objects.filter(venue_id=venue_id, is_active=True).order_by('name')
        conflicting_sessions = (
            EventSession.objects.filter(
                space__venue_id=venue_id,
                starts_at__lt=ends_at,
                ends_at__gt=starts_at,
            )
            .exclude(status=EventSession.Status.CANCELLED)
            .exclude(event__status=Event.Status.CANCELLED)
            .select_related('event')
        )

        conflicts_by_space = {}
        for sess in conflicting_sessions:
            conflicts_by_space.setdefault(sess.space_id, []).append({
                'session_id': sess.id,
                'event_id': sess.event_id,
                'event_name': sess.event.name,
                'starts_at': sess.starts_at.isoformat(),
                'ends_at': sess.ends_at.isoformat(),
                'status': sess.status,
            })

        result = []
        for sp in spaces:
            sp_conflicts = conflicts_by_space.get(sp.id, [])
            result.append({
                'id': sp.id,
                'name': sp.name,
                'capacity': sp.capacity,
                'is_available': len(sp_conflicts) == 0,
                'conflicts': sp_conflicts,
            })

        return Response(result, status=status.HTTP_200_OK)


@extend_schema(
    responses={200: EventStaffSerializer(many=True)},
    description="List staff assigned to an event. Event organizer or admin only.",
    tags=["Event Staff"],
)
class EventStaffListView(generics.ListAPIView):
    """List staff for an event"""
    permission_classes = [IsAuthenticated, IsEventOrganizerOrAdmin]
    serializer_class = EventStaffSerializer
    throttle_scope = "event_browsing"
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['status', 'role']
    ordering_fields = ['created_at', 'status', 'email']
    ordering = ['-created_at']

    def get_queryset(self):
        event_id = self.kwargs.get('event_id')
        try:
            event = Event.objects.get(id=event_id)
        except Event.DoesNotExist:
            return EventStaff.objects.none()

        # Check permission
        self.check_object_permissions(self.request, event)

        return EventStaff.objects.filter(event=event).select_related('user', 'invited_by').order_by('-created_at')


@extend_schema(
    responses={204: None},
    description="Revoke staff access to an event. Event organizer or admin only.",
    tags=["Event Staff"],
)
class EventStaffRevokeView(generics.GenericAPIView):
    """Revoke a staff member's access to an event"""
    permission_classes = [IsAuthenticated, IsEventOrganizerOrAdmin]
    queryset = EventStaff.objects.all()
    throttle_scope = "staff_manage"

    def get_event(self):
        """Get the event and check permissions"""
        try:
            event = Event.objects.get(id=self.kwargs['event_id'])
        except Event.DoesNotExist:
            raise NotFound("Event not found.")

        self.check_object_permissions(self.request, event)
        return event

    def get_object(self):
        """Get the EventStaff object"""
        event = self.get_event()
        try:
            return EventStaff.objects.get(id=self.kwargs['staff_id'], event=event)
        except EventStaff.DoesNotExist:
            raise NotFound("Staff assignment not found.")

    def post(self, request, *args, **kwargs):
        staff = self.get_object()

        # Check if already revoked
        if staff.status == EventStaff.Status.REVOKED:
            raise ValidationError("This staff member is already revoked.")

        # Revoke the assignment
        staff.status = EventStaff.Status.REVOKED
        staff.revoked_at = timezone.now()
        staff.save()

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.STAFF_REVOKED,
            actor=request.user,
            target_type='event_staff',
            target_id=staff.id,
            metadata={
                'event_id': staff.event.id,
                'event_name': staff.event.name,
                'staff_email': staff.email,
            },
            ip_address=self._get_client_ip(),
        )

        return Response(status=status.HTTP_204_NO_CONTENT)

    def _get_client_ip(self):
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return self.request.META.get('REMOTE_ADDR')


def _get_owned_venue(user, venue_id):
    venue = get_object_or_404(Venue, pk=venue_id)
    if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
        return venue
    try:
        organizer = user.organizer_profile
    except Organizer.DoesNotExist:
        raise PermissionDenied("You must have an organizer profile to manage venues.")
    if venue.organizer_id != organizer.id:
        raise PermissionDenied("You do not have permission to manage this venue.")
    return venue


class OrganizerVenueCreateView(generics.ListCreateAPIView):
    """List organizer's own venues or create a new venue owned by the organizer."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff or user.role == User.Role.ADMIN:
            return Venue.objects.all().order_by("id")
        try:
            organizer = user.organizer_profile
        except Organizer.DoesNotExist:
            return Venue.objects.none()
        return Venue.objects.filter(organizer=organizer).order_by("id")

    def perform_create(self, serializer):
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create venues.")
        serializer.save(organizer=organizer)


class OrganizerVenueUpdateView(generics.UpdateAPIView):
    """Allow organizers to update their own venue details."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = VenueSerializer
    queryset = Venue.objects.all()
    lookup_url_kwarg = 'venue_id'

    def get_object(self):
        return _get_owned_venue(self.request.user, self.kwargs[self.lookup_url_kwarg])


class OrganizerVenueSpaceCreateView(APIView):
    """Allow organizers to add a space to their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id):
        venue = _get_owned_venue(request.user, venue_id)
        data = dict(request.data)
        data['venue'] = venue.id
        serializer = VenueSpaceSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        space = serializer.save()
        return Response(VenueSpaceSerializer(space).data, status=status.HTTP_201_CREATED)


class OrganizerVenueSpaceUpdateView(APIView):
    """Allow organizers to update a space on their own venue."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)
        serializer = VenueSpaceSerializer(space, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class OrganizerSpaceGenerateSeatsView(APIView):
    """Automatically generate physical Seat records for a reserved-seating VenueSpace."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def post(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        try:
            rows = int(request.data.get('rows', 0))
            seats_per_row = int(request.data.get('seats_per_row', 0))
            start_number = int(request.data.get('start_number', 1))
        except (TypeError, ValueError):
            raise ValidationError({'detail': 'rows, seats_per_row, and start_number must be integers.'})

        start_row = str(request.data.get('start_row', 'A')).strip().upper() or 'A'
        raw_category = request.data.get('category')
        category = str(raw_category).strip() if raw_category is not None else ''
        if not category:
            category = 'Standard'
        if rows < 1 or rows > 50:
            raise ValidationError({'rows': 'Rows must be between 1 and 50.'})
        if seats_per_row < 1 or seats_per_row > 100:
            raise ValidationError({'seats_per_row': 'Seats per row must be between 1 and 100.'})
        if start_number < 1:
            raise ValidationError({'start_number': 'Starting seat number must be at least 1.'})
        if len(start_row) != 1 or not ('A' <= start_row <= 'Z'):
            raise ValidationError({'start_row': 'Starting row must be a single letter A-Z.'})

        total_requested = rows * seats_per_row
        existing_space_count = space.seats.count()
        if existing_space_count + total_requested > space.capacity:
            raise ValidationError({
                'detail': f'Generating {total_requested} seats would exceed space capacity ({space.capacity}). Current seats: {existing_space_count}.'
            })

        existing_venue_seats = set(
            Seat.objects.filter(venue=venue).values_list('row', 'number')
        )

        seats_to_create = []
        base_ord = ord(start_row)
        for r in range(rows):
            row_idx = base_ord - ord('A') + r
            if row_idx < 26:
                row_label = chr(ord('A') + row_idx)
            else:
                first = chr(ord('A') + (row_idx // 26) - 1)
                second = chr(ord('A') + (row_idx % 26))
                row_label = f'{first}{second}'

            for s in range(seats_per_row):
                seat_num = start_number + s
                if (row_label, seat_num) not in existing_venue_seats:
                    seats_to_create.append(
                        Seat(
                            venue=venue,
                            space=space,
                            row=row_label,
                            number=seat_num,
                            category=category,
                        )
                    )
                    existing_venue_seats.add((row_label, seat_num))

        with transaction.atomic():
            Seat.objects.bulk_create(seats_to_create)

        return Response(
            {
                'created_count': len(seats_to_create),
                'total_space_seats': space.seats.count(),
            },
            status=status.HTTP_201_CREATED,
        )


class OrganizerSpaceBulkAssignCategoryView(APIView):
    """Assign a permanent venue-level category to selected physical seats in a space."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def patch(self, request, venue_id, space_id):
        venue = _get_owned_venue(request.user, venue_id)
        space = get_object_or_404(VenueSpace, pk=space_id, venue=venue)

        seat_ids = request.data.get('seat_ids')
        category = str(request.data.get('category', '')).strip()
        if not isinstance(seat_ids, list) or not seat_ids:
            raise ValidationError({'seat_ids': 'Provide a non-empty list of seat IDs.'})
        if not category:
            raise ValidationError({'category': 'Category name cannot be blank.'})

        updated = Seat.objects.filter(id__in=seat_ids, space=space).update(category=category)
        return Response({'updated_count': updated, 'category': category}, status=status.HTTP_200_OK)


class OrganizerVenueSpaceAvailabilityView(APIView):
    """Check availability of all active spaces in a venue for a given [starts_at, ends_at) interval."""
    permission_classes = [IsAuthenticated, IsOrganizerRole]

    def get(self, request):
        venue_id = request.query_params.get('venue_id')
        starts_at_raw = request.query_params.get('starts_at')
        ends_at_raw = request.query_params.get('ends_at')

        if not venue_id or not starts_at_raw or not ends_at_raw:
            raise ValidationError({'detail': 'venue_id, starts_at, and ends_at are required.'})

        from django.utils.dateparse import parse_datetime
        starts_at = parse_datetime(starts_at_raw)
        ends_at = parse_datetime(ends_at_raw)
        if not starts_at or not ends_at:
            raise ValidationError({'detail': 'Invalid ISO datetime format for starts_at or ends_at.'})
        if timezone.is_naive(starts_at):
            starts_at = timezone.make_aware(starts_at)
        if timezone.is_naive(ends_at):
            ends_at = timezone.make_aware(ends_at)
        if ends_at <= starts_at:
            raise ValidationError({'ends_at': 'ends_at must be after starts_at.'})

        spaces = VenueSpace.objects.filter(venue_id=venue_id, is_active=True).order_by('name')
        conflicting_sessions = (
            EventSession.objects.filter(
                space__venue_id=venue_id,
                starts_at__lt=ends_at,
                ends_at__gt=starts_at,
            )
            .exclude(status=EventSession.Status.CANCELLED)
            .exclude(event__status=Event.Status.CANCELLED)
            .select_related('event')
        )

        conflicts_by_space = {}
        for sess in conflicting_sessions:
            conflicts_by_space.setdefault(sess.space_id, []).append({
                'session_id': sess.id,
                'event_id': sess.event_id,
                'event_name': sess.event.name,
                'starts_at': sess.starts_at.isoformat(),
                'ends_at': sess.ends_at.isoformat(),
                'status': sess.status,
            })

        result = []
        for sp in spaces:
            sp_conflicts = conflicts_by_space.get(sp.id, [])
            result.append({
                'id': sp.id,
                'name': sp.name,
                'capacity': sp.capacity,
                'is_available': len(sp_conflicts) == 0,
                'conflicts': sp_conflicts,
            })

        return Response(result, status=status.HTTP_200_OK)
