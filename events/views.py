from django_filters.rest_framework import DjangoFilterBackend
from django.conf import settings
from django.db.models import Exists, OuterRef
from rest_framework import filters, viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from django.utils import timezone
from .models import Event, EventSeat, Seat, Venue, Organizer, EventStaff
from rest_framework import generics
from .filters import BoundedEventSearchFilter, EventFilter
from bookings.models import Booking, BookingItem, Hold
from drf_spectacular.utils import extend_schema

from .serializers import (
    EventSeatSerializer,
    EventSerializer,
    SeatSerializer,
    VenueSerializer,
    EventDetailSerializer,
    EventListSerializer,
    EventCreateUpdateSerializer,
    OrganizerSerializer,
    EventStaffSerializer,
)
from .cache import (
    CACHE_MISS,
    event_listing_cache_key,
    get_cached_response,
    seat_availability_cache_key,
    set_cached_response,
)
from core.permissions import IsOrganizerRole, IsEventOrganizer
from core.models import AuditLog

# ReadOnlyModelViewSet automatically provides the list and retrieve actions.
#  It does not provide create, update, or delete actions.
class EventViewSet(viewsets.ReadOnlyModelViewSet):
    # select_related("venue") fetches the related venue in the same SQL query using a join
    # Since our serializer reads venue.name, this helps avoid an extra database query for every event.
    queryset = Event.objects.select_related("venue").all()
    serializer_class = EventSerializer
    permission_classes = [AllowAny]
    throttle_scope = "event_browsing"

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


# creates a read-only API endpoint to fetch venue details 
# and see a organized list of all physical seats inside a specific venue
class VenueViewSet(viewsets.ReadOnlyModelViewSet): #it automatically allows users to view a list of all venues or view a single venue's details (using your VenueSerializer). 
    queryset = Venue.objects.all().order_by("id")
    serializer_class = VenueSerializer
    permission_classes = [AllowAny]
    throttle_scope = "event_browsing"

    @action(detail=True, methods=["get"])
    def seats(self, request, pk=None):
        venue = self.get_object()

        seats = Seat.objects.filter(
            venue=venue
        ).order_by("row", "number")

        page = self.paginate_queryset(seats)

        if page is not None:
            serializer = SeatSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = SeatSerializer(seats, many=True)
        return Response(serializer.data)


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
            event_id=event_id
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

        if not Event.objects.filter(pk=event_id).exists():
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

    def perform_create(self, serializer):
        # Check if user has organizer profile
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create events.")

        # Get venue
        try:
            venue = Venue.objects.get(id=serializer.validated_data['venue_id'])
        except Venue.DoesNotExist:
            raise ValidationError({"venue_id": "Venue not found."})

        # Create event
        event = serializer.save(
            organizer=organizer,
            venue=venue
        )

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.EVENT_CREATED,
            actor=self.request.user,
            target_type='event',
            target_id=event.id,
            metadata={
                'event_name': event.name,
                'venue_name': venue.name,
            },
            ip_address=self._get_client_ip(),
        )

    def _get_client_ip(self):
        """Extract client IP from request"""
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return self.request.META.get('REMOTE_ADDR')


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
        
        # Update venue if provided
        venue = event.venue
        if 'venue_id' in serializer.validated_data:
            try:
                venue = Venue.objects.get(id=serializer.validated_data['venue_id'])
            except Venue.DoesNotExist:
                raise ValidationError({"venue_id": "Venue not found."})

        serializer.save(venue=venue)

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

        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            return Event.objects.none()

        return Event.objects.filter(
            organizer=organizer
        ).select_related('organizer', 'venue').prefetch_related('ticket_tiers').order_by('-created_at')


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

        try:
            organizer = request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile.")

        # Get organizer's events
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
