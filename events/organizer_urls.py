"""
URL routing for organizer event management endpoints.
"""

from django.urls import path
from .views import (
    OrganizerEventListView,
    OrganizerEventDetailView,
    OrganizerEventCreateView,
    OrganizerEventUpdateView,
    OrganizerEventDeleteView,
    OrganizerDashboardStatsView,
)

urlpatterns = [
    # Organizer event management
    path(
        'organizer/events/',
        OrganizerEventListView.as_view(),
        name='organizer-event-list'
    ),
    path(
        'organizer/events/create/',
        OrganizerEventCreateView.as_view(),
        name='organizer-event-create'
    ),
    path(
        'organizer/events/<int:event_id>/',
        OrganizerEventDetailView.as_view(),
        name='organizer-event-detail'
    ),
    path(
        'organizer/events/<int:event_id>/update/',
        OrganizerEventUpdateView.as_view(),
        name='organizer-event-update'
    ),
    path(
        'organizer/events/<int:event_id>/delete/',
        OrganizerEventDeleteView.as_view(),
        name='organizer-event-delete'
    ),
    # Organizer dashboard
    path(
        'organizer/dashboard/stats/',
        OrganizerDashboardStatsView.as_view(),
        name='organizer-dashboard-stats'
    ),
]
