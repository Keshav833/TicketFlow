from django.contrib import admin
from .models import (
    Event,
    EventSeat,
    EventSession,
    Seat,
    TicketTier,
    Venue,
    VenueSpace,
)


@admin.register(VenueSpace)
class VenueSpaceAdmin(admin.ModelAdmin):
    list_display = ("name", "venue", "capacity", "is_active")
    list_filter = ("venue", "is_active")
    search_fields = ("name", "venue__name", "venue__city")


@admin.register(EventSession)
class EventSessionAdmin(admin.ModelAdmin):
    list_display = ("event", "space", "starts_at", "ends_at", "status", "seating_mode")
    list_filter = ("status", "seating_mode", "space__venue")
    search_fields = ("event__name", "space__name", "space__venue__name")


admin.site.register(Venue)
admin.site.register(Seat)
admin.site.register(EventSeat)
admin.site.register(Event)
admin.site.register(TicketTier)
