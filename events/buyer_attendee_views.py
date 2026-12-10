"""
Event Buyer & Attendee Management System

Provides organizer-specific endpoints for:
- Event dashboard statistics
- Buyers list with search, filters, pagination, CSV export
- Individual buyer record scoped to event
- Attendees list with search and filters

Supports both legacy (BookingItem) and session-based (SessionBookingItem) booking relationships.
"""

from decimal import Decimal
from datetime import datetime

from django.db.models import (
    Count, Q, Sum, F, Case, When, ExpressionWrapper, DecimalField, OuterRef, Subquery, Exists
)
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.http import HttpResponse
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied, NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiTypes
import csv

from events.models import Event, EventSession
from bookings.models import (
    Booking, BookingItem, Payment, Refund, Ticket,
    SessionBookingItem, SessionSeat
)
from core.permissions import IsEventOrganizerOrAdmin


ZERO = Decimal("0.00")
MONEY = DecimalField(max_digits=12, decimal_places=2)


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


def session_line_total():
    """Calculate session booking item total (price_snapshot or price * quantity)"""
    return Case(
        When(price_snapshot__gt=0, then=F("price_snapshot")),
        default=ExpressionWrapper(F("price") * F("quantity"), output_field=MONEY),
        output_field=MONEY,
    )


# ============================================================================
# Event Dashboard Statistics
# ============================================================================

@extend_schema(
    parameters=[
        OpenApiParameter(name='event_id', type=OpenApiTypes.INT, location='path'),
    ],
    responses={200: {
        "type": "object",
        "properties": {
            "total_bookings": {"type": "integer"},
            "unique_buyers": {"type": "integer"},
            "tickets_sold": {"type": "integer"},
            "successful_revenue": {"type": "string"},
            "pending_payments": {"type": "string"},
            "refunded_bookings": {"type": "integer"},
            "checked_in_tickets": {"type": "integer"},
        },
    }},
    description="Event dashboard statistics (organizer only).",
    tags=["Organizer Event Dashboard"],
)
class EventDashboardStatsView(APIView):
    """Event dashboard statistics with real database values"""
    permission_classes = [IsAuthenticated, IsEventOrganizerOrAdmin]

    def get(self, request, event_id):
        try:
            event = Event.objects.select_related('organizer').get(id=event_id)
        except Event.DoesNotExist:
            raise NotFound("Event not found.")

        # Check permission
        if event.organizer.user != request.user and request.user.role != 'admin':
            raise PermissionDenied("You do not have access to this event.")

        # Get all bookings for this event (both legacy and session-based)
        bookings = Booking.objects.filter(
            Q(items__event_seat__event=event) | Q(session_items__session_seat__session__event=event)
        ).distinct()

        # Count unique buyers (distinct users)
        unique_buyers = bookings.values('user').distinct().count()

        # Count total bookings
        total_bookings = bookings.count()

        # Count tickets sold (sum of BookingItem count + SessionBookingItem quantity)
        legacy_tickets = BookingItem.objects.filter(
            event_seat__event=event,
            booking__in=bookings
        ).aggregate(count=Count('id'))['count'] or 0

        session_tickets = SessionBookingItem.objects.filter(
            session_seat__session__event=event,
            booking__in=bookings
        ).aggregate(count=Sum('quantity'))['count'] or 0

        tickets_sold = legacy_tickets + session_tickets

        # Calculate successful revenue (confirmed bookings with succeeded payments)
        paid_bookings = bookings.filter(
            status=Booking.Status.CONFIRMED,
            payments__status=Payment.Status.SUCCEEDED
        ).distinct()

        paid_ids = paid_bookings.values('id')

        legacy_revenue = BookingItem.objects.filter(
            booking_id__in=paid_ids,
            event_seat__event=event
        ).aggregate(total=Sum('price'))['total'] or ZERO

        session_revenue = SessionBookingItem.objects.filter(
            booking_id__in=paid_ids,
            session_seat__session__event=event
        ).aggregate(total=Sum(session_line_total()))['total'] or ZERO

        # Subtract processed refunds
        refunded_amount = Refund.objects.filter(
            booking_id__in=paid_ids,
            status=Refund.Status.PROCESSED
        ).aggregate(total=Sum('amount'))['total'] or ZERO

        successful_revenue = legacy_revenue + session_revenue - refunded_amount

        # Pending payments
        pending_amount = Payment.objects.filter(
            booking__in=bookings,
            status=Payment.Status.PENDING
        ).aggregate(total=Sum('amount'))['total'] or ZERO

        # Refunded bookings
        refunded_bookings = bookings.filter(status=Booking.Status.REFUNDED).count()

        # Checked-in tickets
        checked_in_tickets = Ticket.objects.filter(
            Q(booking_item__event_seat__event=event) | Q(session_booking_item__session_seat__session__event=event),
            status=Ticket.Status.USED
        ).count()

        return Response({
            "total_bookings": total_bookings,
            "unique_buyers": unique_buyers,
            "tickets_sold": tickets_sold,
            "successful_revenue": str(successful_revenue),
            "pending_payments": str(pending_amount),
            "refunded_bookings": refunded_bookings,
            "checked_in_tickets": checked_in_tickets,
        })


# ============================================================================
# Buyers List
# ============================================================================

@extend_schema(
    parameters=[
        OpenApiParameter(name='event_id', type=OpenApiTypes.INT, location='path'),
        OpenApiParameter(name='search', type=OpenApiTypes.STR, description='Search by name, email, booking ID'),
        OpenApiParameter(name='session', type=OpenApiTypes.INT, description='Filter by session ID'),
        OpenApiParameter(name='payment_status', type=OpenApiTypes.STR, description='Filter by payment status'),
        OpenApiParameter(name='booking_date_from', type=OpenApiTypes.DATE, description='Filter bookings from date'),
        OpenApiParameter(name='booking_date_to', type=OpenApiTypes.DATE, description='Filter bookings to date'),
        OpenApiParameter(name='check_in_status', type=OpenApiTypes.STR, description='Filter by check-in status (checked_in, not_checked_in)'),
        OpenApiParameter(name='export', type=OpenApiTypes.STR, description='Set to "csv" for CSV export'),
    ],
    responses={200: {
        "type": "object",
        "properties": {
            "count": {"type": "integer"},
            "next": {"type": "string", "nullable": True},
            "previous": {"type": "string", "nullable": True},
            "results": {"type": "array", "items": {"type": "object"}},
        },
    }},
    description="List buyers for an event with search, filters, pagination, and CSV export (organizer only).",
    tags=["Organizer Event Buyers"],
)
class EventBuyersListView(APIView):
    """List buyers for an event with search, filters, pagination, and CSV export"""
    permission_classes = [IsAuthenticated, IsEventOrganizerOrAdmin]
    pagination_class = StandardResultsSetPagination

    def get(self, request, event_id):
        try:
            event = Event.objects.select_related('organizer').get(id=event_id)
        except Event.DoesNotExist:
            raise NotFound("Event not found.")

        # Check permission
        if event.organizer.user != request.user and request.user.role != 'admin':
            raise PermissionDenied("You do not have access to this event.")

        # Get all bookings for this event
        bookings = Booking.objects.filter(
            Q(items__event_seat__event=event) | Q(session_items__session_seat__session__event=event)
        ).distinct().select_related('user')

        # Apply search
        search = request.query_params.get('search')
        if search:
            bookings = bookings.filter(
                Q(user__first_name__icontains=search) |
                Q(user__last_name__icontains=search) |
                Q(user__email__icontains=search) |
                Q(id__icontains=search)
            )

        # Apply session filter
        session_id = request.query_params.get('session')
        if session_id:
            try:
                session = EventSession.objects.get(id=session_id, event=event)
                bookings = bookings.filter(
                    Q(items__event_seat__event=event) | Q(session_items__session_seat__session=session)
                ).distinct()
            except EventSession.DoesNotExist:
                pass  # Invalid session ID, ignore filter

        # Apply payment status filter
        payment_status = request.query_params.get('payment_status')
        if payment_status:
            if payment_status == 'succeeded':
                bookings = bookings.filter(payments__status=Payment.Status.SUCCEEDED)
            elif payment_status == 'pending':
                bookings = bookings.filter(payments__status=Payment.Status.PENDING)
            elif payment_status == 'failed':
                bookings = bookings.filter(payments__status=Payment.Status.FAILED)

        # Apply booking date filter
        booking_date_from = request.query_params.get('booking_date_from')
        booking_date_to = request.query_params.get('booking_date_to')
        if booking_date_from:
            bookings = bookings.filter(created_at__gte=booking_date_from)
        if booking_date_to:
            bookings = bookings.filter(created_at__lte=booking_date_to)

        # Check for CSV export
        export_format = request.query_params.get('export')
        if export_format == 'csv':
            return self._export_csv(bookings, event)

        # Build results
        results = []
        for booking in bookings:
            # Get tickets count for this booking
            legacy_items = booking.items.filter(event_seat__event=event)
            session_items = booking.session_items.filter(session_seat__session__event=event)
            tickets_purchased = legacy_items.count() + (
                session_items.aggregate(total=Sum('quantity'))['total'] or 0
            )

            # Get ticket categories and seat details for this event's items
            ticket_categories = []
            seat_numbers = []
            for item in legacy_items.select_related(
                'event_seat__seat', 'event_seat__ticket_tier'
            ):
                tier = item.event_seat.ticket_tier
                ticket_categories.append(tier.name if tier else 'Standard')
                seat = item.event_seat.seat
                seat_numbers.append(f"{seat.row}{seat.number}")
            for item in session_items.select_related(
                'session_seat__seat', 'session_seat__tier'
            ):
                tier = item.session_seat.tier
                ticket_categories.append(tier.name if tier else 'Standard')
                seat = item.session_seat.seat
                seat_numbers.append(f"{seat.row}{seat.number}")

            # Get total amount for this event's items
            legacy_amount = booking.items.filter(event_seat__event=event).aggregate(
                total=Sum('price')
            )['total'] or ZERO
            session_amount = booking.session_items.filter(session_seat__session__event=event).aggregate(
                total=Sum(session_line_total())
            )['total'] or ZERO
            total_amount = legacy_amount + session_amount

            # Get payment status
            payment = booking.payments.first()
            payment_status_display = payment.status if payment else None

            # Get check-in summary
            checked_in_count = Ticket.objects.filter(
                Q(booking_item__booking=booking, booking_item__event_seat__event=event) |
                Q(session_booking_item__booking=booking, session_booking_item__session_seat__session__event=event),
                status=Ticket.Status.USED
            ).count()

            user = booking.user
            buyer_name = f"{user.first_name} {user.last_name}".strip() or user.username

            results.append({
                "buyer_id": user.id,
                "buyer_name": buyer_name,
                "email": user.email,
                "phone": getattr(user, 'phone', ''),  # If User model has phone field
                "booking_id": booking.id,
                "booking_date": booking.created_at.isoformat(),
                "tickets_purchased": tickets_purchased,
                "ticket_categories": ticket_categories,
                "seat_numbers": seat_numbers,
                "total_amount": str(total_amount),
                "payment_status": payment_status_display,
                "check_in_summary": f"{checked_in_count}/{tickets_purchased} checked in",
            })

        # Apply pagination
        paginator = self.pagination_class()
        paginated_results = paginator.paginate_queryset(results, request)
        return paginator.get_paginated_response(paginated_results)

    def _export_csv(self, bookings, event):
        """Export buyers data as CSV"""
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="buyers_{event.id}_{datetime.now().strftime("%Y%m%d")}.csv"'

        writer = csv.writer(response)
        writer.writerow([
            'Buyer Name', 'Email', 'Phone', 'Booking ID', 'Booking Date',
            'Tickets Purchased', 'Total Amount', 'Payment Status', 'Check-in Summary'
        ])

        for booking in bookings:
            user = booking.user
            buyer_name = f"{user.first_name} {user.last_name}".strip() or user.username

            legacy_items = booking.items.filter(event_seat__event=event).count()
            session_items = booking.session_items.filter(session_seat__session__event=event).aggregate(
                total=Sum('quantity')
            )['total'] or 0
            tickets_purchased = legacy_items + session_items

            legacy_amount = booking.items.filter(event_seat__event=event).aggregate(
                total=Sum('price')
            )['total'] or ZERO
            session_amount = booking.session_items.filter(session_seat__session__event=event).aggregate(
                total=Sum(session_line_total())
            )['total'] or ZERO
            total_amount = legacy_amount + session_amount

            payment = booking.payments.first()
            payment_status_display = payment.status if payment else 'N/A'

            checked_in_count = Ticket.objects.filter(
                Q(booking_item__booking=booking, booking_item__event_seat__event=event) |
                Q(session_booking_item__booking=booking, session_booking_item__session_seat__session__event=event),
                status=Ticket.Status.USED
            ).count()

            writer.writerow([
                buyer_name,
                user.email,
                getattr(user, 'phone', ''),
                booking.id,
                booking.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                tickets_purchased,
                str(total_amount),
                payment_status_display,
                f"{checked_in_count}/{tickets_purchased} checked in"
            ])

        return response


# ============================================================================
# Individual Buyer Record
# ============================================================================

@extend_schema(
    parameters=[
        OpenApiParameter(name='event_id', type=OpenApiTypes.INT, location='path'),
        OpenApiParameter(name='buyer_id', type=OpenApiTypes.INT, location='path'),
    ],
    responses={200: {
        "type": "object",
        "properties": {
            "buyer_details": {"type": "object"},
            "bookings": {"type": "array", "items": {"type": "object"}},
        },
    }},
    description="Individual buyer record scoped to event (organizer only).",
    tags=["Organizer Event Buyers"],
)
class EventBuyerDetailView(APIView):
    """Individual buyer record scoped to event"""
    permission_classes = [IsAuthenticated, IsEventOrganizerOrAdmin]

    def get(self, request, event_id, buyer_id):
        try:
            event = Event.objects.select_related('organizer').get(id=event_id)
        except Event.DoesNotExist:
            raise NotFound("Event not found.")

        # Check permission
        if event.organizer.user != request.user and request.user.role != 'admin':
            raise PermissionDenied("You do not have access to this event.")

        from django.contrib.auth import get_user_model
        User = get_user_model()

        try:
            buyer = User.objects.get(id=buyer_id)
        except User.DoesNotExist:
            raise NotFound("Buyer not found.")

        # Get all bookings by this buyer for this event
        bookings = Booking.objects.filter(
            user=buyer
        ).filter(
            Q(items__event_seat__event=event) | Q(session_items__session_seat__session__event=event)
        ).distinct().prefetch_related(
            'items__event_seat__event',
            'items__event_seat__seat',
            'items__event_seat__ticket_tier',
            'session_items__session_seat__session__event',
            'session_items__session_seat__seat',
            'session_items__session_seat__tier',
            'payments',
            'refunds'
        )

        if not bookings.exists():
            raise NotFound("No bookings found for this buyer for this event.")

        # Buyer details
        buyer_details = {
            "buyer_id": buyer.id,
            "buyer_name": f"{buyer.first_name} {buyer.last_name}".strip() or buyer.username,
            "email": buyer.email,
            "phone": getattr(buyer, 'phone', ''),
        }

        # Build booking details
        booking_details = []
        for booking in bookings:
            # Get event sessions
            sessions = set()
            for item in booking.items.filter(event_seat__event=event):
                sessions.add(item.event_seat.event.name)
            for item in booking.session_items.filter(session_seat__session__event=event):
                sessions.add(item.session_seat.session.event.name)

            # Get ticket quantities and categories
            legacy_items = booking.items.filter(event_seat__event=event)
            session_items = booking.session_items.filter(session_seat__session__event=event)

            tickets_info = []
            for item in legacy_items:
                tickets_info.append({
                    "type": "legacy",
                    "category": item.event_seat.ticket_tier.name if item.event_seat.ticket_tier else "Standard",
                    "seat": f"{item.event_seat.seat.row}{item.event_seat.seat.number}",
                    "price": str(item.price),
                })
            for item in session_items:
                quantity = item.quantity or 1
                tickets_info.append({
                    "type": "session",
                    "category": item.session_seat.tier.name if item.session_seat.tier else "Standard",
                    "seat": f"{item.session_seat.seat.row}{item.session_seat.seat.number}",
                    "quantity": quantity,
                    "price": str(item.price_snapshot if item.price_snapshot else item.price),
                })

            # Calculate total amount for this event
            legacy_amount = legacy_items.aggregate(total=Sum('price'))['total'] or ZERO
            session_amount = session_items.aggregate(total=Sum(session_line_total()))['total'] or ZERO
            total_amount = legacy_amount + session_amount

            # Payment details
            payment = booking.payments.first()
            payment_details = None
            if payment:
                payment_details = {
                    "status": payment.status,
                    "provider_reference": payment.provider_payment_id,
                    "amount_paid": str(payment.amount),
                    "created_at": payment.created_at.isoformat(),
                }

            # Refund details
            refund = booking.refunds.filter(status=Refund.Status.PROCESSED).first()
            refund_details = None
            if refund:
                refund_details = {
                    "status": refund.status,
                    "amount": str(refund.amount),
                    "processed_at": refund.processed_at.isoformat() if refund.processed_at else None,
                }

            # Ticket details
            ticket_details = []
            for item in legacy_items:
                ticket = Ticket.objects.filter(booking_item=item).first()
                if ticket:
                    ticket_details.append({
                        "ticket_id": ticket.id,
                        "ticket_number": ticket.ticket_number,
                        "qr_status": "ISSUED" if ticket.qr_code else "PENDING",
                        "category": item.event_seat.ticket_tier.name if item.event_seat.ticket_tier else "Standard",
                        "seat": f"{item.event_seat.seat.row}{item.event_seat.seat.number}",
                        "check_in_status": ticket.status,
                        "check_in_timestamp": ticket.used_at.isoformat() if ticket.used_at else None,
                    })
            for item in session_items:
                ticket = Ticket.objects.filter(session_booking_item=item).first()
                if ticket:
                    ticket_details.append({
                        "ticket_id": ticket.id,
                        "ticket_number": ticket.ticket_number,
                        "qr_status": "ISSUED" if ticket.qr_code else "PENDING",
                        "category": item.session_seat.tier.name if item.session_seat.tier else "Standard",
                        "seat": f"{item.session_seat.seat.row}{item.session_seat.seat.number}",
                        "check_in_status": ticket.status,
                        "check_in_timestamp": ticket.used_at.isoformat() if ticket.used_at else None,
                    })

            booking_details.append({
                "booking_id": booking.id,
                "booking_date": booking.created_at.isoformat(),
                "event_sessions": list(sessions),
                "ticket_quantities": len(tickets_info),
                "ticket_categories": [t['category'] for t in tickets_info],
                "seat_numbers": [t['seat'] for t in tickets_info],
                "total_amount": str(total_amount),
                "payment_details": payment_details,
                "refund_details": refund_details,
                "ticket_details": ticket_details,
            })

        return Response({
            "buyer_details": buyer_details,
            "bookings": booking_details,
        })


# ============================================================================
# Attendees List
# ============================================================================

@extend_schema(
    parameters=[
        OpenApiParameter(name='event_id', type=OpenApiTypes.INT, location='path'),
        OpenApiParameter(name='search', type=OpenApiTypes.STR, description='Search by attendee name, ticket ID'),
        OpenApiParameter(name='session', type=OpenApiTypes.INT, description='Filter by session ID'),
        OpenApiParameter(name='check_in_status', type=OpenApiTypes.STR, description='Filter by check-in status'),
    ],
    responses={200: {
        "type": "object",
        "properties": {
            "count": {"type": "integer"},
            "results": {"type": "array", "items": {"type": "object"}},
        },
    }},
    description="List attendees (tickets) for an event with search and filters (organizer only).",
    tags=["Organizer Event Attendees"],
)
class EventAttendeesListView(APIView):
    """List attendees (tickets) for an event with search and filters"""
    permission_classes = [IsAuthenticated, IsEventOrganizerOrAdmin]
    pagination_class = StandardResultsSetPagination

    def get(self, request, event_id):
        try:
            event = Event.objects.select_related('organizer').get(id=event_id)
        except Event.DoesNotExist:
            raise NotFound("Event not found.")

        # Check permission
        if event.organizer.user != request.user and request.user.role != 'admin':
            raise PermissionDenied("You do not have access to this event.")

        # Get all tickets for this event
        tickets = Ticket.objects.filter(
            Q(booking_item__event_seat__event=event) | Q(session_booking_item__session_seat__session__event=event)
        ).select_related(
            'booking_item__booking__user',
            'session_booking_item__booking__user',
            'booking_item__event_seat__seat',
            'session_booking_item__session_seat__seat',
        )

        # Apply search (by ticket number or buyer name)
        search = request.query_params.get('search')
        if search:
            tickets = tickets.filter(
                Q(ticket_number__icontains=search) |
                Q(booking_item__booking__user__first_name__icontains=search) |
                Q(booking_item__booking__user__last_name__icontains=search) |
                Q(session_booking_item__booking__user__first_name__icontains=search) |
                Q(session_booking_item__booking__user__last_name__icontains=search)
            )

        # Apply session filter
        session_id = request.query_params.get('session')
        if session_id:
            tickets = tickets.filter(
                Q(booking_item__event_seat__event=event) |
                Q(session_booking_item__session_seat__session_id=session_id)
            )

        # Apply check-in status filter
        check_in_status = request.query_params.get('check_in_status')
        if check_in_status == 'checked_in':
            tickets = tickets.filter(status=Ticket.Status.USED)
        elif check_in_status == 'not_checked_in':
            tickets = tickets.filter(status=Ticket.Status.ISSUED)

        # Build results
        results = []
        for ticket in tickets:
            # Determine booking and user from either legacy or session booking
            if ticket.booking_item:
                booking = ticket.booking_item.booking
                seat = ticket.booking_item.event_seat.seat
                session = None
            elif ticket.session_booking_item:
                booking = ticket.session_booking_item.booking
                seat = ticket.session_booking_item.session_seat.seat
                session = ticket.session_booking_item.session_seat.session
            else:
                continue

            user = booking.user
            buyer_name = f"{user.first_name} {user.last_name}".strip() or user.username

            # Get session label
            session_label = None
            if session:
                session_label = f"{session.event.name} - {timezone.localtime(session.starts_at).strftime('%Y-%m-%d %H:%M')}"

            # Note: Attendee name is not currently collected separately from buyer
            # We show the buyer name as the attendee name
            attendee_name = buyer_name

            results.append({
                "ticket_id": ticket.id,
                "ticket_number": ticket.ticket_number,
                "attendee_name": attendee_name,
                "buyer_name": buyer_name,
                "buyer_email": user.email,
                "booking_id": booking.id,
                "session": session_label,
                "seat": f"{seat.row}{seat.number}",
                "check_in_status": ticket.status,
                "check_in_timestamp": ticket.used_at.isoformat() if ticket.used_at else None,
                "qr_verification_status": "ISSUED" if ticket.qr_code else "PENDING",
            })

        # Apply pagination
        paginator = self.pagination_class()
        paginated_results = paginator.paginate_queryset(results, request)
        return paginator.get_paginated_response(paginated_results)
