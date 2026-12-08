import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone
from events.models import EventSeat
from django.db.models import Q #add filter feature to django with OR ,NOT

class Booking(models.Model):

    class Status(models.TextChoices): #restricts application-level status choices to our defined values.
        HELD = "held", "Held"
        PAYMENT_PENDING = "payment_pending", "Payment Pending"
        CONFIRMED = "confirmed", "Confirmed"
        REFUND_PENDING = "refund_pending", "Refund Pending"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"
        REFUNDED = "refunded", "Refunded"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,#references our custom user model without hardcoding its class.
        on_delete=models.PROTECT,#prevents deleting a user who has booking records.
        related_name="bookings",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(total_amount__gte=0),
                name="booking_total_nonnegative",
            ),
    ]

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.HELD,
    )

    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Booking #{self.pk} - {self.status}"
    


class BookingItem(models.Model):
    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="items",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(price__gte=0),
                name="booking_item_price_nonnegative",
            ),
    ]

    event_seat = models.ForeignKey(
        EventSeat,
        on_delete=models.PROTECT,
        related_name="booking_items",
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.booking_id} - {self.event_seat_id}"


class ConfirmedSeat(models.Model):
    """The database-backed inventory allocation for a confirmed seat."""

    event_seat = models.OneToOneField(
        EventSeat,
        on_delete=models.PROTECT,
        related_name="confirmed_allocation",
    )
    booking_item = models.OneToOneField(
        BookingItem,
        on_delete=models.PROTECT,
        related_name="confirmed_allocation",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Confirmed allocation for event seat {self.event_seat_id}"


class BookingCancellation(models.Model):
    """Auditable record for customer- or staff-initiated booking cancellations."""

    class Initiator(models.TextChoices):
        CUSTOMER = "customer", "Customer"
        STAFF = "staff", "Staff"
        SYSTEM = "system", "System"
        EVENT_CANCELLED = "event_cancelled", "Event Cancelled"

    booking = models.OneToOneField(
        Booking,
        on_delete=models.PROTECT,
        related_name="cancellation",
    )
    initiator_type = models.CharField(
        max_length=30,
        choices=Initiator.choices,
        default=Initiator.CUSTOMER,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="booking_cancellations",
    )
    reason = models.TextField(blank=True, default="")
    refund_eligible = models.BooleanField(default=False)
    refund_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Cancellation for Booking #{self.booking_id} ({self.initiator_type})"

    

class Hold(models.Model):

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        EXPIRED = "expired", "Expired"
        CONVERTED = "converted", "Converted"
        CANCELLED = "cancelled", "Cancelled"

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event_seat"],
                condition=models.Q(status="active"),
                name="unique_active_hold_per_event_seat",
            ),
    ]

    event_seat = models.ForeignKey(
        EventSeat,
        on_delete=models.PROTECT,
        related_name="holds",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="holds",
    )

    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="holds",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    # We use expires_at rather than storing "10 minutes" as a duration.
    # When creating a hold, we'll calculate its expiry time.

    def __str__(self):
        return f"Hold #{self.pk} - {self.status}"

class Payment(models.Model):

    
    class Status(models.TextChoices):
        CREATING = "creating", "Creating"
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        REFUND_PENDING = "refund_pending", "Refund Pending"
        REFUNDED = "refunded", "Refunded"


    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gte=0),
                name="payment_amount_nonnegative",
            ),
    ]

    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="payments",
    )

    provider = models.CharField(
        max_length=30,
        default="razorpay",
    )

    provider_payment_id = models.CharField(
        max_length=255,
        blank=True,
    )

    provider_order_id = models.CharField(
    max_length=100,
    blank=True,
    db_index=True,
    )

    provider_refund_id = models.CharField(
        max_length=255,
        blank=True,
    )

    #The unique idempotency_key gives us a database-level guarantee that the same key cannot be recorded twice.
    idempotency_key = models.CharField(
        max_length=255,
        unique=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Payment #{self.pk} - {self.status}"


class Refund(models.Model):
    """A provider refund request and its independently verified outcome."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUBMITTED = "submitted", "Submitted"
        PROCESSED = "processed", "Processed"
        FAILED = "failed", "Failed"

    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="refunds",
    )
    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name="refunds",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    idempotency_key = models.CharField(max_length=255, unique=True)
    provider_refund_id = models.CharField(max_length=255, blank=True, db_index=True)
    provider_status = models.CharField(max_length=64, blank=True)
    provider_created_at = models.DateTimeField(null=True, blank=True)
    provider_metadata = models.JSONField(default=dict, blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    failed_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="refund_amount_positive",
            ),
        ]
        indexes = [
            models.Index(fields=["payment", "status"]),
            models.Index(fields=["booking", "status"]),
        ]

    def __str__(self):
        return f"Refund #{self.pk} - {self.status}"


class PaymentReconciliationAttempt(models.Model):
    """Audit trail for automatic and staff-requested provider reconciliation."""

    class Source(models.TextChoices):
        PERIODIC = "periodic", "Periodic"
        STAFF = "staff", "Staff"

    class Outcome(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        FAILED = "failed", "Failed"
        REFUND_QUEUED = "refund_queued", "Refund Queued"
        NO_CHANGE = "no_change", "No Change"
        UNCERTAIN = "uncertain", "Uncertain"
        ERROR = "error", "Error"

    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name="reconciliation_attempts",
    )
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payment_reconciliation_attempts",
    )
    source = models.CharField(max_length=20, choices=Source.choices)
    outcome = models.CharField(max_length=20, choices=Outcome.choices)
    provider_snapshot = models.JSONField(default=dict, blank=True)
    detail = models.CharField(max_length=500, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["payment", "created_at"])]

    def __str__(self):
        return f"Reconciliation {self.payment_id}: {self.outcome}"



class ProcessedWebhookEvent(models.Model):
    event_id = models.CharField(
        max_length=255,
        unique=True,
    )

    event_type = models.CharField(
        max_length=100,
    )

    processed_at = models.DateTimeField(
        auto_now_add=True,
    )

    def __str__(self):
        return f"{self.event_type}: {self.event_id}"


class OutboxEvent(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        DISPATCHED = "dispatched", "Dispatched"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    event_type = models.CharField(max_length=64)
    aggregate_id = models.BigIntegerField(db_index=True)
    idempotency_key = models.CharField(max_length=255, unique=True, db_index=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    payload = models.JSONField(default=dict, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    available_at = models.DateTimeField(default=timezone.now)
    locked_at = models.DateTimeField(null=True, blank=True)
    dispatched_at = models.DateTimeField(null=True, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "available_at", "created_at"]),
            models.Index(fields=["event_type", "aggregate_id"]),
        ]

    def __str__(self):
        return f"{self.event_type}:{self.aggregate_id} ({self.status})"


class BookingEmailDelivery(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    booking = models.OneToOneField(
        Booking,
        on_delete=models.PROTECT,
        related_name="email_delivery",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    attempts = models.PositiveIntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")
    locked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "updated_at"]),
        ]

    def __str__(self):
        return f"Email delivery for booking {self.booking_id}: {self.status}"


class Ticket(models.Model):

    class Status(models.TextChoices):
        ISSUED = "issued", "Issued"
        USED = "used", "Used"
        CANCELLED = "cancelled", "Cancelled"

    booking_item = models.OneToOneField(
        BookingItem,
        on_delete=models.PROTECT,
        related_name="ticket",
        null=True,
        blank=True,
    )

    session_booking_item = models.OneToOneField(
        "bookings.SessionBookingItem",
        on_delete=models.PROTECT,
        related_name="ticket",
        null=True,
        blank=True,
    )

    ticket_number = models.CharField(
        max_length=30,
        unique=True,
    )

    # Phase 3: Add token_type and signed_token for JWT/HMAC support
    class TokenType(models.TextChoices):
        UUID = 'uuid', 'UUID (Legacy)'
        SIGNED = 'signed', 'Signed JWT/HMAC'

    verification_token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        help_text='Legacy UUID token (Phase 1 backward compat)'
    )

    token_type = models.CharField(
        max_length=20,
        choices=TokenType.choices,
        default=TokenType.UUID,
        help_text='Type of token: UUID (legacy) or Signed JWT/HMAC'
    )

    signed_token = models.CharField(
        max_length=500,
        blank=True,
        null=True,
        unique=True,
        help_text='JWT or HMAC-signed token (Phase 3+)'
    )

    qr_code = models.ImageField(
    upload_to="tickets/qr_codes/",
    blank=True,
    null=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ISSUED,
        db_index=True,
    )

    issued_at = models.DateTimeField(auto_now_add=True)

    used_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        indexes = [
            models.Index(fields=['status', 'issued_at']),
            models.Index(fields=['booking_item', 'status']),
        ]

    def __str__(self):
        return f"Ticket {self.ticket_number} - {self.status}"


class SessionSeat(models.Model):
    """
    Inventory allocation for reserved seating per session.
    Replaces EventSeat as the booking unit for session-based events.
    Phase 2.1: Session-based inventory for reserved seating.
    """
    
    class Status(models.TextChoices):
        AVAILABLE = 'available', 'Available'
        HELD = 'held', 'Held'
        SOLD = 'sold', 'Sold'
    
    session = models.ForeignKey(
        'events.EventSession',
        on_delete=models.PROTECT,
        related_name='session_seats',
        help_text='The session this seat belongs to',
    )
    
    seat = models.ForeignKey(
        'events.Seat',
        on_delete=models.PROTECT,
        related_name='session_seats',
        help_text='Physical seat in the venue',
    )
    
    tier = models.ForeignKey(
        'events.TicketTier',
        on_delete=models.PROTECT,
        related_name='session_seats',
        help_text='Pricing tier for this seat',
    )
    
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.AVAILABLE,
        db_index=True,
        help_text='Inventory status for this seat in this session',
    )
    
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        help_text='Price snapshot at time of allocation; may differ from current tier price',
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'bookings_sessionseat'
        verbose_name = 'Session Seat'
        verbose_name_plural = 'Session Seats'
        ordering = ['session', 'seat']
        constraints = [
            models.UniqueConstraint(
                fields=['session', 'seat'],
                name='unique_session_seat',
                violation_error_message='This seat is already allocated to this session',
            ),
            models.CheckConstraint(
                condition=Q(price__gte=0) | Q(price__isnull=True),
                name='session_seat_price_nonnegative',
                violation_error_message='Session seat price must be non-negative',
            ),
        ]
        indexes = [
            models.Index(fields=['session', 'status'], name='sessionseat_session_status_idx'),
            models.Index(fields=['seat', 'status'], name='sessionseat_seat_status_idx'),
        ]
    
    def __str__(self):
        return f"Session {self.session_id} - {self.seat} ({self.status})"



class SessionHold(models.Model):
    """
    Represents a temporary hold on a SessionSeat for 10 minutes.
    
    When a customer selects seats for a specific session, a hold is created
    to reserve them while they proceed to payment. If payment is not completed
    within 10 minutes, the hold expires and the seat becomes available again.
    """
    
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        EXPIRED = 'expired', 'Expired'
        CONVERTED = 'converted', 'Converted'  # Hold → confirmed booking
        CANCELLED = 'cancelled', 'Cancelled'
    
    # The session seat being held
    session_seat = models.ForeignKey(
        SessionSeat,
        on_delete=models.PROTECT,
        related_name='holds',
        help_text='The session seat being held',
    )
    
    # The booking this hold belongs to (links to payment flow)
    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name='session_holds',
        help_text='The booking containing this hold',
    )
    
    # The user who created the hold
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='session_holds',
        help_text='The user who holds this seat',
    )
    
    # Hold status: ACTIVE, EXPIRED, CONVERTED, CANCELLED
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
        help_text='Hold status (ACTIVE means seat is reserved)',
    )
    
    # Timestamp when this hold expires (typically now + 10 minutes)
    expires_at = models.DateTimeField(
        help_text='Timestamp when hold expires; if not converted by then, seat is released',
    )
    
    # Phase 4.1: Cancellation support
    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Timestamp when hold was cancelled by user',
    )
    
    cancellation_reason = models.TextField(
        null=True,
        blank=True,
        help_text='Reason for cancellation (if provided by user)',
    )
    
    # Phase 4.2: Expiry warning email tracking
    warning_email_sent = models.BooleanField(
        default=False,
        help_text='Whether 1-minute expiry warning email has been sent',
    )
    
    warning_sent_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Timestamp when warning email was sent',
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'bookings_sessionhold'
        verbose_name = 'Session Hold'
        verbose_name_plural = 'Session Holds'
        ordering = ['-created_at']
        
        # Enforce: only one active hold per session seat at any time
        constraints = [
            models.UniqueConstraint(
                fields=['session_seat'],
                condition=models.Q(status='active'),
                name='unique_active_hold_per_session_seat',
                violation_error_message='Seat already held in this session',
            ),
        ]
        
        # Indexes for rapid queries
        indexes = [
            models.Index(fields=['session_seat', 'status'], name='sessionhold_seat_status_idx'),
            models.Index(fields=['expires_at', 'status'], name='sessionhold_expires_status_idx'),
            models.Index(fields=['booking', 'status'], name='sessionhold_booking_status_idx'),
            models.Index(fields=['user', 'status'], name='sessionhold_user_status_idx'),
        ]
    
    def __str__(self):
        return f"SessionHold #{self.pk} - {self.session_seat} ({self.status})"



class SessionBookingItem(models.Model):
    """
    Represents a confirmed seat in a booking for a specific session.

    When a hold is converted to a confirmed booking (payment verified),
    a SessionBookingItem is created to record the confirmed seat.

    Unlike Hold (temporary), BookingItem (confirmed) is permanent until
    the booking is cancelled or refunded.
    """

    # The session seat being booked
    session_seat = models.ForeignKey(
        SessionSeat,
        on_delete=models.PROTECT,
        related_name='booking_items',
        help_text='The confirmed session seat',
    )

    # The booking containing this item
    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name='session_items',
        help_text='The booking containing this confirmed seat',
    )

    # Optional category allocation for category-based seating
    category_allocation = models.ForeignKey(
        'events.CategoryAllocation',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='confirmed_booking_items',
        help_text='Optional category allocation for this confirmed seat',
    )

    # Quantity of seats in this session seat (e.g., 2 adjacent seats)
    quantity = models.PositiveIntegerField(
        default=1,
        help_text='Number of seats represented by this item (1+)',
    )

    # Price paid per seat (snapshot at time of booking)
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='Price paid per seat (snapshot from SessionSeat.price or tier.price)',
    )

    # Price snapshot for the total item (quantity * per-seat price)
    price_snapshot = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text='Total price snapshot for the quantity of seats',
    )

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'bookings_sessionbookingitem'
        verbose_name = 'Session Booking Item'
        verbose_name_plural = 'Session Booking Items'
        ordering = ['created_at']

        # Enforce: one seat per booking per session
        constraints = [
            models.UniqueConstraint(
                fields=['session_seat', 'booking'],
                name='unique_session_seat_per_booking',
                violation_error_message='Seat already confirmed in this booking',
            ),
        ]

        # Indexes for queries
        indexes = [
            models.Index(fields=['booking', 'created_at'], name='sbi_booking_created_idx'),
            models.Index(fields=['session_seat', 'booking'], name='sbi_seat_booking_idx'),
            models.Index(fields=['category_allocation'], name='sbi_category_allocation_idx'),
        ]

    def __str__(self):
        return f"SessionBookingItem #{self.pk} - {self.session_seat} in Booking #{self.booking_id}"
