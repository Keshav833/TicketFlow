"""
URL routing for admin dashboard endpoints.
"""

from django.urls import path
from .admin_views import (
    AdminUserListView,
    AdminUserRoleAssignmentView,
    AdminStaffAssignmentView,
    AdminPaymentAnalyticsView,
    AdminRefundTrackingView,
    AdminSystemHealthView,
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

    # Analytics & Tracking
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

    # System health
    path(
        'admin/system/health/',
        AdminSystemHealthView.as_view(),
        name='admin-system-health'
    ),
]
