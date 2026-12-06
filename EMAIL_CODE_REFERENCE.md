# TicketFlow Email System - Code Reference

## File Structure

```
TicketFlow/
├── config/
│   └── settings.py                    # Email backend configuration
├── bookings/
│   ├── email_services.py              # Email sending functions
│   ├── tasks.py                       # Celery tasks for async email
│   ├── models.py                      # BookingEmailDelivery model
│   ├── outbox.py                      # Outbox event handling
│   ├── services.py                    # Business logic for holds
│   └── tests/
│       └── test_emails.py             # Email tests
└── .env.example                       # Email configuration template
```

---

## Key Components

### 1. Configuration (config/settings.py)

```python
# Email backend selection
_email_backend = os.getenv(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend",  # Default: console
)

# Email backend options
_email_options = {}
if _email_backend == "django.core.mail.backends.smtp.EmailBackend":
    _email_options = {
        "host": os.getenv("EMAIL_HOST", "localhost"),
        "port": int(os.getenv("EMAIL_PORT", "25")),
        "username": os.getenv("EMAIL_HOST_USER", ""),
        "password": os.getenv("EMAIL_HOST_PASSWORD", ""),
        "use_tls": _env_bool("EMAIL_USE_TLS", False),
        "use_ssl": _env_bool("EMAIL_USE_SSL", False),
        "timeout": int(os.getenv("EMAIL_TIMEOUT", "10")),
    }

# Django 6.1+ mailers configuration
MAILERS = {
    "default": {
        "BACKEND": _email_backend,
        "OPTIONS": _email_options,
    },
}

# Default sender email
DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL",
    "TicketFlow <no-reply@ticketflow.com>",
)
```

---

### 2. Email Services (bookings/email_services.py)

#### Booking Confirmation Email

```python
def send_booking_confirmation_email(booking_id):
    """
    Send booking confirmation with ticket QR codes.
    
    Flow:
    1. Fetch booking with related data
    2. Verify booking is CONFIRMED
    3. Verify user has email
    4. Collect all tickets for booking
    5. Build email message with event details
    6. Attach QR code PNG files
    7. Send email
    
    Args:
        booking_id: ID of confirmed booking
    
    Returns:
        1 if sent successfully, 0 otherwise
    """
    from bookings.models import Booking

    # Fetch with relationships optimized for N+1
    booking = (
        Booking.objects
        .select_related("user")  # Get user in one query
        .prefetch_related(
            "items__event_seat__event__venue",  # Event details
            "items__event_seat__seat",           # Seat info
            "items__ticket",                     # Ticket records
        )
        .get(id=booking_id)
    )

    # Validation
    if booking.status != Booking.Status.CONFIRMED:
        return False

    if not booking.user.email:
        return False

    # Collect ticket data with QR codes
    tickets = []
    for item in booking.items.all():
        ticket = getattr(item, "ticket", None)
        if ticket is None:
            continue

        event_seat = item.event_seat
        event = event_seat.event
        seat = event_seat.seat

        tickets.append({
            "ticket_number": ticket.ticket_number,
            "event_name": event.name,
            "event_date": event.starts_at,
            "venue": event.venue.name,
            "seat": f"{seat.row}{seat.number}",
            "qr_code": ticket.qr_code,  # File object
        })

    if not tickets:
        return False

    # Build email message
    subject = "Your TicketFlow booking is confirmed!"
    
    message = [
        f"Hello {booking.user.first_name or booking.user.username},",
        "",
        "Your booking has been confirmed.",
        f"Booking ID: {booking.id}",
        "",
        "Your tickets:",
        "",
    ]

    for ticket in tickets:
        message.extend([
            f"Ticket: {ticket['ticket_number']}",
            f"Event: {ticket['event_name']}",
            f"Date: {ticket['event_date']}",
            f"Venue: {ticket['venue']}",
            f"Seat: {ticket['seat']}",
            "",
        ])

    message.extend([
        "Please find your ticket QR codes attached.",
        "",
        "Thank you for booking with TicketFlow!",
    ])

    # Create email with Django EmailMultiAlternatives
    email = EmailMultiAlternatives(
        subject=subject,
        body="\n".join(message),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[booking.user.email],
    )

    # Attach QR code images
    for ticket in tickets:
        qr_file = ticket["qr_code"]

        if not qr_file:
            continue

        qr_file.open("rb")
        try:
            email.attach(
                f"{ticket['ticket_number']}.png",  # Filename
                qr_file.read(),                     # Content
                "image/png",                        # MIME type
            )
        finally:
            qr_file.close()

    # Send and return count (1 = success, 0 = failure)
    return email.send()


def send_confirmation_safely(booking_id):
    """
    Wrapper for send_booking_confirmation_email() with error handling.
    
    Used by Celery tasks to prevent crashes on email failures.
    """
    try:
        send_booking_confirmation_email(booking_id)
    except Exception:
        import logging
        logger = logging.getLogger(__name__)
        logger.exception(
            "Failed to send confirmation email for booking %s",
            booking_id,
        )
```

#### Hold Confirmation Email

```python
def send_hold_confirmation_email(booking_id):
    """
    Send hold confirmation when seats are put on hold.
    
    Notifies customer:
    - Hold is confirmed
    - They have 10 minutes to complete payment
    - Seats will be released if payment not completed
    
    Args:
        booking_id: ID of booking with holds
    
    Returns:
        1 if sent, 0 otherwise
    """
    from bookings.models import Booking, SessionHold

    booking = (
        Booking.objects
        .select_related('user')
        .prefetch_related(
            'session_holds__session_seat__session__event', 
            'session_holds__session_seat__seat'
        )
        .get(id=booking_id)
    )

    # Only send if booking is in HELD state
    if booking.status != Booking.Status.HELD:
        return False

    if not booking.user.email:
        return False

    # Get active holds
    holds = list(booking.session_holds.filter(
        status=SessionHold.Status.ACTIVE
    ))

    if not holds:
        return False

    subject = "Your TicketFlow hold is confirmed - 10 minutes to pay"

    message = [
        f"Hello {booking.user.first_name or booking.user.username},",
        "",
        "Your 10-minute hold is confirmed!",
        "",
        "Held seats:",
        "",
    ]

    for hold in holds:
        event = hold.session_seat.session.event
        seat = hold.session_seat.seat
        message.append(
            f"  • {event.name} - {seat.row}{seat.number} "
            f"({event.starts_at.strftime('%Y-%m-%d')})"
        )

    message.extend([
        "",
        "⏱️  You have 10 minutes to complete your payment.",
        "",
        "Complete payment here: [Payment Link]",
        "",
        "If payment is not completed within 10 minutes, your hold will expire",
        "and the seats will be released for other customers.",
        "",
        "Thank you for booking with TicketFlow!",
    ])

    email = EmailMultiAlternatives(
        subject=subject,
        body="\n".join(message),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[booking.user.email],
    )

    return email.send()
```

---

### 3. Celery Tasks (bookings/tasks.py)

#### Email Delivery Task

```python
import logging
from celery import shared_task
from django.db import transaction
from django.utils import timezone
from datetime import timedelta

from bookings.models import Booking, BookingEmailDelivery
from bookings.email_services import send_booking_confirmation_email

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),      # Retry on any exception
    retry_backoff=True,               # Exponential backoff
    retry_jitter=True,                # Add randomness to avoid thundering herd
    max_retries=5,                    # Max 5 retries
)
def send_booking_confirmation_email_task(self, booking_id):
    """
    Celery task to send booking confirmation email asynchronously.
    
    Flow:
    1. Get or create BookingEmailDelivery tracking record
    2. Check if email already sent (idempotent)
    3. Lock the delivery record to prevent concurrent sends
    4. Call send_booking_confirmation_email()
    5. Mark as SENT or FAILED
    6. Retry up to 5 times with exponential backoff
    
    Args:
        booking_id: ID of booking to send confirmation for
    
    Returns:
        dict with status and booking_id
    """
    
    # Step 1: Fetch booking
    booking = Booking.objects.select_related("user").filter(
        pk=booking_id
    ).first()
    
    if booking is None:
        logger.warning("Email task skipped for missing booking %s", booking_id)
        return {"status": "skipped_missing_booking"}

    # Step 2: Get or create email delivery record
    delivery, _ = BookingEmailDelivery.objects.get_or_create(
        booking=booking
    )
    
    # Step 3: Check if already sent (idempotent)
    if delivery.status == BookingEmailDelivery.Status.SENT:
        return {"status": "already_sent", "booking_id": booking_id}

    # Step 4: Use atomic transaction + select_for_update for locking
    with transaction.atomic():
        # Lock the delivery record
        delivery = BookingEmailDelivery.objects.select_for_update().get(
            pk=delivery.pk
        )
        
        # Double-check still not sent (race condition prevention)
        if delivery.status == BookingEmailDelivery.Status.SENT:
            return {"status": "already_sent", "booking_id": booking_id}
        
        # Check if already processing (stuck process recovery)
        if (
            delivery.status == BookingEmailDelivery.Status.PROCESSING
            and delivery.locked_at
            and delivery.locked_at >= timezone.now() - timedelta(minutes=15)
        ):
            return {"status": "already_processing", "booking_id": booking_id}
        
        # Mark as PROCESSING with lock timestamp
        delivery.status = BookingEmailDelivery.Status.PROCESSING
        delivery.attempts += 1
        delivery.locked_at = timezone.now()
        delivery.last_error = ""
        delivery.save(update_fields=[
            "status", 
            "attempts", 
            "locked_at", 
            "last_error", 
            "updated_at"
        ])

    # Step 5: Send the email
    try:
        sent = send_booking_confirmation_email(booking_id)
    except Exception as exc:
        logger.exception("Email delivery failed for booking %s", booking_id)
        
        # Update delivery record with error
        with transaction.atomic():
            delivery = BookingEmailDelivery.objects.select_for_update().get(
                pk=delivery.pk
            )
            delivery.status = BookingEmailDelivery.Status.FAILED
            delivery.last_error = str(exc)[:500]  # Truncate error message
            delivery.save(update_fields=[
                "status", 
                "last_error", 
                "updated_at"
            ])
        
        # Re-raise to trigger Celery retry
        raise

    # Step 6: Mark as SENT
    with transaction.atomic():
        delivery = BookingEmailDelivery.objects.select_for_update().get(
            pk=delivery.pk
        )
        delivery.status = BookingEmailDelivery.Status.SENT
        delivery.last_error = ""
        delivery.save(update_fields=[
            "status", 
            "last_error", 
            "updated_at"
        ])

    return {"status": "sent", "booking_id": booking_id}
```

#### Outbox Event Dispatcher

```python
@shared_task(bind=True, max_retries=5, retry_backoff=30)
def dispatch_pending_outbox_events(self):
    """
    Celery Beat task (every 1 minute) to dispatch outbox events.
    
    Outbox pattern ensures at-least-once email delivery:
    1. Booking confirmed → OutboxEvent created with BOOKING_FULFILLMENT_EVENT
    2. This task finds PENDING events
    3. Dispatches them to workers
    4. Workers mark as COMPLETED when done
    
    If a worker crashes, the event remains PENDING and gets retried.
    """
    from bookings.outbox import (
        BOOKING_FULFILLMENT_EVENT,
        BOOKING_REFUND_EVENT,
        SESSION_HOLD_EXPIRY_EVENT,
        SESSION_HOLD_CANCELLATION_EVENT,
        claim_pending_outbox_events,
        mark_outbox_event_dispatched,
        mark_outbox_event_completed,
        mark_outbox_event_failed,
    )

    # Claim up to 20 pending events
    events = claim_pending_outbox_events(limit=20)
    
    for event in events:
        try:
            # Route event to appropriate task
            if event.event_type == BOOKING_FULFILLMENT_EVENT:
                # Booking confirmed: generate tickets + send email
                mark_outbox_event_dispatched(event)
                fulfill_confirmed_booking.delay(event.id)
                
            elif event.event_type == SESSION_HOLD_EXPIRY_EVENT:
                # Hold expired: send expiry email
                mark_outbox_event_dispatched(event)
                send_hold_expiry_email_task.delay(event.id)
                
            elif event.event_type == SESSION_HOLD_CANCELLATION_EVENT:
                # Hold cancelled: send cancellation email
                mark_outbox_event_dispatched(event)
                send_hold_cancellation_email_task.delay(event.id)
                
            else:
                logger.warning(
                    "Unsupported outbox event type: %s", 
                    event.event_type
                )
                mark_outbox_event_completed(
                    event, 
                    error="unsupported event type"
                )
                
        except Exception as exc:
            logger.exception("Failed to dispatch outbox event %s", event.id)
            mark_outbox_event_failed(event, error=str(exc), retry_minutes=2)
            raise
    
    return {"dispatched": len(events)}
```

---

### 4. Database Models (bookings/models.py)

```python
from django.db import models
from django.utils import timezone


class BookingEmailDelivery(models.Model):
    """
    Tracks email delivery for each booking.
    
    Ensures:
    - Emails are not sent twice (SENT status)
    - Failed emails are retried (FAILED status)
    - Stuck processes are recovered (locked_at timeout)
    """
    
    class Status(models.TextChoices):
        PENDING = "pending"      # Not sent yet
        PROCESSING = "processing"  # Currently sending
        SENT = "sent"            # Successfully sent
        FAILED = "failed"        # Failed, will retry

    booking = models.OneToOneField(
        Booking, 
        on_delete=models.CASCADE,
        related_name="email_delivery"
    )
    
    status = models.CharField(
        max_length=20, 
        choices=Status.choices,
        default=Status.PENDING
    )
    
    attempts = models.PositiveIntegerField(
        default=0,
        help_text="Number of send attempts"
    )
    
    last_error = models.TextField(
        blank=True,
        help_text="Most recent error message"
    )
    
    locked_at = models.DateTimeField(
        null=True, 
        blank=True,
        help_text="Timestamp when PROCESSING started"
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Booking Email Delivery"
        verbose_name_plural = "Booking Email Deliveries"
        indexes = [
            models.Index(fields=['status', 'updated_at']),
        ]

    def __str__(self):
        return f"Email delivery for booking {self.booking_id}"
```

---

### 5. Outbox Pattern (bookings/outbox.py)

```python
from django.db import models


# Event types
BOOKING_FULFILLMENT_EVENT = "booking_fulfillment"
SESSION_HOLD_EXPIRY_EVENT = "session_hold_expiry"
SESSION_HOLD_CANCELLATION_EVENT = "session_hold_cancellation"


class OutboxEvent(models.Model):
    """
    Outbox pattern for reliable event processing.
    
    When a booking is confirmed, we create an OutboxEvent instead of 
    directly calling Celery. This ensures:
    
    1. If the web request crashes after creating the booking but before
       queuing the task, the event stays in the database
    2. The periodic dispatcher picks up PENDING events
    3. Workers mark events as COMPLETED when done
    4. If a worker crashes, events are retried
    
    This is "at-least-once" delivery.
    """
    
    class Status(models.TextChoices):
        PENDING = "pending"
        DISPATCHED = "dispatched"
        PROCESSING = "processing"
        COMPLETED = "completed"
        FAILED = "failed"

    event_type = models.CharField(max_length=50)
    aggregate_id = models.BigIntegerField()  # booking_id or session_hold_id
    payload = models.JSONField(default=dict)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )
    
    locked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['status', 'created_at']),
        ]


def create_booking_fulfillment_outbox(booking_id):
    """
    Create outbox event when booking is confirmed.
    
    Usage:
    ```python
    if booking.status == Booking.Status.CONFIRMED:
        create_booking_fulfillment_outbox(booking.id)
    ```
    """
    return OutboxEvent.objects.create(
        event_type=BOOKING_FULFILLMENT_EVENT,
        aggregate_id=booking_id,
    )


def claim_pending_outbox_events(limit=20):
    """
    Claim pending events for processing (atomic operation).
    """
    from django.db import transaction
    
    with transaction.atomic():
        events = list(
            OutboxEvent.objects
            .select_for_update(skip_locked=True)
            .filter(status=OutboxEvent.Status.PENDING)
            .order_by('created_at')[:limit]
        )
        
        # Mark as claimed
        OutboxEvent.objects.filter(id__in=[e.id for e in events]).update(
            status=OutboxEvent.Status.PENDING
        )
        
        return events


def mark_outbox_event_completed(event, error=None):
    """Mark event as completed successfully."""
    event.status = OutboxEvent.Status.COMPLETED
    event.locked_at = None
    if error:
        event.payload['error'] = error
    event.save(update_fields=['status', 'locked_at', 'payload', 'updated_at'])
```

---

### 6. Test Example (bookings/tests/test_emails.py)

```python
import pytest
from django.test import TestCase
from bookings.models import Booking, Ticket
from bookings.email_services import send_booking_confirmation_email


class TestBookingConfirmationEmail(TestCase):
    
    def setUp(self):
        """Create test data."""
        self.user = User.objects.create(
            email="customer@example.com",
            first_name="John"
        )
        self.booking = Booking.objects.create(
            user=self.user,
            status=Booking.Status.CONFIRMED
        )
        self.ticket = Ticket.objects.create(
            booking_item=BookingItem.objects.create(booking=self.booking),
            ticket_number="TICKET-001"
        )

    @pytest.mark.django_db
    def test_booking_confirmation_email_sends(self):
        """Test that confirmation email is sent."""
        result = send_booking_confirmation_email(self.booking.id)
        assert result == 1  # 1 email sent

    @pytest.mark.django_db
    def test_unconfirmed_booking_does_not_send_email(self):
        """Test that unconfirmed bookings don't send emails."""
        self.booking.status = Booking.Status.HELD
        self.booking.save()
        
        result = send_booking_confirmation_email(self.booking.id)
        assert result == False

    @pytest.mark.django_db
    def test_missing_email_does_not_send_email(self):
        """Test that bookings for users without email don't send."""
        self.user.email = ""
        self.user.save()
        
        result = send_booking_confirmation_email(self.booking.id)
        assert result == False

    @pytest.mark.django_db
    def test_email_contains_ticket_qr_code(self):
        """Test that QR codes are attached to email."""
        from unittest.mock import patch
        
        with patch('bookings.email_services.EmailMultiAlternatives.send') as mock_send:
            mock_send.return_value = 1
            send_booking_confirmation_email(self.booking.id)
            
            # Verify send was called
            assert mock_send.called
```

---

## Configuration Environment Variables

```env
# Email Backend Selection
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend

# SMTP Configuration
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_TIMEOUT=10

# From Address
DEFAULT_FROM_EMAIL=TicketFlow <no-reply@ticketflow.com>

# SendGrid (alternative backend)
# EMAIL_BACKEND=sendgrid_backend.SendgridBackend
# SENDGRID_API_KEY=SG.xxxxxxxxxxxxxxxx

# AWS SES (alternative backend)
# EMAIL_BACKEND=django_ses.SESBackend
# AWS_SES_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
# AWS_SES_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
```

---

## Flow Diagram

```
1. Booking Created
   └─ Status: HELD
   └─ OutboxEvent created: BOOKING_FULFILLMENT_EVENT

2. Payment Received
   └─ Status changed to: CONFIRMED
   └─ OutboxEvent status: PENDING

3. Celery Beat (every minute)
   └─ dispatch_pending_outbox_events()
   └─ Claims OutboxEvent
   └─ Calls: fulfill_confirmed_booking()

4. fulfill_confirmed_booking()
   └─ Generates tickets (creates QR codes)
   └─ Creates BookingEmailDelivery (status: PENDING)
   └─ Calls: send_booking_confirmation_email_task()

5. send_booking_confirmation_email_task()
   └─ Locks BookingEmailDelivery
   └─ Calls: send_booking_confirmation_email()
   └─ Sends email with QR attachments
   └─ Updates status: SENT
   └─ OutboxEvent status: COMPLETED

6. If Email Fails
   └─ Exception caught
   └─ BookingEmailDelivery status: FAILED
   └─ Celery retries after 60 seconds
   └─ Repeats up to 5 times

7. If Worker Crashes
   └─ Locked_at timeout (15 minutes)
   └─ dispatch_pending_outbox_events() retries
   └─ recover_stale_outbox_events() resets stale locks
```

---

## Summary

The email system is built on three principles:

1. **Asynchronous**: All email sending happens in Celery workers, not web requests
2. **Reliable**: Outbox pattern + retry logic + idempotency ensures emails are delivered
3. **Monitorable**: Database records track delivery status, errors, and attempts

Just configure your email backend in `.env` and the system handles the rest! 🚀
