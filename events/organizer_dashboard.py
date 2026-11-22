"""
Phase 4: Organizer Dashboard

Provides organizer-specific analytics and management endpoints:
- Event-specific statistics (bookings, revenue, tickets, staff)
- Attendee list with filtering and export
- Sales analytics by ticket tier
- Staff performance metrics
- Order export (CSV)
- Duplicate scan detection
"""

from decimal import Decimal
from datetime import datetime, time, timedelta

from django.db.models import Count, Q, Sum, F, Value, CharField
from django.db.models.functions import Cast, Coalesce
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError, PermissionDenied, NotFound
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema

from events.models import Event, Organizer, EventStaff, ScanLog, OrganizerApplication
from bookings.models import Booking, BookingItem, Payment, Ticket
from core.permissions import IsOrganizerRole, IsEventOrganizerOrAdmin
from core.models import AuditLog
from config.throttling import SafeScopedRateThrottle

User_model = None


def get_user_model():
    from django.contrib.auth import get_user_model
    return get_user_model()


@extend_schema(
    responses={200: {
        "type": "object",
        "properties": {
            "results": {
                "type": "array",
                "items": {"type": "object"},
            },
        },
    }},
    description="List organizer's events with key metrics.",
    tags=["Organizer Dashboard"],
)
class OrganizerEventListView(generics.ListAPIView):
    """List organizer's events with analytics"""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    throttle_scope = "organizer_dashboard"
    
    def get(self, request):
        try:
            organizer = request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile.")
        
        now = timezone.now()
        events = Event.objects.filter(organizer=organizer).order_by('-starts_at')
        
        results = []
        for event in events:
            # Get bookings for this event
            bookings = Booking.objects.filter(
                items__event_seat__event=event
            ).distinct()
            
            # Get revenue
            revenue = Payment.objects.filter(
                booking__items__event_seat__event=event,
                status=Payment.Status.SUCCEEDED,
                booking__status=Booking.Status.CONFIRMED,
            ).aggregate(total=Sum('amount'))
            
            # Get ticket stats
            tickets = Ticket.objects.filter(
                booking_item__event_seat__event=event
            ).aggregate(
                issued=Count('id', filter=Q(status=Ticket.Status.ISSUED)),
                used=Count('id', filter=Q(status=Ticket.Status.USED)),
                cancelled=Count('id', filter=Q(status=Ticket.Status.CANCELLED)),
            )
            
            # Get staff count
            staff = EventStaff.objects.filter(
                event=event,
                status=EventStaff.Status.ACTIVE
            ).count()
            
            # Get scan stats
            scans = ScanLog.objects.filter(event=event).aggregate(
                total=Count('id'),
                valid=Count('id', filter=Q(result=ScanLog.Result.VALID)),
                duplicate=Count('id', filter=Q(result=ScanLog.Result.DUPLICATE)),
            )
            
            results.append({
                "event_id": event.id,
                "event_name": event.name,
                "venue": event.venue.name,
                "status": "upcoming" if event.starts_at > now else "past",
                "starts_at": event.starts_at.isoformat(),
                "ends_at": event.ends_at.isoformat(),
                "bookings": {
                    "total": bookings.count(),
                    "confirmed": bookings.filter(status=Booking.Status.CONFIRMED).count(),
                    "cancelled": bookings.filter(status=Booking.Status.CANCELLED).count(),
                },
                "revenue": str(revenue['total'] or Decimal('0.00')),
                "tickets": tickets,
                "staff": staff,
                "scans": scans,
            })
        
        return Response({
            "count": len(results),
            "results": results,
        })


@extend_schema(
    responses={200: {
        "type": "object",
        "properties": {
            "results": {
                "type": "array",
                "items": {"type": "object"},
            },
        },
    }},
    description="List attendees for an event (organizer only).",
    tags=["Organizer Event Attendees"],
)
class OrganizerEventAttendeesView(APIView):
    """List attendees for an event"""
    permission_classes = [IsAuthenticated, IsEventOrganizerOrAdmin]
    throttle_scope = "organizer_dashboard"
    
    def get(self, request, event_id):
        try:
            event = Event.objects.select_related('organizer').get(id=event_id)
        except Event.DoesNotExist:
            raise NotFound("Event not found.")
        
        # Check permission
        if event.organizer.user != request.user and request.user.role != 'admin':
            raise PermissionDenied("You do not have access to this event.")
        
        # Get all attendees (customers with confirmed bookings)
        bookings = Booking.objects.filter(
            items__event_seat__event=event,
            status=Booking.Status.CONFIRMED
        ).select_related('user').distinct()
        
        # Apply filters
        search = request.query_params.get('search')
        if search:
            bookings = bookings.filter(
                Q(user__first_name__icontains=search) |
                Q(user__last_name__icontains=search) |
                Q(user__email__icontains=search)
            )
        
        results = []
        for booking in bookings:
            # Get tickets for this booking
            tickets = Ticket.objects.filter(
                booking_item__booking=booking,
                booking_item__event_seat__event=event
            ).count()
            
            # Get payment status
            payment = Payment.objects.filter(
                booking=booking,
                status=Payment.Status.SUCCEEDED
            ).first()
            
            results.append({
                "booking_id": booking.id,
                "customer_name": f"{booking.user.first_name} {booking.user.last_name}".strip() or booking.user.username,
                "email": booking.user.email,
                "tickets": tickets,
                "total_amount": str(booking.total_amount),
                "payment_date": payment.created_at.isoformat() if payment else None,
                "created_at": booking.created_at.isoformat(),
            })
        
        return Response({
            "event_id": event.id,
            "event_name": event.name,
            "count": len(results),
            "results": results,
        })


@extend_schema(
    responses={200: {
        "type": "object",
        "properties": {
            "results": {
                "type": "array",
                "items": {"type": "object"},
            },
        },
    }},
    description="Sales analytics by ticket tier (organizer only).",
    tags=["Organizer Analytics"],
)
class OrganizerSalesAnalyticsView(APIView):
    """Sales analytics by ticket tier"""
    permission_classes = [IsAuthenticated, IsEventOrganizerOrAdmin]
    throttle_scope = "organizer_dashboard"
    
    def get(self, request, event_id):
        try:
            event = Event.objects.select_related('organizer').get(id=event_id)
        except Event.DoesNotExist:
            raise NotFound("Event not found.")
        
        # Check permission
        if event.organizer.user != request.user and request.user.role != 'admin':
            raise PermissionDenied("You do not have access to this event.")
        
        # Get sales by ticket tier
        tier_sales = BookingItem.objects.filter(
            event_seat__event=event,
            booking__status=Booking.Status.CONFIRMED
        ).values('event_seat__ticket_tier__name').annotate(
            tier_id=F('event_seat__ticket_tier__id'),
            count=Count('id'),
            revenue=Sum('price'),
            average_price=Coalesce(Sum('price') / Count('id'), Value(Decimal('0.00')))
        ).order_by('event_seat__ticket_tier__name')
        
        # Get status breakdown
        status_breakdown = Booking.objects.filter(
            items__event_seat__event=event
        ).values('status').annotate(count=Count('id')).order_by('status')
        
        results = []
        total_revenue = Decimal('0.00')
        total_tickets = 0
        
        for tier in tier_sales:
            revenue = tier['revenue'] or Decimal('0.00')
            results.append({
                "tier_name": tier['tier_name'],
                "tier_id": tier['tier_id'],
                "tickets_sold": tier['count'],
                "revenue": str(revenue),
                "average_price": str(tier['average_price']),
            })
            total_revenue += revenue
            total_tickets += tier['count']
        
        return Response({
            "event_id": event.id,
            "event_name": event.name,
            "summary": {
                "total_tickets": total_tickets,
                "total_revenue": str(total_revenue),
                "average_ticket_price": str(total_revenue / total_tickets if total_tickets > 0 else Decimal('0.00')),
            },
            "by_tier": results,
            "by_status": [
                {
                    "status": item['status'],
                    "count": item['count'],
                }
                for item in status_breakdown
            ],
        })


@extend_schema(
    responses={200: {
        "type": "object",
        "properties": {
            "results": {
                "type": "array",
                "items": {"type": "object"},
            },
        },
    }},
    description="Staff performance metrics for an event (organizer only).",
    tags=["Organizer Staff"],
)
class OrganizerStaffPerformanceView(APIView):
    """Staff performance metrics"""
    permission_classes = [IsAuthenticated, IsEventOrganizerOrAdmin]
    throttle_scope = "organizer_dashboard"
    
    def get(self, request, event_id):
        try:
            event = Event.objects.select_related('organizer').get(id=event_id)
        except Event.DoesNotExist:
            raise NotFound("Event not found.")
        
        # Check permission
        if event.organizer.user != request.user and request.user.role != 'admin':
            raise PermissionDenied("You do not have access to this event.")
        
        # Get staff performance
        staff_performance = ScanLog.objects.filter(
            event=event
        ).values('staff_user__username').annotate(
            staff_id=F('staff_user__id'),
            total_scans=Count('id'),
            valid_scans=Count('id', filter=Q(result=ScanLog.Result.VALID)),
            duplicate_scans=Count('id', filter=Q(result=ScanLog.Result.DUPLICATE)),
            invalid_scans=Count('id', filter=Q(result=ScanLog.Result.INVALID)),
        ).order_by('-total_scans')
        
        results = []
        for staff in staff_performance:
            results.append({
                "staff_id": staff['staff_id'],
                "staff_name": staff['staff_user__username'],
                "total_scans": staff['total_scans'],
                "valid_scans": staff['valid_scans'],
                "duplicate_attempts": staff['duplicate_scans'],
                "invalid_tokens": staff['invalid_scans'],
                "accuracy_rate": f"{(staff['valid_scans'] / staff['total_scans'] * 100) if staff['total_scans'] > 0 else 0:.1f}%",
            })
        
        return Response({
            "event_id": event.id,
            "event_name": event.name,
            "count": len(results),
            "results": results,
        })


@extend_schema(
    responses={200: {
        "type": "object",
        "properties": {
            "results": {
                "type": "array",
                "items": {"type": "object"},
            },
        },
    }},
    description="Duplicate scan detection for an event (organizer only).",
    tags=["Organizer Analytics"],
)
class OrganizerDuplicateScansView(APIView):
    """Detect duplicate scan attempts"""
    permission_classes = [IsAuthenticated, IsEventOrganizerOrAdmin]
    throttle_scope = "organizer_dashboard"
    
    def get(self, request, event_id):
        try:
            event = Event.objects.select_related('organizer').get(id=event_id)
        except Event.DoesNotExist:
            raise NotFound("Event not found.")
        
        # Check permission
        if event.organizer.user != request.user and request.user.role != 'admin':
            raise PermissionDenied("You do not have access to this event.")
        
        # Get duplicate scans
        duplicates = ScanLog.objects.filter(
            event=event,
            result=ScanLog.Result.DUPLICATE
        ).select_related('ticket', 'staff_user', 'duplicate_of').order_by('-scanned_at')[:50]
        
        results = []
        for dup in duplicates:
            first_scan = dup.duplicate_of
            results.append({
                "ticket_id": dup.ticket.id if dup.ticket else None,
                "ticket_number": dup.ticket.ticket_number if dup.ticket else None,
                "first_scan_time": first_scan.scanned_at.isoformat() if first_scan else None,
                "first_scan_staff": first_scan.staff_user.username if first_scan and first_scan.staff_user else None,
                "duplicate_scan_time": dup.scanned_at.isoformat(),
                "duplicate_staff": dup.staff_user.username if dup.staff_user else None,
                "time_difference_seconds": (dup.scanned_at - first_scan.scanned_at).total_seconds() if first_scan else None,
                "metadata": dup.metadata,
            })
        
        return Response({
            "event_id": event.id,
            "event_name": event.name,
            "count": len(results),
            "results": results,
        })
