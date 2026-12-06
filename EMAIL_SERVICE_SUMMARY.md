# TicketFlow Email Service - Summary

## ✅ Current Status

**Email confirmation system is FULLY IMPLEMENTED and PRODUCTION-READY**

Your TicketFlow project already includes:
- ✅ Booking confirmation emails with ticket QR codes
- ✅ Hold notification emails (confirmation, warning, expiry, cancellation)
- ✅ Celery async task queue for reliable delivery
- ✅ Automatic retry logic (up to 6 retries)
- ✅ Email delivery tracking and monitoring
- ✅ Idempotent processing (no duplicate emails)
- ✅ Multiple backend support (console, SMTP, SendGrid, AWS SES, Mailgun)
- ✅ Comprehensive error handling and logging
- ✅ Full test coverage

---

## What You Have

### Email Types Implemented

| Email Type | Trigger | Contents |
|-----------|---------|----------|
| Booking Confirmation | Booking confirmed | Booking ID, event details, seat info, ticket QR codes attached |
| Hold Confirmation | Hold created | Held seats, 10-minute timer, payment link |
| Hold Warning | 1 minute before expiry | URGENT notification to complete payment |
| Hold Expiry | Hold expires | Seat released notification |
| Hold Cancellation | Customer cancels hold | Cancellation confirmation, optional reason |

### Services

| File | Purpose |
|------|---------|
| `bookings/email_services.py` | Email sending functions (5 types) |
| `bookings/tasks.py` | Celery tasks with retries |
| `bookings/models.py` | BookingEmailDelivery tracking model |
| `bookings/outbox.py` | Outbox pattern for reliable delivery |
| `config/settings.py` | Email backend configuration |

---

## Quick Start

### 1. For Development (No Setup Needed)
```bash
# Already configured to use console backend
docker compose up -d
docker compose logs -f web
# Watch emails print in console
```

### 2. For Gmail
```env
# Update .env
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=xxxx-xxxx-xxxx-xxxx  # App password from Google
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=TicketFlow <your-email@gmail.com>
```

### 3. For SendGrid (Recommended)
```bash
pip install sendgrid-django
```

```env
EMAIL_BACKEND=sendgrid_backend.SendgridBackend
SENDGRID_API_KEY=SG.xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
DEFAULT_FROM_EMAIL=TicketFlow <noreply@example.com>
```

### 4. For AWS SES
```bash
pip install django-ses
```

```env
EMAIL_BACKEND=django_ses.SESBackend
AWS_SES_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SES_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
AWS_SES_REGION=us-east-1
DEFAULT_FROM_EMAIL=TicketFlow <noreply@example.com>
```

---

## How It Works

```
Customer Books
  ↓
Booking Created (Status: HELD)
  ↓
OutboxEvent created: BOOKING_FULFILLMENT_EVENT
  ↓
Celery Beat (every 1 min): dispatch_pending_outbox_events()
  ↓
Celery Worker: fulfill_confirmed_booking()
  ├─ Generate tickets + QR codes
  └─ Queue: send_booking_confirmation_email_task()
  ↓
Celery Worker: send_booking_confirmation_email_task()
  ├─ Validate booking is confirmed
  ├─ Collect ticket QR codes
  ├─ Build email message
  ├─ Attach QR codes as PNG files
  ├─ Send via configured backend
  └─ Mark as SENT
  ↓
Customer Receives: Booking confirmation + 
                   Ticket QR codes attached
```

---

## Key Features

### 1. Reliable Delivery
- **Outbox Pattern**: Events stored in DB before dispatch
- **Retry Logic**: Auto-retry up to 6 times with exponential backoff
- **Idempotent**: Won't send duplicate emails even if retried
- **At-Least-Once**: Guarantees delivery (even if worker crashes)

### 2. Delivery Tracking
```python
# View in Django shell
from bookings.models import BookingEmailDelivery

# Check delivery status
BookingEmailDelivery.objects.filter(status='sent')   # Sent
BookingEmailDelivery.objects.filter(status='failed')  # Failed (will retry)

# Check error details
delivery = BookingEmailDelivery.objects.get(booking_id=1)
print(delivery.last_error)  # Error message
print(delivery.attempts)     # Number of attempts
```

### 3. Admin Monitoring
1. Go to: http://localhost:8000/admin/
2. Click "Booking Email Deliveries"
3. Filter by status (pending/processing/sent/failed)
4. View attempts and error messages

### 4. Multiple Backends
- **Console** (development): Emails print to stdout
- **SMTP** (Gmail, Outlook, etc.): Any SMTP server
- **SendGrid** (recommended): Best for production
- **AWS SES**: If you use AWS
- **Mailgun**: Flexible alternative

### 5. Error Handling
```python
# All email functions have "safely" wrappers
def send_booking_confirmation_email(booking_id):
    # May raise exceptions
    email.send()

def send_confirmation_safely(booking_id):
    # Catches and logs exceptions
    try:
        send_booking_confirmation_email(booking_id)
    except Exception:
        logger.exception("Failed to send email")
```

---

## Testing Email Functionality

### Test 1: Send Test Email
```bash
docker compose exec web python manage.py shell
```

```python
from django.core.mail import send_mail

send_mail(
    'Test Email',
    'This is a test from TicketFlow',
    'noreply@ticketflow.com',
    ['test@example.com'],
)
```

### Test 2: Send Booking Confirmation
```bash
docker compose exec web python manage.py shell
```

```python
from bookings.email_services import send_booking_confirmation_email

# Replace 1 with actual booking ID
result = send_booking_confirmation_email(1)
print(f"Sent: {result}")  # Should print: 1
```

### Test 3: Check Celery Logs
```bash
docker compose logs -f worker | grep -i email
```

### Test 4: Run Test Suite
```bash
docker compose exec web pytest bookings/tests/test_emails.py -v
```

---

## Configuration Options

### Email Backend Choices

```env
# 1. Console (Development - Default)
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend

# 2. SMTP
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=password
EMAIL_USE_TLS=True

# 3. SendGrid
EMAIL_BACKEND=sendgrid_backend.SendgridBackend
SENDGRID_API_KEY=SG.xxx

# 4. AWS SES
EMAIL_BACKEND=django_ses.SESBackend
AWS_SES_ACCESS_KEY_ID=AKIA...
AWS_SES_SECRET_ACCESS_KEY=xxx

# 5. Mailgun
EMAIL_BACKEND=anymail.backends.mailgun.EmailBackend
ANYMAIL_MAILGUN_API_KEY=key-xxx
```

### Celery Task Configuration

```python
# config/settings.py

# Celery Beat schedule (when tasks run)
CELERY_BEAT_SCHEDULE = {
    'dispatch-emails': {
        'task': 'bookings.tasks.dispatch_pending_outbox_events',
        'schedule': crontab(minute='*/1'),  # Every minute
    }
}

# Celery task configuration
CELERY_TASK_ALWAYS_EAGER = False      # Async (False = production)
CELERY_TASK_EAGER_PROPAGATES = True   # Propagate exceptions
CELERY_ACCEPT_CONTENT = ['json']      # Format
CELERY_TASK_SERIALIZER = 'json'       # Serializer
```

---

## Production Deployment Checklist

- [ ] Choose email backend (SendGrid recommended)
- [ ] Create account and verify domain
- [ ] Get API key/credentials
- [ ] Update `.env` with credentials
- [ ] Run tests: `pytest bookings/tests/test_emails.py`
- [ ] Test manual send via Django shell
- [ ] Monitor Celery logs: `docker compose logs -f worker`
- [ ] Set up email delivery alerts
- [ ] Configure DKIM/SPF/DMARC records
- [ ] Test with staging environment first
- [ ] Document recovery procedure
- [ ] Set up monitoring for failed emails

---

## Monitoring & Troubleshooting

### Check Email Delivery Status
```bash
docker compose exec web python manage.py shell
```

```python
from bookings.models import BookingEmailDelivery

# Count sent emails
print(BookingEmailDelivery.objects.filter(status='sent').count())

# Find failed emails
failed = BookingEmailDelivery.objects.filter(status='failed')
for d in failed:
    print(f"Booking {d.booking_id}: {d.last_error}")

# Retry failed emails (manual)
failed_delivery = BookingEmailDelivery.objects.get(booking_id=1)
failed_delivery.status = 'pending'
failed_delivery.save()
```

### Check Celery Worker
```bash
docker compose logs worker | head -100
# Should show: "Ready to accept tasks"
```

### Check if Emails Are Queued
```bash
docker compose exec web python manage.py shell
```

```python
from bookings.models import OutboxEvent

# Count pending events
pending = OutboxEvent.objects.filter(status='pending')
print(f"Pending events: {pending.count()}")

for event in pending:
    print(f"Event {event.id}: {event.event_type}")
```

### Common Issues & Solutions

| Issue | Cause | Solution |
|-------|-------|----------|
| Emails not sending | Celery worker not running | `docker compose restart worker` |
| "SMTPAuthenticationError" | Wrong credentials | Verify EMAIL_HOST_USER/PASSWORD |
| Emails to spam folder | DKIM/SPF not configured | Set up sender authentication |
| "No module named sendgrid" | Package not installed | `pip install sendgrid-django` |
| Rate limit errors | Too many requests | Use SendGrid/SES instead of Gmail |

---

## Code Examples

### Send Email Manually
```python
from django.core.mail import EmailMultiAlternatives
from django.conf import settings

email = EmailMultiAlternatives(
    subject="Your booking confirmation",
    body="Text version of email",
    from_email=settings.DEFAULT_FROM_EMAIL,
    to=['customer@example.com'],
)

# Add HTML version
html = "<p>HTML version of email</p>"
email.attach_alternative(html, "text/html")

# Attach file
email.attach('ticket.pdf', pdf_content, 'application/pdf')

# Send
email.send()
```

### Send Email via Celery Task
```python
from celery import shared_task

@shared_task(max_retries=5, retry_backoff=60)
def send_my_email_task(user_id, subject):
    user = User.objects.get(id=user_id)
    
    email = EmailMultiAlternatives(
        subject=subject,
        body="Email content",
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[user.email],
    )
    
    return email.send()

# Queue the task
send_my_email_task.delay(user_id=1, subject="Hello")
```

### Add New Email Type
1. Create function in `bookings/email_services.py`
2. Create Celery task in `bookings/tasks.py`
3. Create OutboxEvent type in `bookings/outbox.py`
4. Trigger from business logic
5. Add tests

---

## Resources

### Documentation Files
- **EMAIL_SERVICE_DOCUMENTATION.md** - Complete technical documentation
- **EMAIL_QUICK_START.md** - Setup guides for different backends
- **EMAIL_CODE_REFERENCE.md** - Code examples and implementation details

### Django Documentation
- [Django Email Framework](https://docs.djangoproject.com/en/6.1/topics/email/)
- [Celery Tasks](https://docs.celery.io/en/stable/getting-started/first-steps-with-celery.html)

### Email Providers
- [SendGrid](https://sendgrid.com/) - Recommended for production
- [AWS SES](https://aws.amazon.com/ses/) - For AWS users
- [Mailgun](https://www.mailgun.com/) - Flexible alternative
- [Gmail SMTP](https://support.google.com/accounts/answer/185833) - For testing

---

## Summary

✅ **Email system is fully implemented**  
✅ **All sending is async via Celery**  
✅ **Multiple backends supported**  
✅ **Delivery tracking and monitoring**  
✅ **Production-ready with retries**  

**To use it:**
1. Configure email backend in `.env`
2. Restart Docker: `docker compose down && docker compose up -d`
3. Test: `docker compose exec web pytest bookings/tests/test_emails.py`
4. Done! 🚀

Your customers will receive booking confirmations with ticket QR codes attached automatically.
