"""
Admin dashboard views for TicketFlow platform.

Provides admin endpoints for:
- User management (list, create, role assignment)
- Payment analytics and revenue tracking
- Refund monitoring and reconciliation
- System health and platform metrics
"""

from decimal import Decimal
from django.utils import timezone
from django.db.models import Count, Sum, Q, F, ExpressionWrapper, DecimalField
from django.db.models.functions import TruncDate
from rest_framework import generics, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.pagination import PageNumberPagination

from django.contrib.auth import get_user_model
from events.models import Event, Organizer, EventStaff, EventSeat, TicketTier, ScanLog
from bookings.models import Booking, BookingItem, ConfirmedSeat, Hold, Payment, Refund, Ticket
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

        # Ensure Organizer profile exists when promoting a user to organizer
        if new_role == User.Role.ORGANIZER:
            Organizer.objects.get_or_create(
                user=user,
                defaults={
                    'organization_name': f"{user.username}'s Events",
                    'verified': True,
                }
            )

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


class AdminStaffAssignmentView(generics.ListCreateAPIView):
    """
    List or assign staff access to specific events.
    Only admins can manage staff assignments.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]
    pagination_class = PageNumberPagination

    def get_queryset(self):
        queryset = EventStaff.objects.select_related(
            'event', 'event__venue', 'user', 'invited_by'
        ).order_by('-created_at')

        event_id = self.request.query_params.get('event_id')
        if event_id:
            queryset = queryset.filter(event_id=event_id)

        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        search = self.request.query_params.get('search', '').strip()
        if search:
            queryset = queryset.filter(
                Q(email__icontains=search)
                | Q(user__username__icontains=search)
                | Q(event__name__icontains=search)
            )
        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        items = page if page is not None else queryset
        data = [
            {
                'id': item.id,
                'event_id': item.event_id,
                'event_name': item.event.name,
                'user_id': item.user_id,
                'username': item.user.username if item.user else None,
                'email': item.email,
                'role': item.role,
                'role_display': item.get_role_display(),
                'status': item.status,
                'status_display': item.get_status_display(),
                'invited_by': item.invited_by.username if item.invited_by else None,
                'accepted_at': item.accepted_at,
                'revoked_at': item.revoked_at,
                'created_at': item.created_at,
            }
            for item in items
        ]
        if page is not None:
            return self.get_paginated_response(data)
        return Response(data)

    def create(self, request, *args, **kwargs):
        """Assign a staff member to an event"""
        user_id = request.data.get('user_id')
        event_id = request.data.get('event_id')
        role = request.data.get('role', EventStaff.Role.GATE_STAFF)

        valid_roles = [choice[0] for choice in EventStaff.Role.choices]
        if role not in valid_roles:
            return Response(
                {'error': f'Invalid staff role. Valid roles: {valid_roles}'},
                status=status.HTTP_400_BAD_REQUEST
            )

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

        existing = EventStaff.objects.filter(
            event=event
        ).filter(
            Q(user=user) | Q(email__iexact=user.email)
        ).first()

        if existing and existing.status == EventStaff.Status.ACTIVE:
            return Response(
                {'message': 'Staff member already assigned to this event'},
                status=status.HTTP_400_BAD_REQUEST
            )

        now = timezone.now()
        if existing:
            existing.user = user
            existing.email = user.email
            existing.role = role
            existing.status = EventStaff.Status.ACTIVE
            existing.invited_by = request.user
            existing.accepted_at = now
            existing.revoked_at = None
            existing.invite_token_hash = None
            existing.save()
            assignment = existing
        else:
            assignment = EventStaff.objects.create(
                event=event,
                user=user,
                email=user.email,
                role=role,
                status=EventStaff.Status.ACTIVE,
                invited_by=request.user,
                accepted_at=now,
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
                'event_id': event.id,
                'user_id': user.id,
                'user': user.username,
                'event': event.name,
                'role': role,
                'status': assignment.status,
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


class AdminStaffAssignmentDetailView(generics.DestroyAPIView):
    """
    Revoke a staff assignment by ID.
    Only admins can perform this action.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]
    lookup_url_kwarg = 'assignment_id'

    def get_queryset(self):
        return EventStaff.objects.select_related('event', 'user')

    def destroy(self, request, *args, **kwargs):
        assignment = self.get_object()
        if assignment.status == EventStaff.Status.REVOKED:
            return Response(
                {'message': 'Staff assignment is already revoked'},
                status=status.HTTP_400_BAD_REQUEST
            )

        assignment.status = EventStaff.Status.REVOKED
        assignment.revoked_at = timezone.now()
        assignment.save()

        AuditLog.objects.create(
            actor=request.user,
            action=AuditLog.Action.STAFF_REVOKED,
            target_type='event_staff',
            target_id=assignment.id,
            metadata={
                'username': assignment.user.username if assignment.user else assignment.email,
                'event_name': assignment.event.name,
            },
            ip_address=AdminStaffAssignmentView._get_client_ip(request),
        )

        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminPaymentAnalyticsView(generics.GenericAPIView):
    """
    Revenue analytics dashboard for admins.
    Shows payment statistics, breakdowns by status, trends.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        """Get payment analytics"""
        try:
            days_back = max(1, int(request.query_params.get('days', 30)))
        except (TypeError, ValueError):
            days_back = 30
        start_date = timezone.now() - timezone.timedelta(days=days_back)

        # Overall stats
        all_payments = Payment.objects.filter(created_at__gte=start_date)

        total_revenue = all_payments.filter(
            status=Payment.Status.SUCCEEDED
        ).aggregate(
            total=Sum('amount', output_field=DecimalField())
        )['total'] or Decimal('0.00')

        pending_amount = all_payments.filter(
            status__in=[Payment.Status.CREATING, Payment.Status.PENDING]
        ).aggregate(
            total=Sum('amount', output_field=DecimalField())
        )['total'] or Decimal('0.00')

        failed_amount = all_payments.filter(
            status=Payment.Status.FAILED
        ).aggregate(
            total=Sum('amount', output_field=DecimalField())
        )['total'] or Decimal('0.00')

        # Status breakdown
        status_breakdown = [
            {
                'status': item['status'],
                'count': item['count'],
                'total': str(item['total'] or Decimal('0.00')),
            }
            for item in all_payments.values('status').annotate(
                count=Count('id'),
                total=Sum('amount', output_field=DecimalField())
            ).order_by('-count')
        ]

        # Provider breakdown
        provider_breakdown = [
            {
                'provider': item['provider'],
                'count': item['count'],
                'total': str(item['total'] or Decimal('0.00')),
            }
            for item in all_payments.values('provider').annotate(
                count=Count('id'),
                total=Sum('amount', output_field=DecimalField())
            ).order_by('-count')
        ]

        # Daily revenue trend
        daily_revenue = [
            {
                'date': item['date'].isoformat() if item['date'] else None,
                'count': item['count'],
                'total': str(item['total'] or Decimal('0.00')),
            }
            for item in all_payments.filter(
                status=Payment.Status.SUCCEEDED
            ).annotate(
                date=TruncDate('created_at')
            ).values('date').annotate(
                count=Count('id'),
                total=Sum('amount', output_field=DecimalField())
            ).order_by('date')
        ]

        return Response({
            'time_period_days': days_back,
            'summary': {
                'total_revenue': str(total_revenue),
                'pending_amount': str(pending_amount),
                'failed_amount': str(failed_amount),
                'total_transactions': all_payments.count(),
                'successful_transactions': all_payments.filter(
                    status=Payment.Status.SUCCEEDED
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
    search_fields = ['booking__user__username', 'id', 'provider_refund_id']
    ordering_fields = ['created_at', 'amount', 'status']
    ordering = ['-created_at']
    pagination_class = PageNumberPagination

    def get_queryset(self):
        """Get refunds with related data"""
        status_filter = self.request.query_params.get('status')
        status_aliases = {
            'approved': Refund.Status.SUBMITTED,
            'completed': Refund.Status.PROCESSED,
        }
        queryset = Refund.objects.select_related(
            'payment',
            'booking',
            'booking__user',
            'booking__cancellation',
        )

        if status_filter:
            queryset = queryset.filter(status=status_aliases.get(status_filter, status_filter))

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
        list_response = self.list(request, *args, **kwargs)
        raw_data = list_response.data
        refunds_list = raw_data.get('results', raw_data) if isinstance(raw_data, dict) else raw_data

        # Add summary stats
        try:
            days_back = max(1, int(request.query_params.get('days', 30)))
        except (TypeError, ValueError):
            days_back = 30
        start_date = timezone.now() - timezone.timedelta(days=days_back)

        refunds = Refund.objects.filter(created_at__gte=start_date)
        submitted_count = refunds.filter(status=Refund.Status.SUBMITTED).count()
        processed_count = refunds.filter(status=Refund.Status.PROCESSED).count()

        summary = {
            'total_refunds': refunds.count(),
            'pending_refunds': refunds.filter(status=Refund.Status.PENDING).count(),
            'submitted_refunds': submitted_count,
            'processed_refunds': processed_count,
            'approved_refunds': submitted_count,
            'completed_refunds': processed_count,
            'failed_refunds': refunds.filter(status=Refund.Status.FAILED).count(),
            'total_amount': str(refunds.aggregate(
                total=Sum('amount', output_field=DecimalField())
            )['total'] or Decimal('0.00')),
            'pending_amount': str(refunds.filter(
                status=Refund.Status.PENDING
            ).aggregate(
                total=Sum('amount', output_field=DecimalField())
            )['total'] or Decimal('0.00')),
        }

        payload = {
            'summary': summary,
            'refunds': refunds_list,
        }
        if isinstance(raw_data, dict):
            payload['count'] = raw_data.get('count', len(refunds_list))
            payload['next'] = raw_data.get('next')
            payload['previous'] = raw_data.get('previous')

        return Response(payload)

    @staticmethod
    def _serialize_refunds(refunds):
        """Convert refunds to admin-friendly format"""
        serialized = []
        for refund in refunds:
            try:
                reason = refund.booking.cancellation.reason
            except Exception:
                reason = ''
            serialized.append({
                'id': refund.id,
                'booking_id': refund.booking_id,
                'payment_id': refund.payment_id,
                'customer': refund.booking.user.username,
                'amount': str(refund.amount),
                'currency': refund.currency,
                'status': refund.status,
                'status_display': refund.get_status_display(),
                'provider_status': refund.provider_status,
                'provider_refund_id': refund.provider_refund_id,
                'reason': reason,
                'initiated_by': None,
                'created_at': refund.created_at,
                'requested_at': refund.requested_at,
                'processed_at': refund.processed_at,
                'failed_reason': refund.failure_reason,
                'failure_reason': refund.failure_reason,
            })
        return serialized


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
        published_events = Event.objects.count()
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
            status=Payment.Status.SUCCEEDED
        ).aggregate(
            total=Sum('amount', output_field=DecimalField())
        )['total'] or Decimal('0.00')

        # Organizer stats
        total_organizers = User.objects.filter(role=User.Role.ORGANIZER).count()
        verified_organizers = Organizer.objects.filter(verified=True).count()
        unverified_organizers = Organizer.objects.filter(verified=False).count()

        # Staff stats
        total_staff = User.objects.filter(role=User.Role.STAFF).count()
        active_staff_assignments = EventStaff.objects.select_related('event').filter(
            status=EventStaff.Status.ACTIVE,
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


class AdminEventListView(generics.ListAPIView):
    """
    List all events across the platform for administrators with venue,
    organizer, seat inventory, booking, and revenue metrics.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]
    pagination_class = PageNumberPagination

    def get_queryset(self):
        now = timezone.now()
        queryset = Event.objects.select_related(
            'organizer', 'organizer__user', 'venue'
        ).prefetch_related('ticket_tiers').order_by('-starts_at')

        time_status = self.request.query_params.get('time_status', 'all')
        if time_status == 'upcoming':
            queryset = queryset.filter(starts_at__gte=now)
        elif time_status == 'past':
            queryset = queryset.filter(ends_at__lt=now)
        elif time_status == 'ongoing':
            queryset = queryset.filter(starts_at__lte=now, ends_at__gte=now)

        organizer_id = self.request.query_params.get('organizer_id')
        if organizer_id:
            queryset = queryset.filter(organizer_id=organizer_id)

        search = self.request.query_params.get('search', '').strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(venue__name__icontains=search)
                | Q(venue__city__icontains=search)
                | Q(organizer__organization_name__icontains=search)
            )

        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        events = list(page if page is not None else queryset)
        event_ids = [ev.id for ev in events]

        # Bulk aggregate seat & booking metrics to avoid N+1 queries
        total_seats_map = dict(
            EventSeat.objects.filter(event_id__in=event_ids)
            .values('event_id')
            .annotate(count=Count('id'))
            .values_list('event_id', 'count')
        )
        sold_seats_map = dict(
            ConfirmedSeat.objects.filter(event_seat__event_id__in=event_ids)
            .values('event_seat__event_id')
            .annotate(count=Count('id'))
            .values_list('event_seat__event_id', 'count')
        )
        held_seats_map = dict(
            Hold.objects.filter(
                event_seat__event_id__in=event_ids,
                status=Hold.Status.ACTIVE,
                expires_at__gt=timezone.now(),
            )
            .values('event_seat__event_id')
            .annotate(count=Count('event_seat_id', distinct=True))
            .values_list('event_seat__event_id', 'count')
        )
        staff_count_map = dict(
            EventStaff.objects.filter(
                event_id__in=event_ids,
                status=EventStaff.Status.ACTIVE,
            )
            .values('event_id')
            .annotate(count=Count('id'))
            .values_list('event_id', 'count')
        )

        # Booking counts & confirmed revenue per event
        booking_stats_map = {}
        for row in (
            BookingItem.objects.filter(event_seat__event_id__in=event_ids)
            .values('event_seat__event_id')
            .annotate(
                total_bookings=Count('booking_id', distinct=True),
                confirmed_bookings=Count(
                    'booking_id',
                    filter=Q(booking__status=Booking.Status.CONFIRMED),
                    distinct=True,
                ),
                cancelled_bookings=Count(
                    'booking_id',
                    filter=Q(booking__status__in=[Booking.Status.CANCELLED, Booking.Status.REFUNDED]),
                    distinct=True,
                ),
                revenue=Sum(
                    'price',
                    filter=Q(booking__status=Booking.Status.CONFIRMED),
                ),
            )
        ):
            booking_stats_map[row['event_seat__event_id']] = row

        now = timezone.now()
        results = []
        for ev in events:
            total_seats = total_seats_map.get(ev.id, 0)
            sold_seats = sold_seats_map.get(ev.id, 0)
            held_seats = held_seats_map.get(ev.id, 0)
            available_seats = max(0, total_seats - sold_seats - held_seats)
            b_stats = booking_stats_map.get(ev.id, {})

            if ev.ends_at < now:
                phase = 'past'
            elif ev.starts_at <= now <= ev.ends_at:
                phase = 'ongoing'
            else:
                phase = 'upcoming'

            results.append({
                'id': ev.id,
                'name': ev.name,
                'description': ev.description,
                'starts_at': ev.starts_at,
                'ends_at': ev.ends_at,
                'created_at': ev.created_at,
                'phase': phase,
                'venue': {
                    'id': ev.venue.id,
                    'name': ev.venue.name,
                    'city': ev.venue.city,
                    'address': ev.venue.address,
                },
                'organizer': {
                    'id': ev.organizer.id,
                    'organization_name': ev.organizer.organization_name,
                    'username': ev.organizer.user.username,
                    'verified': ev.organizer.verified,
                } if ev.organizer else None,
                'ticket_tiers': [
                    {
                        'id': tier.id,
                        'name': tier.name,
                        'price': str(tier.price),
                    }
                    for tier in ev.ticket_tiers.all()
                ],
                'seat_stats': {
                    'total': total_seats,
                    'sold': sold_seats,
                    'held': held_seats,
                    'available': available_seats,
                },
                'booking_stats': {
                    'total': b_stats.get('total_bookings', 0),
                    'confirmed': b_stats.get('confirmed_bookings', 0),
                    'cancelled': b_stats.get('cancelled_bookings', 0),
                    'revenue': str(b_stats.get('revenue') or Decimal('0.00')),
                },
                'staff_count': staff_count_map.get(ev.id, 0),
            })

        if page is not None:
            return self.get_paginated_response(results)
        return Response(results)


class AdminEventDetailView(generics.GenericAPIView):
    """
    Full event inspection endpoint for administrators.
    Returns event metadata, venue, organizer, tier seat breakdown,
    staff assignments, scan summary, and recent bookings.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request, event_id):
        try:
            ev = Event.objects.select_related(
                'organizer', 'organizer__user', 'venue'
            ).prefetch_related('ticket_tiers').get(id=event_id)
        except Event.DoesNotExist:
            return Response({'error': 'Event not found'}, status=status.HTTP_404_NOT_FOUND)

        now = timezone.now()
        total_seats = EventSeat.objects.filter(event=ev).count()
        sold_seats = ConfirmedSeat.objects.filter(event_seat__event=ev).count()
        held_seats = Hold.objects.filter(
            event_seat__event=ev,
            status=Hold.Status.ACTIVE,
            expires_at__gt=now,
        ).values('event_seat_id').distinct().count()

        # Per-tier seat breakdown
        tier_totals = dict(
            EventSeat.objects.filter(event=ev)
            .values('ticket_tier_id')
            .annotate(count=Count('id'))
            .values_list('ticket_tier_id', 'count')
        )
        tier_sold = dict(
            ConfirmedSeat.objects.filter(event_seat__event=ev)
            .values('event_seat__ticket_tier_id')
            .annotate(count=Count('id'))
            .values_list('event_seat__ticket_tier_id', 'count')
        )

        tiers_data = [
            {
                'id': tier.id,
                'name': tier.name,
                'price': str(tier.price),
                'total_seats': tier_totals.get(tier.id, 0),
                'sold_seats': tier_sold.get(tier.id, 0),
            }
            for tier in ev.ticket_tiers.all()
        ]

        # Staff assignments for this event
        staff_assignments = [
            {
                'id': s.id,
                'user_id': s.user_id,
                'username': s.user.username if s.user else None,
                'email': s.email,
                'role': s.role,
                'role_display': s.get_role_display(),
                'status': s.status,
                'status_display': s.get_status_display(),
                'accepted_at': s.accepted_at,
                'created_at': s.created_at,
            }
            for s in EventStaff.objects.filter(event=ev).select_related('user').order_by('-created_at')
        ]

        # Ticket & Scan stats
        ticket_stats = Ticket.objects.filter(
            booking_item__event_seat__event=ev
        ).aggregate(
            total=Count('id'),
            issued=Count('id', filter=Q(status=Ticket.Status.ISSUED)),
            used=Count('id', filter=Q(status=Ticket.Status.USED)),
            cancelled=Count('id', filter=Q(status=Ticket.Status.CANCELLED)),
        )
        scan_stats = ScanLog.objects.filter(event=ev).aggregate(
            total=Count('id'),
            valid=Count('id', filter=Q(result=ScanLog.Result.VALID)),
            duplicate=Count('id', filter=Q(result=ScanLog.Result.DUPLICATE)),
            invalid=Count('id', filter=Q(result=ScanLog.Result.INVALID)),
        )

        # Recent bookings for this event
        recent_bookings_qs = (
            Booking.objects.filter(items__event_seat__event=ev)
            .distinct()
            .select_related('user')
            .prefetch_related('items__event_seat__seat', 'items__event_seat__ticket_tier')
            .order_by('-created_at')[:20]
        )
        recent_bookings = [
            {
                'id': b.id,
                'customer_username': b.user.username,
                'customer_email': b.user.email,
                'status': b.status,
                'status_display': b.get_status_display(),
                'total_amount': str(b.total_amount),
                'seats': [
                    f"{item.event_seat.seat.row}{item.event_seat.seat.number}"
                    for item in b.items.all()
                    if item.event_seat.event_id == ev.id
                ],
                'created_at': b.created_at,
            }
            for b in recent_bookings_qs
        ]

        # Revenue
        revenue = BookingItem.objects.filter(
            event_seat__event=ev,
            booking__status=Booking.Status.CONFIRMED,
        ).aggregate(total=Sum('price'))['total'] or Decimal('0.00')

        return Response({
            'id': ev.id,
            'name': ev.name,
            'description': ev.description,
            'starts_at': ev.starts_at,
            'ends_at': ev.ends_at,
            'created_at': ev.created_at,
            'updated_at': ev.updated_at,
            'venue': {
                'id': ev.venue.id,
                'name': ev.venue.name,
                'address': ev.venue.address,
                'city': ev.venue.city,
            },
            'organizer': {
                'id': ev.organizer.id,
                'organization_name': ev.organizer.organization_name,
                'bio': ev.organizer.bio,
                'verified': ev.organizer.verified,
                'username': ev.organizer.user.username,
                'email': ev.organizer.user.email,
            } if ev.organizer else None,
            'seat_stats': {
                'total': total_seats,
                'sold': sold_seats,
                'held': held_seats,
                'available': max(0, total_seats - sold_seats - held_seats),
            },
            'revenue': str(revenue),
            'ticket_tiers': tiers_data,
            'ticket_stats': ticket_stats,
            'scan_stats': scan_stats,
            'staff_assignments': staff_assignments,
            'recent_bookings': recent_bookings,
        })


class AdminBookingListView(generics.ListAPIView):
    """
    List all bookings across all customers for administrators.
    Supports filtering by status, event_id, and search by customer/event/booking ID.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]
    pagination_class = PageNumberPagination

    def get_queryset(self):
        queryset = (
            Booking.objects.select_related('user', 'cancellation')
            .prefetch_related(
                'items__event_seat__seat',
                'items__event_seat__event__venue',
                'items__event_seat__ticket_tier',
                'payments',
                'refunds',
            )
            .order_by('-created_at')
        )

        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        event_id = self.request.query_params.get('event_id')
        if event_id:
            queryset = queryset.filter(items__event_seat__event_id=event_id).distinct()

        search = self.request.query_params.get('search', '').strip()
        if search:
            q = (
                Q(user__username__icontains=search)
                | Q(user__email__icontains=search)
                | Q(items__event_seat__event__name__icontains=search)
            )
            if search.isdigit():
                q |= Q(id=int(search))
            queryset = queryset.filter(q).distinct()

        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        bookings = page if page is not None else queryset

        results = []
        for booking in bookings:
            items_data = []
            event_info = None
            for item in booking.items.all():
                es = item.event_seat
                if event_info is None:
                    event_info = {
                        'id': es.event_id,
                        'name': es.event.name,
                        'starts_at': es.event.starts_at,
                        'venue_name': es.event.venue.name,
                    }
                items_data.append({
                    'id': item.id,
                    'seat': f"{es.seat.row}{es.seat.number}",
                    'tier_name': es.ticket_tier.name,
                    'price': str(item.price),
                })

            payments = list(booking.payments.all())
            latest_payment = payments[-1] if payments else None
            refunds = list(booking.refunds.all())

            try:
                cancellation = {
                    'initiator_type': booking.cancellation.initiator_type,
                    'reason': booking.cancellation.reason,
                    'refund_eligible': booking.cancellation.refund_eligible,
                    'refund_amount': str(booking.cancellation.refund_amount),
                    'created_at': booking.cancellation.created_at,
                }
            except Exception:
                cancellation = None

            results.append({
                'id': booking.id,
                'status': booking.status,
                'status_display': booking.get_status_display(),
                'total_amount': str(booking.total_amount),
                'created_at': booking.created_at,
                'updated_at': booking.updated_at,
                'customer': {
                    'id': booking.user.id,
                    'username': booking.user.username,
                    'email': booking.user.email,
                },
                'event': event_info,
                'items': items_data,
                'payment_status': latest_payment.status if latest_payment else None,
                'cancellation': cancellation,
                'refund_status': refunds[-1].status if refunds else None,
            })

        if page is not None:
            return self.get_paginated_response(results)
        return Response(results)


class AdminTicketListView(generics.ListAPIView):
    """
    List all tickets across the platform for administrators.
    Does not expose verification or signed tokens.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]
    pagination_class = PageNumberPagination

    def get_queryset(self):
        queryset = Ticket.objects.select_related(
            'booking_item__booking__user',
            'booking_item__event_seat__seat',
            'booking_item__event_seat__ticket_tier',
            'booking_item__event_seat__event__venue',
        ).order_by('-issued_at')

        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        event_id = self.request.query_params.get('event_id')
        if event_id:
            queryset = queryset.filter(booking_item__event_seat__event_id=event_id)

        search = self.request.query_params.get('search', '').strip()
        if search:
            queryset = queryset.filter(
                Q(ticket_number__icontains=search)
                | Q(booking_item__booking__user__username__icontains=search)
                | Q(booking_item__booking__user__email__icontains=search)
                | Q(booking_item__event_seat__event__name__icontains=search)
            )

        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        tickets = page if page is not None else queryset

        results = [
            {
                'id': t.id,
                'ticket_number': t.ticket_number,
                'status': t.status,
                'status_display': t.get_status_display(),
                'issued_at': t.issued_at,
                'used_at': t.used_at,
                'booking_id': t.booking_item.booking_id,
                'booking_status': t.booking_item.booking.status,
                'customer_username': t.booking_item.booking.user.username,
                'customer_email': t.booking_item.booking.user.email,
                'event_id': t.booking_item.event_seat.event_id,
                'event_name': t.booking_item.event_seat.event.name,
                'venue_name': t.booking_item.event_seat.event.venue.name,
                'seat_row': t.booking_item.event_seat.seat.row,
                'seat_number': t.booking_item.event_seat.seat.number,
                'tier_name': t.booking_item.event_seat.ticket_tier.name,
                'price': str(t.booking_item.price),
            }
            for t in tickets
        ]

        if page is not None:
            return self.get_paginated_response(results)
        return Response(results)
