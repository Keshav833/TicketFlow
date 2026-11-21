"""
Admin dashboard views for TicketFlow platform.

Provides admin endpoints for:
- User management (list, create, role assignment)
- Payment analytics and revenue tracking
- Refund monitoring and reconciliation
- System health and platform metrics
"""

from django.utils import timezone
from django.db.models import Count, Sum, Q, F, ExpressionWrapper, DecimalField
from rest_framework import generics, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.pagination import PageNumberPagination

from django.contrib.auth import get_user_model
from events.models import Event, Organizer, EventStaff
from bookings.models import Booking, Payment, Refund
from core.models import AuditLog
from core.permissions import IsAdminRole

User = get_user_model()


class AdminUserListView(generics.ListAPIView):
    """
    List all users with their roles and activity stats.
    Only admins can access.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]
    serializer_class = None  # We'll construct the response manually
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['username', 'email', 'first_name', 'last_name']
    ordering_fields = ['username', 'role', 'date_joined', 'last_login']
    ordering = ['-date_joined']
    pagination_class = PageNumberPagination

    def get_queryset(self):
        """Get all users with related counts"""
        return User.objects.annotate(
            total_bookings=Count('bookings', distinct=True),
            total_events_organized=Count('organizer_profile__events', distinct=True),
            total_staff_assignments=Count('event_staff_assignments', distinct=True),
            audit_actions=Count('audit_logs', distinct=True),
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        
        if page is not None:
            data = self._serialize_users(page)
            return self.get_paginated_response(data)
        
        data = self._serialize_users(queryset)
        return Response(data)

    @staticmethod
    def _serialize_users(users):
        """Convert users to admin-friendly format"""
        return [
            {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role,
                'role_display': user.get_role_display(),
                'first_name': user.first_name,
                'last_name': user.last_name,
                'is_active': user.is_active,
                'date_joined': user.date_joined,
                'last_login': user.last_login,
                'total_bookings': user.total_bookings,
                'total_events_organized': user.total_events_organized,
                'total_staff_assignments': user.total_staff_assignments,
                'audit_actions': user.audit_actions,
            }
            for user in users
        ]


class AdminUserRoleAssignmentView(generics.UpdateAPIView):
    """
    Assign or update a user's role (admin, organizer, staff, customer).
    Only admins can perform this action.
    Logs all role changes to AuditLog.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]
    lookup_field = 'user_id'
    lookup_url_kwarg = 'user_id'

    def get_queryset(self):
        return User.objects.all()

    def update(self, request, *args, **kwargs):
        user = self.get_object()
        old_role = user.role
        new_role = request.data.get('role')

        # Validate role
        valid_roles = [choice[0] for choice in User.Role.choices]
        if new_role not in valid_roles:
            return Response(
                {'error': f'Invalid role. Valid roles: {valid_roles}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if new_role == old_role:
            return Response(
                {'message': 'User already has this role'},
                status=status.HTTP_200_OK
            )

        # Update role
        user.role = new_role
        user.save()

        # Log role change
        action_map = {
            User.Role.ADMIN: AuditLog.Action.ROLE_PROMOTED_TO_ADMIN,
            User.Role.ORGANIZER: AuditLog.Action.ROLE_PROMOTED_TO_ORGANIZER,
            User.Role.STAFF: AuditLog.Action.ROLE_PROMOTED_TO_STAFF,
            User.Role.CUSTOMER: AuditLog.Action.ROLE_DEMOTED_TO_CUSTOMER,
        }

        AuditLog.objects.create(
            actor=request.user,
            action=action_map.get(new_role, AuditLog.Action.ROLE_DEMOTED_TO_CUSTOMER),
            target_type='user',
            target_id=user.id,
            metadata={
                'username': user.username,
                'old_role': old_role,
                'new_role': new_role,
                'reason': request.data.get('reason', ''),
            },
            ip_address=self._get_client_ip(request),
        )

        return Response(
            {
                'id': user.id,
                'username': user.username,
                'old_role': old_role,
                'new_role': new_role,
                'changed_at': timezone.now(),
            },
            status=status.HTTP_200_OK
        )

    @staticmethod
    def _get_client_ip(request):
        """Extract client IP from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR')


class AdminStaffAssignmentView(generics.CreateAPIView, generics.DestroyAPIView):
    """
    Assign or revoke staff access to specific events.
    Only admins can manage staff assignments.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]

    def create(self, request, *args, **kwargs):
        """Assign a staff member to an event"""
        user_id = request.data.get('user_id')
        event_id = request.data.get('event_id')
        role = request.data.get('role', EventStaff.Role.GATE_STAFF)

        try:
            user = User.objects.get(id=user_id)
            event = Event.objects.get(id=event_id)
        except (User.DoesNotExist, Event.DoesNotExist):
            return Response(
                {'error': 'User or Event not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        if user.role not in (User.Role.ADMIN, User.Role.STAFF):
            return Response(
                {'error': 'Only staff members or admins can be assigned to events'},
                status=status.HTTP_400_BAD_REQUEST
            )

        assignment, created = EventStaff.objects.get_or_create(
            event=event,
            user=user,
            defaults={'role': role, 'assigned_by': request.user}
        )

        if not created:
            return Response(
                {'message': 'Staff member already assigned to this event'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Log assignment
        AuditLog.objects.create(
            actor=request.user,
            action=AuditLog.Action.STAFF_ASSIGNED_TO_EVENT,
            target_type='event_staff',
            target_id=assignment.id,
            metadata={
                'username': user.username,
                'event_name': event.name,
                'role': role,
            },
            ip_address=self._get_client_ip(request),
        )

        return Response(
            {
                'id': assignment.id,
                'user': user.username,
                'event': event.name,
                'role': role,
                'assigned_at': assignment.created_at,
            },
            status=status.HTTP_201_CREATED
        )

    @staticmethod
    def _get_client_ip(request):
        """Extract client IP from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR')


class AdminPaymentAnalyticsView(generics.GenericAPIView):
    """
    Revenue analytics dashboard for admins.
    Shows payment statistics, breakdowns by status, trends.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        """Get payment analytics"""
        # Time range filters
        days_back = int(request.query_params.get('days', 30))
        start_date = timezone.now() - timezone.timedelta(days=days_back)

        # Overall stats
        all_payments = Payment.objects.filter(created_at__gte=start_date)
        
        total_revenue = all_payments.filter(
            status=Payment.Status.COMPLETED
        ).aggregate(
            total=Sum('amount', output_field=DecimalField())
        )['total'] or 0

        pending_amount = all_payments.filter(
            status=Payment.Status.PENDING
        ).aggregate(
            total=Sum('amount', output_field=DecimalField())
        )['total'] or 0

        failed_amount = all_payments.filter(
            status=Payment.Status.FAILED
        ).aggregate(
            total=Sum('amount', output_field=DecimalField())
        )['total'] or 0

        # Status breakdown
        status_breakdown = list(
            all_payments.values('status').annotate(
                count=Count('id'),
                total=Sum('amount', output_field=DecimalField())
            ).order_by('-count')
        )

        # Provider breakdown
        provider_breakdown = list(
            all_payments.values('provider').annotate(
                count=Count('id'),
                total=Sum('amount', output_field=DecimalField())
            ).order_by('-count')
        )

        # Daily revenue trend
        daily_revenue = list(
            all_payments.filter(
                status=Payment.Status.COMPLETED
            ).extra(
                select={'date': 'DATE(created_at)'}
            ).values('date').annotate(
                count=Count('id'),
                total=Sum('amount', output_field=DecimalField())
            ).order_by('date')
        )

        return Response({
            'time_period_days': days_back,
            'summary': {
                'total_revenue': str(total_revenue),
                'pending_amount': str(pending_amount),
                'failed_amount': str(failed_amount),
                'total_transactions': all_payments.count(),
                'successful_transactions': all_payments.filter(
                    status=Payment.Status.COMPLETED
                ).count(),
                'failed_transactions': all_payments.filter(
                    status=Payment.Status.FAILED
                ).count(),
            },
            'by_status': status_breakdown,
            'by_provider': provider_breakdown,
            'daily_revenue': daily_revenue,
        })


class AdminRefundTrackingView(generics.ListAPIView):
    """
    Refund monitoring and reconciliation dashboard for admins.
    Lists pending refunds, tracks reconciliation status, shows trends.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['payment__booking__user__username', 'id']
    ordering_fields = ['created_at', 'amount', 'status']
    ordering = ['-created_at']
    pagination_class = PageNumberPagination

    def get_queryset(self):
        """Get refunds with related data"""
        status_filter = self.request.query_params.get('status')
        queryset = Refund.objects.select_related(
            'payment',
            'payment__booking',
            'payment__booking__user'
        )

        if status_filter:
            queryset = queryset.filter(status=status_filter)

        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)

        if page is not None:
            data = self._serialize_refunds(page)
            return self.get_paginated_response(data)

        data = self._serialize_refunds(queryset)
        return Response(data)

    def get(self, request, *args, **kwargs):
        """Override to include summary stats"""
        # Get paginated refunds
        list_response = self.list(request, *args, **kwargs)

        # Add summary stats
        days_back = int(request.query_params.get('days', 30))
        start_date = timezone.now() - timezone.timedelta(days=days_back)

        refunds = Refund.objects.filter(created_at__gte=start_date)
        
        summary = {
            'total_refunds': refunds.count(),
            'pending_refunds': refunds.filter(status=Refund.Status.PENDING).count(),
            'approved_refunds': refunds.filter(status=Refund.Status.APPROVED).count(),
            'completed_refunds': refunds.filter(status=Refund.Status.COMPLETED).count(),
            'failed_refunds': refunds.filter(status=Refund.Status.FAILED).count(),
            'total_amount': str(refunds.aggregate(
                total=Sum('amount', output_field=DecimalField())
            )['total'] or 0),
            'pending_amount': str(refunds.filter(
                status=Refund.Status.PENDING
            ).aggregate(
                total=Sum('amount', output_field=DecimalField())
            )['total'] or 0),
        }

        return Response({
            'summary': summary,
            'refunds': list_response.data if hasattr(list_response, 'data') else list_response.data,
        })

    @staticmethod
    def _serialize_refunds(refunds):
        """Convert refunds to admin-friendly format"""
        return [
            {
                'id': refund.id,
                'booking_id': refund.payment.booking.id,
                'customer': refund.payment.booking.user.username,
                'amount': str(refund.amount),
                'status': refund.status,
                'status_display': refund.get_status_display(),
                'reason': refund.reason,
                'initiated_by': refund.initiated_by.username if refund.initiated_by else None,
                'created_at': refund.created_at,
                'processed_at': refund.processed_at,
                'failed_reason': refund.failed_reason,
            }
            for refund in refunds
        ]


class AdminSystemHealthView(generics.GenericAPIView):
    """
    Platform-wide metrics and health dashboard for admins.
    Shows event counts, booking stats, user engagement, system diagnostics.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        """Get system health metrics"""
        now = timezone.now()
        last_30_days = now - timezone.timedelta(days=30)
        last_7_days = now - timezone.timedelta(days=7)

        # User stats
        total_users = User.objects.count()
        users_by_role = dict(
            User.objects.values('role').annotate(count=Count('id')).values_list('role', 'count')
        )
        new_users_30d = User.objects.filter(date_joined__gte=last_30_days).count()
        active_users_7d = User.objects.filter(last_login__gte=last_7_days).count()

        # Event stats
        total_events = Event.objects.count()
        published_events = Event.objects.filter(status='published').count() if hasattr(Event, 'status') else Event.objects.count()
        cancelled_events = 0
        upcoming_events = Event.objects.filter(starts_at__gte=now).count()
        past_events = Event.objects.filter(ends_at__lt=now).count()
        events_created_30d = Event.objects.filter(created_at__gte=last_30_days).count()

        # Booking stats
        total_bookings = Booking.objects.count()
        booking_status_breakdown = dict(
            Booking.objects.values('status').annotate(count=Count('id')).values_list('status', 'count')
        )
        bookings_created_30d = Booking.objects.filter(created_at__gte=last_30_days).count()
        revenue_30d = Payment.objects.filter(
            created_at__gte=last_30_days,
            status=Payment.Status.COMPLETED
        ).aggregate(
            total=Sum('amount', output_field=DecimalField())
        )['total'] or 0

        # Organizer stats
        total_organizers = User.objects.filter(role=User.Role.ORGANIZER).count()
        verified_organizers = Organizer.objects.filter(verified=True).count()
        unverified_organizers = Organizer.objects.filter(verified=False).count()

        # Staff stats
        total_staff = User.objects.filter(role=User.Role.STAFF).count()
        active_staff_assignments = EventStaff.objects.select_related('event').filter(
            event__starts_at__gte=now
        ).count()

        # Audit stats
        recent_audit_logs = AuditLog.objects.filter(
            timestamp__gte=last_7_days
        ).values('action').annotate(count=Count('id')).order_by('-count')[:10]

        return Response({
            'timestamp': now,
            'users': {
                'total': total_users,
                'by_role': {
                    dict(User.Role.choices).get(role, role): count
                    for role, count in users_by_role.items()
                },
                'new_30d': new_users_30d,
                'active_7d': active_users_7d,
            },
            'events': {
                'total': total_events,
                'published': published_events,
                'cancelled': cancelled_events,
                'upcoming': upcoming_events,
                'past': past_events,
                'created_30d': events_created_30d,
            },
            'bookings': {
                'total': total_bookings,
                'by_status': booking_status_breakdown,
                'created_30d': bookings_created_30d,
                'revenue_30d': str(revenue_30d),
            },
            'organizers': {
                'total': total_organizers,
                'verified': verified_organizers,
                'unverified': unverified_organizers,
            },
            'staff': {
                'total': total_staff,
                'active_assignments': active_staff_assignments,
            },
            'audit': {
                'recent_actions_7d': list(recent_audit_logs),
            },
        })
