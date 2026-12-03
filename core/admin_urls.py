"""
URL routing for admin dashboard endpoints.
"""

from django.urls import path
from .admin_views import (
    AdminUserListView,
    AdminUserRoleAssignmentView,
    AdminStaffAssignmentView,
    AdminStaffAssignmentDetailView,
    AdminPaymentAnalyticsView,
    AdminRefundTrackingView,
    AdminSystemHealthView,
    AdminEventListView,
    AdminEventDetailView,
    AdminBookingListView,
    AdminTicketListView,
)
from bookings.admin_dashboard import (
    AdminAuditLogListView,
    AdminRefundListView,
    AdminRefundUpdateView,
    AdminEventAnalyticsView,
)

urlpatterns = [
    # User management
    path(
        'admin/users/',
        AdminUserListView.as_view(),
        name='admin-user-list'
    ),
    path(
        'admin/users/<int:user_id>/role/',
        AdminUserRoleAssignmentView.as_view(),
        name='admin-user-role-assignment'
    ),

    # Staff assignments
    path(
        'admin/staff-assignments/',
        AdminStaffAssignmentView.as_view(),
        name='admin-staff-assignment'
    ),
    path(
        'admin/staff-assignments/<int:assignment_id>/',
        AdminStaffAssignmentDetailView.as_view(),
        name='admin-staff-assignment-detail'
    ),

    # Events, bookings & tickets oversight
    path(
        'admin/events/',
        AdminEventListView.as_view(),
        name='admin-event-list'
    ),
    path(
        'admin/events/analytics/',
        AdminEventAnalyticsView.as_view(),
        name='admin-event-analytics'
    ),
    path(
        'admin/events/<int:event_id>/',
        AdminEventDetailView.as_view(),
        name='admin-event-detail'
    ),
    path(
        'admin/bookings/',
        AdminBookingListView.as_view(),
        name='admin-booking-list'
    ),
    path(
        'admin/tickets/',
        AdminTicketListView.as_view(),
        name='admin-ticket-list'
    ),

    # Analytics, Refunds & Audit Log
    path(
        'admin/analytics/payments/',
        AdminPaymentAnalyticsView.as_view(),
        name='admin-payment-analytics'
    ),
    path(
        'admin/tracking/refunds/',
        AdminRefundTrackingView.as_view(),
        name='admin-refund-tracking'
    ),
    path(
        'admin/refunds/',
        AdminRefundListView.as_view(),
        name='admin-refund-list'
    ),
    path(
        'admin/refunds/<int:refund_id>/update/',
        AdminRefundUpdateView.as_view(),
        name='admin-refund-update'
    ),
    path(
        'admin/audit-log/',
        AdminAuditLogListView.as_view(),
        name='admin-audit-log'
    ),

    # System health
    path(
        'admin/system/health/',
        AdminSystemHealthView.as_view(),
        name='admin-system-health'
    ),
]
