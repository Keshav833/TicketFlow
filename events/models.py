from django.db import models
from django.db.models import Q
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import router, transaction
from django.utils import timezone

User = get_user_model()


class EventStaffStatus(models.TextChoices):
    """Status choices for EventStaff assignments"""
    INVITED = 'invited', 'Invited'
    ACTIVE = 'active', 'Active'
    REVOKED = 'revoked', 'Revoked'


class Organizer(models.Model):
    """Profile for event organizers"""
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='organizer_profile',
        help_text='User who is the organizer'
    )
    organization_name = models.CharField(
        max_length=255,
        help_text='Name of the organization'
    )
    bio = models.TextField(
        blank=True,
        help_text='Short biography or description'
    )
    verified = models.BooleanField(
        default=False,
        help_text='Whether this organizer has been verified by admin'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['organization_name']

    def __str__(self):
        return self.organization_name


class Venue(models.Model):
    organizer = models.ForeignKey(
        Organizer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="venues",
        help_text="Organizer who owns this venue",
    )
    name = models.CharField(max_length=200)
    address = models.TextField()
    city = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class VenueSpace(models.Model):
    venue = models.ForeignKey(
        Venue,
        on_delete=models.PROTECT,
        related_name="spaces",
    )
    name = models.CharField(max_length=200)
    capacity = models.PositiveIntegerField()
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["venue", "name"],
                name="unique_venue_space_name",
            ),
        ]
        ordering = ["venue_id", "name"]

    def __str__(self):
        return f"{self.venue.name} - {self.name}"


class Seat(models.Model):
    venue = models.ForeignKey(
        Venue,
        on_delete=models.CASCADE,
        related_name="seats",
    )
    space = models.ForeignKey(
        VenueSpace,
        on_delete=models.PROTECT,
        related_name="seats",
        null=True,
        blank=True,
    )

    row = models.CharField(max_length=10)
    number = models.PositiveIntegerField()
    category = models.CharField(
        max_length=50,
        default="Standard",
        help_text="Permanent venue-level seat category (e.g., VIP, Standard, Regular)",
    )

    class Meta:
        constraints = [
            #Ensures that no two seats can have the same row and number within the same venue 
            # (prevents duplicate seating).
            models.UniqueConstraint(
                fields=["venue", "row", "number"],
                name="unique_seat_per_venue",
            ),

            # Ensures that every seat number saved in the database is a positive integer 
            # starting from 1 or higher.
            models.CheckConstraint(
                condition= Q(number__gte = 1),
                name = "seat_number_at_least_one",
            )
        ]

    def __str__(self):
        return f"{self.row}{self.number}"

class Event(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        PENDING_REVIEW = 'pending_review', 'Pending Review'
        PUBLISHED = 'published', 'Published'
        REJECTED = 'rejected', 'Rejected'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    name = models.CharField(max_length=200)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )

    organizer = models.ForeignKey(
        Organizer,
        on_delete=models.PROTECT,
        related_name='events',
        null=True,
        blank=True,
        help_text='Organizer who created this event'
    )

    venue = models.ForeignKey(
        Venue,
        on_delete=models.PROTECT,
        related_name="events",
        help_text="Deprecated; use EventSession.space for scheduled showings.",
    )

    class Meta:
        constraints = [
            models.CheckConstraint( #This makes PostgreSQL reject events whose end time is not later than their start time.
                condition=Q(ends_at__gt=models.F("starts_at")),
                name="event_end_after_start",
            ),
    ]

    description = models.TextField(blank=True)

    starts_at = models.DateTimeField(
        help_text="Deprecated; use EventSession.starts_at for scheduled showings.",
    )
    ends_at = models.DateTimeField(
        help_text="Deprecated; use EventSession.ends_at for scheduled showings.",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class EventSession(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        ON_SALE = "on_sale", "On Sale"
        SOLD_OUT = "sold_out", "Sold Out"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    class SeatingMode(models.TextChoices):
        RESERVED = "reserved", "Reserved Seating"
        GENERAL_ADMISSION = "general_admission", "General Admission"

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="sessions",
    )
    space = models.ForeignKey(
        VenueSpace,
        on_delete=models.PROTECT,
        related_name="sessions",
    )
    starts_at = models.DateTimeField(
        help_text="Timezone-aware session start; stored in UTC.",
    )
    ends_at = models.DateTimeField(
        help_text="Timezone-aware session end; stored in UTC.",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SCHEDULED,
        db_index=True,
    )
    seating_mode = models.CharField(
        max_length=20,
        choices=SeatingMode.choices,
        default=SeatingMode.RESERVED,
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=models.F("starts_at")),
                name="event_session_end_after_start",
            ),
        ]
        indexes = [
            # Supports ordered session lookups for event detail and public session lists.
            models.Index(fields=["event", "starts_at"], name="event_session_event_start_idx"),
            # Supports space schedules and overlap checks by start time.
            models.Index(fields=["space", "starts_at"], name="event_session_space_start_idx"),
        ]
        ordering = ["starts_at", "id"]

    def clean(self):
        super().clean()
        errors = {}
        if self.starts_at and timezone.is_naive(self.starts_at):
            errors["starts_at"] = "Session start time must include a timezone."
        if self.ends_at and timezone.is_naive(self.ends_at):
            errors["ends_at"] = "Session end time must include a timezone."
        if (
            self.starts_at
            and self.ends_at
            and not errors
            and self.ends_at <= self.starts_at
        ):
            errors["ends_at"] = "Session end time must be after its start time."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        using = kwargs.get("using") or router.db_for_write(
            type(self),
            instance=self,
        )
        self.clean()

        with transaction.atomic(using=using):
            space_ids = {self.space_id}
            if self.pk:
                previous_space_id = (
                    type(self).objects.using(using)
                    .filter(pk=self.pk)
                    .values_list("space_id", flat=True)
                    .first()
                )
                if previous_space_id is not None:
                    space_ids.add(previous_space_id)

            # Serializing on the space row makes overlap checks safe against concurrent inserts.
            list(
                VenueSpace.objects.using(using)
                .select_for_update()
                .filter(pk__in=space_ids)
                .order_by("pk")
                .values_list("pk", flat=True)
            )

            if self.status != self.Status.CANCELLED:
                overlapping_sessions = type(self).objects.using(using).filter(
                    space_id=self.space_id,
                    status__in=[
                        status
                        for status, _ in self.Status.choices
                        if status != self.Status.CANCELLED
                    ],
                    starts_at__lt=self.ends_at,
                    ends_at__gt=self.starts_at,
                )
                if self.pk:
                    overlapping_sessions = overlapping_sessions.exclude(pk=self.pk)
                if overlapping_sessions.exists():
                    raise ValidationError(
                        {"space": "This space already has an overlapping session."}
                    )

            super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.event.name} - {self.starts_at:%Y-%m-%d %H:%M}"


class TicketTier(models.Model):
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="ticket_tiers",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(price__gte=0),
                name="ticket_price_nonnegative",
            ),
    ]

    name = models.CharField(max_length=100)
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    def __str__(self):
        return f"{self.event.name} - {self.name}"


class CategoryAllocation(models.Model):
    """Represents a seat category for an EventSession with pricing and inventory tracking."""

    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        INACTIVE = 'inactive', 'Inactive'

    event_session = models.ForeignKey(
        'events.EventSession',
        on_delete=models.CASCADE,
        related_name='category_allocations',
        help_text='The event session this category belongs to'
    )
    name = models.CharField(
        max_length=100,
        help_text='Category name (e.g., "VIP", "General", "Balcony")'
    )
    description = models.TextField(
        blank=True,
        help_text='Optional category description'
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text='Price per seat in this category'
    )
    tracked_total = models.PositiveIntegerField(
        help_text='Total inventory count for this category in the session'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['event_session', 'name'],
                name='unique_category_per_session',
                violation_error_message='A category with this name already exists in this session.'
            ),
            models.CheckConstraint(
                condition=Q(price__gte=0),
                name='category_price_nonnegative',
            ),
            models.CheckConstraint(
                condition=Q(tracked_total__gte=0),
                name='category_tracked_total_nonnegative',
            ),
        ]
        indexes = [
            models.Index(
                fields=['event_session', 'created_at'],
                name='idx_category_session_created',
            ),
            models.Index(
                fields=['event_session', 'name'],
                name='idx_category_session_name',
            ),
        ]

    def __str__(self):
        return f"{self.event_session.event.name} - {self.name}"

    def get_available_inventory(self) -> int:
        """Calculate available = tracked_total - reserved - confirmed."""
        from bookings.models import SessionHold, SessionBookingItem
        reserved = SessionHold.objects.filter(
            category_allocation=self,
            status=SessionHold.Status.ACTIVE
        ).aggregate(total=models.Sum('quantity'))['total'] or 0
        confirmed = SessionBookingItem.objects.filter(
            category_allocation=self,
            status=SessionBookingItem.Status.CONFIRMED
        ).aggregate(total=models.Sum('quantity'))['total'] or 0
        return self.tracked_total - reserved - confirmed

    def get_reserved_count(self) -> int:
        """Count of active session holds for this category."""
        from bookings.models import SessionHold
        return SessionHold.objects.filter(
            category_allocation=self,
            status=SessionHold.Status.ACTIVE
        ).aggregate(total=models.Sum('quantity'))['total'] or 0

    def get_confirmed_count(self) -> int:
        """Count of confirmed session booking items for this category."""
        from bookings.models import SessionBookingItem
        return SessionBookingItem.objects.filter(
            category_allocation=self,
            status=SessionBookingItem.Status.CONFIRMED
        ).aggregate(total=models.Sum('quantity'))['total'] or 0


class EventSeat(models.Model):
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="event_seats",
    )

    seat = models.ForeignKey(
        Seat,
        on_delete=models.PROTECT,
        related_name="event_seats",
    )

    ticket_tier = models.ForeignKey(
        TicketTier,
        on_delete=models.PROTECT,
        related_name="event_seats",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "seat"],
                name="unique_seat_per_event",
            )
        ]

    def __str__(self):
        return f"{self.event.name} - {self.seat}"


class OrganizerApplication(models.Model):
    """
    Application for a customer to become an organizer.
    One PENDING application per user at a time.
    """

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='organizer_application',
        help_text='Customer applying to become an organizer'
    )

    organization_name = models.CharField(
        max_length=255,
        help_text='Name of the organization'
    )

    phone = models.CharField(
        max_length=20,
        blank=True,
        help_text='Contact phone number'
    )

    description = models.TextField(
        blank=True,
        help_text='Description of the organization and event types'
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text='Application status'
    )

    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_applications',
        help_text='Admin who reviewed this application'
    )

    review_note = models.TextField(
        blank=True,
        help_text='Admin notes on approval or rejection reason'
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When the application was reviewed'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text='When the application was submitted'
    )

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['user', 'status']),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.status}"


class EventStaff(models.Model):
    """
    Invitation and assignment of staff members to events.
    Staff can only check in customers for events they have an ACTIVE assignment for.
    
    Status flow:
    - INVITED: Invite sent, awaiting acceptance
    - ACTIVE: Accepted and currently assigned
    - REVOKED: Removed from the event
    """

    Status = EventStaffStatus  # Alias for backward compatibility

    class Role(models.TextChoices):
        GATE_STAFF = 'gate_staff', 'Gate/Entry Staff'
        ORGANIZER = 'event_organizer', 'Event Organizer'

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name='staff_assignments',
        help_text='Event this staff is assigned to'
    )

    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='event_staff_assignments',
        help_text='Staff member assigned to this event (null until accepted)'
    )

    email = models.EmailField(
        help_text='Email of the invited staff member'
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.GATE_STAFF,
        help_text='Role of this staff member at the event'
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.INVITED,
        db_index=True,
        help_text='Status of the invitation/assignment'
    )

    invite_token_hash = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        help_text='SHA-256 hash of the invite token (never store raw token)'
    )

    invited_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='staff_invites_sent',
        help_text='Organizer or admin who sent the invite'
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When the invite expires (48h after creation)'
    )

    accepted_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When the invite was accepted'
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When the assignment was revoked'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text='When the invite was created'
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['event', 'email'],
                condition=Q(status__in=[EventStaffStatus.INVITED, EventStaffStatus.ACTIVE]),
                name='unique_non_revoked_invite_per_event'
            ),
        ]
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['event', 'user', 'status']),
            models.Index(fields=['email', 'status']),
            models.Index(fields=['invite_token_hash']),
            models.Index(fields=['user', 'status']),
        ]

    def __str__(self):
        return f"{self.email} - {self.event.name} ({self.status})"


class ScanLog(models.Model):
    """
    Append-only audit trail of all ticket scan attempts.
    Records every attempt, including failures, for compliance and debugging.
    """

    class Result(models.TextChoices):
        VALID = 'valid', 'Valid Check-In'
        DUPLICATE = 'duplicate', 'Duplicate Scan'
        INVALID = 'invalid', 'Invalid Token'
        CANCELLED = 'cancelled', 'Cancelled Booking'
        REFUNDED = 'refunded', 'Refunded Booking'
        WRONG_EVENT = 'wrong_event', 'Wrong Event'
        OUTSIDE_WINDOW = 'outside_window', 'Outside Entry Window'
        NOT_ASSIGNED = 'not_assigned', 'Staff Not Assigned'

    ticket = models.ForeignKey(
        'bookings.Ticket',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='scan_logs',
        help_text='Ticket scanned (null if token was invalid)'
    )

    event = models.ForeignKey(
        Event,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='scan_logs',
        help_text='Event where the scan occurred, when known'
    )

    staff_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='scan_logs',
        help_text='Staff member who performed the scan'
    )

    result = models.CharField(
        max_length=20,
        choices=Result.choices,
        db_index=True,
        help_text='Result of the scan attempt'
    )

    gate = models.CharField(
        max_length=100,
        blank=True,
        help_text='Gate or entrance identifier (optional)'
    )

    scanned_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text='When the ticket was scanned'
    )

    device_info = models.CharField(
        max_length=255,
        blank=True,
        help_text='Device or app identifier'
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text='Client IP address'
    )

    duplicate_of = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='duplicate_scans',
        help_text='If DUPLICATE, reference to the first scan'
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text='Additional context (e.g., error details)'
    )

    class Meta:
        ordering = ['-scanned_at']
        indexes = [
            models.Index(fields=['event', 'scanned_at']),
            models.Index(fields=['staff_user', 'scanned_at']),
            models.Index(fields=['ticket', 'result']),
            models.Index(fields=['result', 'scanned_at']),
        ]
        verbose_name_plural = 'Scan logs'

    def __str__(self):
        return f"{self.event.name} - {self.result} at {self.scanned_at}"