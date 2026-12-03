"""
Phase 4: Advanced Admin Dashboard

Provides comprehensive admin analytics and management endpoints:
- System-wide statistics (bookings, payments, revenue, tickets, events)
- User management (view, search, role changes)
- Refund management (request, approve, process)
- Audit log queries (compliance, forensics)
- Event analytics (by organizer, status, revenue)
"""

from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum, F, Avg
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema

from bookings.models import Booking, Payment, Ticket, Refund
from events.models import Event, Organizer, EventStaff, ScanLog, OrganizerApplication
from core.models import AuditLog
from core.permissions import IsAdminRole
from config.throttling import SafeScopedRateThrottle
from django.contrib.auth import get_user_model

User = get_user_model()


def _local_day_bounds(day):
    """Get start and end of a local day as aware datetime objects"""
    start = timezone.make_aware(datetime.combine(day, time.min))
    end = timezone.make_aware(datetime.combine(day + timedelta(days=1), time.min))
    return start, end


def _get_month_bounds(date):
    """Get start and end of a month"""
    month_start = date.replace(day=1)
    if month_start.month == 12:
        next_month_start = month_start.replace(year=month_start.year + 1, month=1)
    else:
        next_month_start = month_start.replace(month=month_start.month + 1)
    month_start_at, _ = _local_day_bounds(month_start)
    next_month_start_at, _ = _local_day_bounds(next_month_start)
    return month_start_at, next_month_start_at


@extend_schema(
    responses={200: {
        "type": "object",
        "properties": {
            "bookings": {"type": "object"},
            "payments": {"type": "object"},
            "revenue": {"type": "object"},
            "tickets": {"type": "object"},
            "events": {"type": "object"},
            "users": {"type": "object"},
            "organizers": {"type": "object"},
            "staff": {"type": "object"},
            "scan_logs": {"type": "object"},
        },
    }},
    description="Admin dashboard: system-wide statistics and analytics.",
    tags=["Admin Dashboard"],
)
class AdminDashboardStatsView(APIView):
    """
    Comprehensive admin dashboard with system-wide statistics.
    
    Returns:
    - Booking statistics (total, confirmed, pending, expired, cancelled, refunded)
    - Payment statistics (successful, pending, failed, refunded)
    - Revenue (total, today, this month)
    - Ticket statistics (issued, used, cancelled)
    - Event statistics (total, upcoming)
    - User statistics (by role)
    - Organizer statistics (total, verified, applications)
    - Staff statistics (total, by event)
    - Scan log statistics (by result)
    """
    permission_classes = [IsAdminRole]
    throttle_classes = [SafeScopedRateThrottle]
    throttle_scope = "admin_dashboard"

    def get(self, request):
        now = timezone.now()
        today = timezone.localdate(now)
        today_start, tomorrow_start = _local_day_bounds(today)
        month_start_at, next_month_start_at = _get_month_bounds(today)

        # Booking statistics
        booking_stats = Booking.objects.aggregate(
            total=Count("id"),
            confirmed=Count("id", filter=Q(status=Booking.Status.CONFIRMED)),
            pending=Count(
                "id",
                filter=Q(status__in=[Booking.Status.HELD, Booking.Status.PAYMENT_PENDING])
            ),
            expired=Count("id", filter=Q(status=Booking.Status.EXPIRED)),
            cancelled=Count("id", filter=Q(status=Booking.Status.CANCELLED)),
            refunded=Count("id", filter=Q(status=Booking.Status.REFUNDED)),
        )

        # Payment statistics
        payment_stats = Payment.objects.aggregate(
            successful=Count("id", filter=Q(status=Payment.Status.SUCCEEDED)),
            pending=Count(
                "id",
                filter=Q(status__in=[Payment.Status.CREATING, Payment.Status.PENDING])
            ),
            failed=Count("id", filter=Q(status=Payment.Status.FAILED)),
            refunded=Count("id", filter=Q(status=Payment.Status.REFUNDED)),
        )

        # Revenue statistics
        revenue = Payment.objects.filter(
            status=Payment.Status.SUCCEEDED,
            booking__status=Booking.Status.CONFIRMED,
        ).aggregate(
            total=Sum("amount"),
            today=Sum(
                "amount",
                filter=Q(updated_at__gte=today_start, updated_at__lt=tomorrow_start)
            ),
            this_month=Sum(
                "amount",
                filter=Q(updated_at__gte=month_start_at, updated_at__lt=next_month_start_at)
            ),
            average=Avg("amount"),
        )

        # Ticket statistics
        ticket_stats = Ticket.objects.aggregate(
            issued=Count("id", filter=Q(status=Ticket.Status.ISSUED)),
            used=Count("id", filter=Q(status=Ticket.Status.USED)),
            cancelled=Count("id", filter=Q(status=Ticket.Status.CANCELLED)),
        )

        # Event statistics
        event_stats = Event.objects.aggregate(
            total=Count("id"),
            upcoming=Count("id", filter=Q(starts_at__gte=now)),
            past=Count("id", filter=Q(ends_at__lt=now)),
        )

        # User statistics by role
        user_stats = User.objects.values('role').annotate(count=Count('id'))
        users_by_role = {item['role']: item['count'] for item in user_stats}

        # Organizer statistics
        organizer_counts = Organizer.objects.aggregate(
            total=Count("id"),
            verified_count=Count("id", filter=Q(verified=True)),
            unverified_count=Count("id", filter=Q(verified=False)),
        )
        organizer_stats = {
            "total": organizer_counts["total"],
            "verified": organizer_counts["verified_count"],
            "unverified": organizer_counts["unverified_count"],
        }

        # Organizer application statistics
        app_stats = OrganizerApplication.objects.aggregate(
            pending=Count("id", filter=Q(status=OrganizerApplication.Status.PENDING)),
            approved=Count("id", filter=Q(status=OrganizerApplication.Status.APPROVED)),
            rejected=Count("id", filter=Q(status=OrganizerApplication.Status.REJECTED)),
        )

        # Staff statistics
        staff_stats = EventStaff.objects.aggregate(
            total=Count("id"),
            invited=Count("id", filter=Q(status=EventStaff.Status.INVITED)),
            active=Count("id", filter=Q(status=EventStaff.Status.ACTIVE)),
            revoked=Count("id", filter=Q(status=EventStaff.Status.REVOKED)),
        )

        # Scan log statistics
        scan_stats = ScanLog.objects.aggregate(
            total=Count("id"),
            valid=Count("id", filter=Q(result=ScanLog.Result.VALID)),
            duplicate=Count("id", filter=Q(result=ScanLog.Result.DUPLICATE)),
            invalid=Count("id", filter=Q(result=ScanLog.Result.INVALID)),
            today=Count("id", filter=Q(scanned_at__gte=today_start, scanned_at__lt=tomorrow_start)),
        )

        # Refund statistics
        refund_stats = Refund.objects.aggregate(
            total_requested=Count("id"),
            pending=Count("id", filter=Q(status=Refund.Status.PENDING)),
            processed=Count("id", filter=Q(status=Refund.Status.PROCESSED)),
            failed=Count("id", filter=Q(status=Refund.Status.FAILED)),
            total_amount=Sum("amount", filter=Q(status=Refund.Status.PROCESSED)),
        )

        return Response({
            "bookings": booking_stats,
            "payments": payment_stats,
            "revenue": {
                key: str(value if value is not None else Decimal("0.00"))
                for key, value in revenue.items()
            },
            "tickets": ticket_stats,
            "events": event_stats,
            "users": users_by_role,
            "organizers": organizer_stats,
            "applications": app_stats,
            "staff": staff_stats,
            "scans": scan_stats,
            "refunds": refund_stats,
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
    description="List audit log entries (admin only). Filterable by action, actor, target_type.",
    tags=["Admin Audit Log"],
)
class AdminAuditLogListView(generics.ListAPIView):
    """List audit log entries with filtering and search"""
    permission_classes = [IsAdminRole]
    throttle_scope = "admin_browse"
    
    def get_queryset(self):
        queryset = AuditLog.objects.all().select_related('actor').order_by('-timestamp')
        
        # Filter by action
        action = self.request.query_params.get('action')
        if action:
            queryset = queryset.filter(action=action)
        
        # Filter by actor username
        actor = self.request.query_params.get('actor')
        if actor:
            queryset = queryset.filter(actor__username__icontains=actor)
        
        # Filter by target type
        target_type = self.request.query_params.get('target_type')
        if target_type:
            queryset = queryset.filter(target_type=target_type)

        # Search across actor username, action, target_type
        search = self.request.query_params.get('search', '').strip()
        if search:
            queryset = queryset.filter(
                Q(actor__username__icontains=search)
                | Q(action__icontains=search)
                | Q(target_type__icontains=search)
            )

        return queryset
    
    def get(self, request, *args, **kwargs):
        queryset = self.get_queryset()[:100]  # Limit to last 100
        
        return Response({
            "count": AuditLog.objects.count(),
            "results": [
                {
                    "id": log.id,
                    "action": log.action,
                    "actor": log.actor.username if log.actor else "system",
                    "target_type": log.target_type,
                    "target_id": log.target_id,
                    "metadata": log.metadata,
                    "timestamp": log.timestamp.isoformat(),
                }
                for log in queryset
            ]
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
    description="List refund requests (admin only). Filterable by status, booking ID.",
    tags=["Admin Refunds"],
)
class AdminRefundListView(generics.ListAPIView):
    """List and manage refunds"""
    permission_classes = [IsAdminRole]
    throttle_scope = "admin_browse"
    
    def get(self, request, *args, **kwargs):
        queryset = Refund.objects.all().select_related('booking', 'payment').order_by('-requested_at')
        
        # Filter by status
        status_filter = request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        # Filter by booking ID
        booking_id = request.query_params.get('booking_id')
        if booking_id:
            queryset = queryset.filter(booking_id=booking_id)
        
        queryset = queryset[:100]  # Limit to last 100
        
        return Response({
            "count": Refund.objects.count(),
            "results": [
                {
                    "id": refund.id,
                    "booking_id": refund.booking.id,
                    "booking_user": refund.booking.user.username,
                    "amount": str(refund.amount),
                    "status": refund.status,
                    "requested_at": refund.requested_at.isoformat(),
                    "processed_at": refund.processed_at.isoformat() if refund.processed_at else None,
                    "failure_reason": refund.failure_reason,
                }
                for refund in queryset
            ]
        })


@extend_schema(
    request={"type": "object", "properties": {"status": {"type": "string"}}},
    responses={200: {"type": "object"}},
    description="Update refund status (admin only). Can move to SUBMITTED or FAILED.",
    tags=["Admin Refunds"],
)
class AdminRefundUpdateView(APIView):
    """Update refund status"""
    permission_classes = [IsAdminRole]
    throttle_classes = [SafeScopedRateThrottle]
    throttle_scope = "admin_write"
    
    def post(self, request, refund_id):
        try:
            refund = Refund.objects.get(id=refund_id)
        except Refund.DoesNotExist:
            return Response(
                {"detail": "Refund not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        
        new_status = request.data.get('status')
        reason = request.data.get('reason', '')
        
        if not new_status:
            raise ValidationError({"status": "Status is required."})
        
        if new_status not in dict(Refund.Status.choices):
            raise ValidationError({"status": f"Invalid status: {new_status}"})
        
        # Only allow certain transitions
        if refund.status == Refund.Status.PENDING:
            if new_status == Refund.Status.SUBMITTED:
                refund.status = Refund.Status.SUBMITTED
                refund.submitted_at = timezone.now()
            elif new_status == Refund.Status.FAILED:
                refund.status = Refund.Status.FAILED
                refund.failed_at = timezone.now()
                refund.failure_reason = reason
            else:
                raise ValidationError({"status": "Invalid status transition."})
        else:
            raise ValidationError({"detail": f"Cannot update refund with status {refund.status}"})
        
        refund.save()
        
        # Log the action
        AuditLog.log_action(
            action=(
                AuditLog.Action.REFUND_APPROVED
                if new_status == Refund.Status.SUBMITTED
                else AuditLog.Action.REFUND_FAILED
            ),
            actor=request.user,
            target_type='refund',
            target_id=refund.id,
            metadata={
                'booking_id': refund.booking.id,
                'amount': str(refund.amount),
                'new_status': new_status,
                'reason': reason,
            },
            ip_address=self._get_client_ip(request),
        )
        
        return Response({
            "id": refund.id,
            "status": refund.status,
            "submitted_at": refund.submitted_at.isoformat() if refund.submitted_at else None,
            "processed_at": refund.processed_at.isoformat() if refund.processed_at else None,
        })
    
    @staticmethod
    def _get_client_ip(request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR')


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
    description="Event analytics by organizer (admin only).",
    tags=["Admin Analytics"],
)
class AdminEventAnalyticsView(APIView):
    """Analytics for all events"""
    permission_classes = [IsAdminRole]
    throttle_scope = "admin_dashboard"
    
    def get(self, request):
        now = timezone.now()
        
        # Get all events with analytics
        events = Event.objects.select_related('organizer').all()
        
        results = []
        for event in events:
            # Get event bookings and revenue
            bookings = Booking.objects.filter(
                items__event_seat__event=event
            ).distinct()
            
            revenue = Payment.objects.filter(
                booking__items__event_seat__event=event,
                status=Payment.Status.SUCCEEDED,
                booking__status=Booking.Status.CONFIRMED,
            ).aggregate(total=Sum('amount'))
            
            tickets = Ticket.objects.filter(
                booking_item__event_seat__event=event
            ).aggregate(
                issued=Count('id', filter=Q(status=Ticket.Status.ISSUED)),
                used=Count('id', filter=Q(status=Ticket.Status.USED)),
                cancelled=Count('id', filter=Q(status=Ticket.Status.CANCELLED)),
            )
            
            scans = ScanLog.objects.filter(event=event).count()
            
            results.append({
                "event_id": event.id,
                "event_name": event.name,
                "organizer": event.organizer.organization_name if event.organizer else "N/A",
                "status": "upcoming" if event.starts_at > now else "past",
                "starts_at": event.starts_at.isoformat(),
                "bookings": {
                    "total": bookings.count(),
                    "confirmed": bookings.filter(status=Booking.Status.CONFIRMED).count(),
                },
                "revenue": str(revenue['total'] or Decimal('0.00')),
                "tickets": tickets,
                "scans": scans,
            })
        
        return Response({
            "count": len(results),
            "results": results,
        })
