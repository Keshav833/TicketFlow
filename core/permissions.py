"""
Role-based permission classes for DRF views.

Supports both class-level (list/create) and object-level (detail/update) permissions.
"""

from rest_framework import permissions
from django.contrib.auth import get_user_model

User = get_user_model()


class IsAdminRole(permissions.BasePermission):
    """
    Allows access only to users with ADMIN role.
    Replaces IsAdminUser but uses the new role field instead of is_staff/is_superuser.
    """
    message = "You do not have permission to perform this action."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.ADMIN
        )


class IsOrganizerRole(permissions.BasePermission):
    """
    Allows access only to users with ORGANIZER role or ADMIN.
    Used for organizer-specific endpoints.
    """
    message = "Only event organizers and administrators can access this."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role in (User.Role.ORGANIZER, User.Role.ADMIN)
        )


class IsEventOrganizer(permissions.BasePermission):
    """
    Object-level permission: user must be the organizer of the event.
    Admins bypass this check.
    """
    message = "You do not have permission to access this event."

    def has_object_permission(self, request, view, obj):
        # Admin can access anything
        if request.user.role == User.Role.ADMIN:
            return True

        # Event organizers can access their own events
        if hasattr(obj, 'organizer') and hasattr(obj.organizer, 'user'):
            return obj.organizer.user == request.user

        return False


class IsAssignedStaff(permissions.BasePermission):
    """
    Object-level permission: staff must be assigned to this event.
    Admins bypass this check.
    """
    message = "You are not assigned to this event."

    def has_object_permission(self, request, view, obj):
        # Admin can check in anywhere
        if request.user.role == User.Role.ADMIN:
            return True

        # Staff must be assigned to the event
        if request.user.role == User.Role.STAFF:
            # obj can be an Event or Ticket; find the Event
            event = None
            if hasattr(obj, 'event'):  # EventSeat, Booking
                event = obj.event
            elif hasattr(obj, 'booking_item'):  # Ticket
                event = obj.booking_item.event_seat.event
            elif hasattr(obj, 'id') and hasattr(obj, 'name'):  # Assume Event
                event = obj

            if event:
                from events.models import EventStaff
                return EventStaff.objects.filter(
                    event=event,
                    user=request.user,
                    role=EventStaff.Role.GATE_STAFF
                ).exists()

        return False


class IsStaffRole(permissions.BasePermission):
    """
    Allows access only to users with STAFF role or ADMIN.
    Used for gate/venue staff endpoints.
    """
    message = "Only staff members and administrators can access this."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role in (User.Role.STAFF, User.Role.ADMIN)
        )


class IsCustomerRole(permissions.BasePermission):
    """
    Allows access only to customers (non-staff).
    """
    message = "This endpoint is for customers only."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.CUSTOMER
        )
