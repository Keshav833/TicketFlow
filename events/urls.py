from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    EventSeatListView,
    EventSessionListView,
    EventViewSet,
    VenueViewSet,
    VenueSpaceViewSet,
    OrganizerEventCreateView,
    OrganizerEventUpdateView,
    OrganizerEventDeleteView,
    OrganizerEventDetailView,
    OrganizerEventListView,
    OrganizerDashboardStatsView,
    OrganizerVenueCreateView,
    OrganizerVenueUpdateView,
    OrganizerVenueSpaceCreateView,
    OrganizerVenueSpaceUpdateView,
    OrganizerSpaceGenerateSeatsView,
    OrganizerSpaceBulkAssignCategoryView,
    OrganizerVenueSpaceAvailabilityView,
    # Phase 2: Applications & Staff
    OrganizerApplicationCreateView,
    OrganizerApplicationListView,
    OrganizerApplicationApproveView,
    OrganizerApplicationRejectView,
    EventStaffInviteView,
    EventStaffAcceptInviteView,
    EventStaffListView,
    EventStaffRevokeView,
)
from .buyer_attendee_views import (
    EventDashboardStatsView,
    EventBuyersListView,
    EventBuyerDetailView,
    EventAttendeesListView,
)

router = DefaultRouter()
router.register("events", EventViewSet, basename="event")
router.register("venues", VenueViewSet, basename="venue")
router.register("venue-spaces", VenueSpaceViewSet, basename="venue-space")

urlpatterns = [
    # Public event browsing
    path(
        "events/<int:event_id>/sessions/",
        EventSessionListView.as_view(),
        name="event-sessions",
    ),
    path(
        "events/<int:event_id>/seats/",
        EventSeatListView.as_view(),
        name="event-seats",
    ),
    
    # Organizer event management
    path("organizer/events/create/", OrganizerEventCreateView.as_view(), name="organizer-event-create"),
    path("organizer/events/", OrganizerEventListView.as_view(), name="organizer-event-list"),
    path("organizer/events/<int:event_id>/", OrganizerEventDetailView.as_view(), name="organizer-event-detail"),
    path("organizer/events/<int:event_id>/update/", OrganizerEventUpdateView.as_view(), name="organizer-event-update"),
    path("organizer/events/<int:event_id>/delete/", OrganizerEventDeleteView.as_view(), name="organizer-event-delete"),
    path("organizer/dashboard/stats/", OrganizerDashboardStatsView.as_view(), name="organizer-dashboard-stats"),
    path("organizer/venues/", OrganizerVenueCreateView.as_view(), name="organizer-venue-create"),
    path("organizer/venues/<int:venue_id>/", OrganizerVenueUpdateView.as_view(), name="organizer-venue-update"),
    path("organizer/venues/<int:venue_id>/spaces/", OrganizerVenueSpaceCreateView.as_view(), name="organizer-venue-space-create"),
    path("organizer/venues/<int:venue_id>/spaces/<int:space_id>/", OrganizerVenueSpaceUpdateView.as_view(), name="organizer-venue-space-update"),
    path("organizer/venues/<int:venue_id>/spaces/<int:space_id>/generate-seats/", OrganizerSpaceGenerateSeatsView.as_view(), name="organizer-space-generate-seats"),
    path("organizer/venues/<int:venue_id>/spaces/<int:space_id>/seats/category/", OrganizerSpaceBulkAssignCategoryView.as_view(), name="organizer-space-assign-seat-category"),
    path("organizer/venue-spaces/availability/", OrganizerVenueSpaceAvailabilityView.as_view(), name="organizer-venue-space-availability"),
    
    # Phase 2: Organizer Applications
    path("organizer/apply/", OrganizerApplicationCreateView.as_view(), name="organizer-apply"),
    path("admin/organizer-applications/", OrganizerApplicationListView.as_view(), name="admin-organizer-applications"),
    path("admin/organizer-applications/<int:app_id>/approve/", OrganizerApplicationApproveView.as_view(), name="admin-organizer-approve"),
    path("admin/organizer-applications/<int:app_id>/reject/", OrganizerApplicationRejectView.as_view(), name="admin-organizer-reject"),
    
    # Phase 2: Event Staff Management
    path("events/<int:event_id>/staff/invite/", EventStaffInviteView.as_view(), name="staff-invite"),
    path("staff/accept-invite/", EventStaffAcceptInviteView.as_view(), name="staff-accept-invite"),
    path("events/<int:event_id>/staff/", EventStaffListView.as_view(), name="staff-list"),
    path("events/<int:event_id>/staff/<int:staff_id>/revoke/", EventStaffRevokeView.as_view(), name="staff-revoke"),

    # Buyer & Attendee Management
    path("organizer/events/<int:event_id>/dashboard/stats/", EventDashboardStatsView.as_view(), name="event-dashboard-stats"),
    path("organizer/events/<int:event_id>/buyers/", EventBuyersListView.as_view(), name="event-buyers-list"),
    path("organizer/events/<int:event_id>/buyers/<int:buyer_id>/", EventBuyerDetailView.as_view(), name="event-buyer-detail"),
    path("organizer/events/<int:event_id>/attendees/", EventAttendeesListView.as_view(), name="event-attendees-list"),

    path("", include(router.urls)),
]