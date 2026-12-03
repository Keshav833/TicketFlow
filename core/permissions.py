"""
Role-based permission classes for Django REST Framework.

Uses the new User.role field (ADMIN, ORGANIZER, STAFF, CUSTOMER) instead of is_staff.
Implements object-level permissions for organizer and staff isolation.
"""

from rest_framework import permissions
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()


class IsAdminRole(permissions.BasePermission):
    """
    Allows access only to users with ADMIN role.
    Replaces IsAdminUser to use role-based access control.
    """
    message = "Only administrators can access this resource."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.ADMIN
        )


class IsOrganizerRole(permissions.BasePermission):
    """
    Allows access only to users with ORGANIZER role or ADMIN.
    """
    message = "Only event organizers and administrators can access this resource."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role in (User.Role.ORGANIZER, User.Role.ADMIN)
        )


class IsStaffRole(permissions.BasePermission):
    """
    Allows access only to users with STAFF role or ADMIN.
    """
    message = "Only staff members and administrators can access this resource."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role in (User.Role.STAFF, User.Role.ADMIN)
        )


class IsEventOrganizerOrAdmin(permissions.BasePermission):
    """
    Object-level permission: user must be the event's organizer or an admin.
    Returns 404 for unauthorized access (does not leak existence).
    """
    message = "You do not have permission to access this event."

    def has_object_permission(self, request, view, obj):
        # Admins can access any event
        if request.user.role == User.Role.ADMIN:
            return True

        # Event organizers can access their own events
        # obj can be an Event or something with an event FK
        event = obj if hasattr(obj, 'organizer') else getattr(obj, 'event', None)
        if event and hasattr(event.organizer, 'user'):
            return event.organizer.user == request.user

        return False


class IsAssignedGateStaff(permissions.BasePermission):
    """
    Object-level permission: staff must have an ACTIVE EventStaff assignment for this event.
    Returns 403 if not assigned (prevents scanning without proper setup).
    """
    message = "You are not assigned to this event as staff."

    def has_object_permission(self, request, view, obj):
        from events.models import EventStaff

        # Admins can access any event (bypass staff check)
        if request.user.role == User.Role.ADMIN:
            return True

        # Staff must have an ACTIVE assignment to the event
        if request.user.role == User.Role.STAFF:
            event = obj if hasattr(obj, 'id') else getattr(obj, 'event', None)
            
            if event is None:
                return False

            # Check for ACTIVE assignment (not INVITED or REVOKED)
            assignment = EventStaff.objects.filter(
                event=event,
                user=request.user,
                status=EventStaff.Status.ACTIVE
            ).first()
            
            if assignment:
                # Check if assignment has expired
                if assignment.expires_at and assignment.expires_at < timezone.now():
                    return False
                return True

        return False


class IsCustomer(permissions.BasePermission):
    """
    Allows access only to CUSTOMER users.
    """
    message = "Only customers can access this resource."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.CUSTOMER
        )


class IsEventOrganizer(permissions.BasePermission):
    """Object-level permission: user must be the event's organizer (not admins).
    Used for organizer-specific operations.
    """
    message = "You do not have permission to access this event."

    def has_object_permission(self, request, view, obj):
        # Event organizers can access their own events
        # obj can be an Event or something with an event FK
        event = obj if hasattr(obj, 'organizer') else getattr(obj, 'event', None)
        if event and hasattr(event.organizer, 'user'):
            return event.organizer.user == request.user

        return False
