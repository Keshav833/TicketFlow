"""
Core models for audit logging and system-wide functionality.
"""

from django.db import models
from django.contrib.auth import get_user_model
from django.contrib.postgres.fields import JSONField as PostgresJSONField
import json

User = get_user_model()


class AuditLog(models.Model):
    """
    Centralized audit trail for sensitive actions.
    Records all important operations for compliance and debugging.
    """

    class Action(models.TextChoices):
        # Ticket check-in
        TICKET_CHECK_IN = 'ticket_check_in', 'Ticket Check-In'
        TICKET_DUPLICATE_CHECK_IN = 'ticket_duplicate_check_in', 'Duplicate Check-In'

        # Booking cancellations
        BOOKING_CANCELLED_BY_CUSTOMER = 'booking_cancelled_customer', 'Booking Cancelled (Customer)'
        BOOKING_CANCELLED_BY_STAFF = 'booking_cancelled_staff', 'Booking Cancelled (Staff)'
        BOOKING_CANCELLED_BY_SYSTEM = 'booking_cancelled_system', 'Booking Cancelled (System)'

        # Refunds
        REFUND_REQUESTED = 'refund_requested', 'Refund Requested'
        REFUND_APPROVED = 'refund_approved', 'Refund Approved'
        REFUND_PROCESSED = 'refund_processed', 'Refund Processed'
        REFUND_FAILED = 'refund_failed', 'Refund Failed'

        # Role changes
        ROLE_PROMOTED_TO_ADMIN = 'role_promoted_admin', 'User Promoted to Admin'
        ROLE_PROMOTED_TO_ORGANIZER = 'role_promoted_organizer', 'User Promoted to Organizer'
        ROLE_PROMOTED_TO_STAFF = 'role_promoted_staff', 'User Promoted to Staff'
        ROLE_DEMOTED_TO_CUSTOMER = 'role_demoted_customer', 'User Demoted to Customer'

        # Event staff assignment
        STAFF_ASSIGNED_TO_EVENT = 'staff_assigned_event', 'Staff Assigned to Event'
        STAFF_REMOVED_FROM_EVENT = 'staff_removed_event', 'Staff Removed from Event'
        STAFF_INVITED = 'staff_invited', 'Staff Invited to Event'
        STAFF_ACCEPTED = 'staff_accepted', 'Staff Accepted Invite'
        STAFF_REVOKED = 'staff_revoked', 'Staff Access Revoked'

        # Organizer applications
        APPLICATION_SUBMITTED = 'application_submitted', 'Organizer Application Submitted'
        APPLICATION_APPROVED = 'application_approved', 'Organizer Application Approved'
        APPLICATION_REJECTED = 'application_rejected', 'Organizer Application Rejected'

        # Event management
        EVENT_CREATED = 'event_created', 'Event Created'
        EVENT_UPDATED = 'event_updated', 'Event Updated'
        EVENT_CANCELLED = 'event_cancelled', 'Event Cancelled'
        EVENT_PUBLISHED = 'event_published', 'Event Published'

    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
        help_text='User who performed the action (null for system actions)'
    )

    action = models.CharField(
        max_length=50,
        choices=Action.choices,
        db_index=True,
        help_text='Type of action performed'
    )

    target_type = models.CharField(
        max_length=50,
        choices=[
            ('ticket', 'Ticket'),
            ('booking', 'Booking'),
            ('refund', 'Refund'),
            ('user', 'User'),
            ('event', 'Event'),
            ('event_staff', 'Event Staff'),
            ('organizer_application', 'Organizer Application'),
        ],
        help_text='Type of object being acted upon'
    )

    target_id = models.IntegerField(
        help_text='ID of the target object'
    )

    # Use regular JSONField for compatibility across DB backends
    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text='Additional context: customer_name, event_name, before/after values, reason, etc.'
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text='Client IP address for forensics'
    )

    timestamp = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text='When the action occurred'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text='When this log entry was created'
    )

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['action', 'timestamp']),
            models.Index(fields=['actor', 'timestamp']),
            models.Index(fields=['target_type', 'target_id']),
        ]
        verbose_name_plural = 'Audit logs'

    def __str__(self):
        return f"{self.get_action_display()} on {self.get_target_type_display()} #{self.target_id} by {self.actor} at {self.timestamp}"

    @classmethod
    def log_action(cls, action, actor, target_type, target_id, metadata=None, ip_address=None):
        """
        Convenience method to create an audit log entry.
        
        Args:
            action: AuditLog.Action choice
            actor: User instance or None for system actions
            target_type: Type of object (ticket, booking, user, etc.)
            target_id: ID of the target object
            metadata: Dict of additional context
            ip_address: Client IP address
            
        Returns:
            Created AuditLog instance
        """
        return cls.objects.create(
            action=action,
            actor=actor,
            target_type=target_type,
            target_id=target_id,
            metadata=metadata or {},
            ip_address=ip_address,
        )

    def get_context_display(self):
        """Return human-readable context from metadata"""
        parts = []
        if self.metadata.get('customer_name'):
            parts.append(f"Customer: {self.metadata['customer_name']}")
        if self.metadata.get('event_name'):
            parts.append(f"Event: {self.metadata['event_name']}")
        if self.metadata.get('reason'):
            parts.append(f"Reason: {self.metadata['reason']}")
        return ' | '.join(parts) if parts else '—'
