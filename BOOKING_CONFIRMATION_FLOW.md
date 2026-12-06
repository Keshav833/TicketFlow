# TicketFlow - Booking Confirmation Flow

## 🎯 Answer: YES - Confirmation Message is Automatically Sent!

When a customer completes their booking with payment, they receive a **confirmation email with ticket QR codes attached**.

---

## 📊 Complete Booking Flow

```
┌────────────────────────────────────────────────────────────────┐
│                   CUSTOMER BOOKS TICKETS                        │
└─────────────────────┬──────────────────────────────────────────┘
                      │
                      ▼
        ┌─────────────────────────────────┐
        │  1. Create Booking (HELD)       │
        │  - Status: HELD                 │
        │  - Hold expires in 10 minutes   │
        │  - Seats reserved               │
        └─────────────┬───────────────────┘
                      │
                      ▼
        ┌─────────────────────────────────┐
        │  2. Create Payment Order        │
        │  - Call Razorpay API            │
        │  - Get order ID                 │
        │  - Status: PENDING              │
        └─────────────┬───────────────────┘
                      │
                      ▼
        ┌─────────────────────────────────┐
        │  3. Customer Pays               │
        │  - On Razorpay payment gateway  │
        │  - Sends signature to verify    │
        └─────────────┬───────────────────┘
                      │
                      ▼
        ┌─────────────────────────────────┐
        │  4. Verify Payment              │
        │  - Check Razorpay signature     │
        │  - Mark payment as SUCCEEDED    │
        │  - Transition booking to...     │
        │  - Status: CONFIRMED ✓          │
        └─────────────┬───────────────────┘
                      │
                      ▼
        ┌─────────────────────────────────┐
        │  5. Create OutboxEvent          │
        │  - Type: BOOKING_FULFILLMENT    │
        │  - Status: PENDING              │
        │  - Database record created      │
        └─────────────┬───────────────────┘
                      │
                      ▼
        ┌─────────────────────────────────┐
        │  6. Celery Beat (every 1 min)   │
        │  - Find PENDING outbox events   │
        │  - Dispatch to workers          │
        └─────────────┬───────────────────┘
                      │
                      ▼
        ┌─────────────────────────────────┐
        │  7. Celery Worker               │
        │  - Generate tickets             │
        │  - Create QR codes (PNG)        │
        │  - Queue email task             │
        └─────────────┬───────────────────┘
                      │
                      ▼
        ┌─────────────────────────────────┐
        │  8. Send Confirmation Email     │
        │  - Subject: "Your booking       │
        │            is confirmed!"       │
        │  - Booking ID                   │
        │  - Event details                │
        │  - Venue information            │
        │  - Seat numbers                 │
        │  - Attachment: ticket.png       │
        │    (QR code)                    │
        └─────────────┬───────────────────┘
                      │
        ┌─────────────┴───────────────────┐
        │                                 │
        ▼ Email Sent ✓              ▼ Email Failed
    ┌─────────────┐          ┌────────────────┐
    │ Status: SENT│          │ Automatic Retry│
    │ Customer    │          │ Next in 60 sec │
    │ receives    │          │ Max: 6 retries │
    │ email ✓     │          └────────────────┘
    └─────────────┘


┌─────────────────────────────────────────────────────────────┐
│          CUSTOMER GETS IN EMAIL:                            │
│                                                             │
│ From: TicketFlow <noreply@ticketflow.com>                 │
│ To: customer@example.com                                   │
│                                                             │
│ Subject: Your TicketFlow booking is confirmed!             │
│                                                             │
│ Body:                                                       │
│ ────────────────────────────────────────────────────────   │
│ Hello John,                                                 │
│ Your booking has been confirmed.                            │
│ Booking ID: 12345                                           │
│                                                             │
│ Your tickets:                                               │
│ Ticket: TK-001                                              │
│ Event: Taylor Swift Concert                                │
│ Date: 2025-05-15 19:30                                      │
│ Venue: Madison Square Garden                                │
│ Seat: A1                                                    │
│                                                             │
│ Please find your ticket QR codes attached.                  │
│ Thank you for booking with TicketFlow!                      │
│ ────────────────────────────────────────────────────────   │
│                                                             │
│ Attachments:                                                │
│ • TK-001.png (QR code image)                               │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 📝 Step-by-Step Explanation

### Step 1: Customer Selects Seats
```
API Call: POST /api/holds/
Request: {"event_id": 1, "seat_ids": [1, 2]}
Response: Booking ID, hold expiry time

Result: 
- Booking created with status HELD
- Seats reserved for 10 minutes
```

### Step 2: Create Payment Order
```
API Call: POST /api/payments/
Request: {"booking_id": 123}
Response: Razorpay order ID, amount, currency

Result:
- Payment record created
- Status: PENDING (waiting for customer to pay)
```

### Step 3: Customer Completes Payment
```
Customer visits Razorpay payment gateway:
- Enters card details
- Confirms payment
- Razorpay returns: order_id, payment_id, signature
```

### Step 4: Backend Verifies Payment ✓
```
API Call: POST /api/payments/verify/
Request: {"razorpay_order_id": "...", "razorpay_payment_id": "...", "razorpay_signature": "..."}

Backend:
1. Checks signature (Razorpay authenticity)
2. Marks payment as SUCCEEDED
3. Transitions booking to CONFIRMED
4. Creates OutboxEvent (for email)
5. Invalidates cache
6. Logs transaction

Response: {"status": "confirmed", "booking_id": 123}

Result:
- Booking status: CONFIRMED ✓
- Seats now permanently allocated
- Email queued for sending
```

### Step 5: Celery Dispatcher (runs every 1 minute)
```
Task: dispatch_pending_outbox_events()
1. Finds OutboxEvent with status PENDING
2. Marks as DISPATCHED
3. Queues: fulfill_confirmed_booking task
```

### Step 6: Celery Worker - Fulfill Booking
```
Task: fulfill_confirmed_booking(outbox_event_id)
1. Gets booking record
2. Generates tickets (creates Ticket model records)
3. Calls: ticket_services.generate_tickets()
   - Creates QR code images
   - Saves to media/ directory
4. Marks outbox event as PROCESSING
5. Queues: send_booking_confirmation_email_task()
```

### Step 7: Celery Worker - Send Email ✓
```
Task: send_booking_confirmation_email_task(booking_id)

1. Validates booking is CONFIRMED
2. Checks user has email
3. Fetches related data:
   - Booking items
   - Tickets with QR codes
   - Event details
   - Seat information
4. Builds email message
5. Attaches QR code images as PNG
6. Sends via configured backend:
   - Console (prints to stdout)
   - SMTP (Gmail, Outlook, etc.)
   - SendGrid (recommended)
   - AWS SES
   - Mailgun
7. Marks BookingEmailDelivery as SENT
8. Marks OutboxEvent as COMPLETED

Result: Customer receives email with attachments ✓
```

---

## 🎯 Order Creation Timeline

```
Time    Event
─────────────────────────────────────────────────────
T+0s    Customer clicks "Book Now"
        ✓ Booking created (HELD)
        ✓ Payment order created (PENDING)

T+5s    Customer sees payment page
        ✓ Razorpay gateway loads

T+30s   Customer completes payment
        ✓ Payment succeeded

T+31s   Backend verifies payment
        ✓ Booking status → CONFIRMED
        ✓ OutboxEvent created

T+32s   Customer sees confirmation screen
        ✓ Shows booking ID and details

T+60s   Celery Beat runs (every minute)
        ✓ Finds pending outbox events
        ✓ Dispatches to workers

T+65s   Celery Worker generates tickets
        ✓ QR codes created
        ✓ Email task queued

T+70s   Celery Worker sends email
        ✓ Customer receives confirmation!
        ✓ Email has QR code attached

Total: ~70 seconds from payment to email receipt
```

---

## 📋 What Gets Sent

### Confirmation Email Content

```
📧 EMAIL DETAILS:
─────────────────────────────────────

FROM: TicketFlow <noreply@ticketflow.com>
TO: customer@example.com
SUBJECT: Your TicketFlow booking is confirmed!

BODY:
─────────────────────────────────────
Hello John,

Your booking has been confirmed.
Booking ID: 12345

Your tickets:
Ticket: TK-20250515-001
Event: Taylor Swift Concert
Date: May 15, 2025 7:30 PM
Venue: Madison Square Garden
Seat: A1

Ticket: TK-20250515-002
Event: Taylor Swift Concert
Date: May 15, 2025 7:30 PM
Venue: Madison Square Garden
Seat: A2

Please find your ticket QR codes attached.

Thank you for booking with TicketFlow!

ATTACHMENTS:
─────────────────────────────────────
• TK-20250515-001.png (QR code image)
• TK-20250515-002.png (QR code image)
```

---

## 🔄 Failure Handling

If email fails to send:

```
Attempt 1: T+70s  → Failed
           Wait 60s
Attempt 2: T+130s → Failed
           Wait 120s
Attempt 3: T+250s → Failed
           Wait 240s
Attempt 4: T+490s → Failed
           Wait 480s
Attempt 5: T+970s → Failed
           Wait 960s
Attempt 6: T+1930s → Final attempt

If all 6 attempts fail:
- BookingEmailDelivery status: FAILED
- Admin dashboard shows failed email
- Email can be manually retried
- Error message logged
- Support can follow up with customer
```

---

## ✅ Verification Checklist

After payment is verified, check:

```
Database (PostgreSQL):
✓ Booking.status = "confirmed"
✓ Payment.status = "succeeded"
✓ OutboxEvent created with type "booking_fulfillment"
✓ Ticket records created
✓ BookingEmailDelivery created

File System:
✓ QR code images created in media/tickets/

Email (depends on backend):
✓ Console backend: Email printed to stdout
✓ SMTP backend: Email sent to destination inbox
✓ SendGrid backend: Email in SendGrid dashboard
✓ AWS SES backend: Email in SES metrics

Admin Dashboard:
✓ Go to http://localhost:8000/admin/
✓ Click "Booking Email Deliveries"
✓ Find booking, verify status = "sent"
```

---

## 🚀 To Test This

### Test 1: Manual Email Send
```bash
docker compose exec web python manage.py shell
```

```python
from bookings.models import Booking
from bookings.email_services import send_booking_confirmation_email

# Replace 1 with actual booking ID
result = send_booking_confirmation_email(1)
print(f"Email sent: {result}")  # Should print: 1
```

### Test 2: Create Full Test Booking
```bash
# In Django shell
>>> from bookings.models import Booking, Payment, BookingItem
>>> from events.models import EventSeat, Event

# Create booking (already confirmed)
>>> booking = Booking.objects.create(
...     user_id=1,
...     status="confirmed",
...     total_amount=1000
... )

# Create payment (mark as succeeded)
>>> payment = Payment.objects.create(
...     booking=booking,
...     status="succeeded",
...     amount=1000,
...     provider="razorpay"
... )

# Create ticket
>>> from bookings.models import Ticket
>>> ticket = Ticket.objects.create(
...     booking_item_id=1,
...     ticket_number="TK-001"
... )

# Send email
>>> from bookings.email_services import send_booking_confirmation_email
>>> send_booking_confirmation_email(booking.id)
1  # Success!
```

### Test 3: Check Email Tracking
```bash
docker compose exec web python manage.py shell
```

```python
from bookings.models import BookingEmailDelivery

# View all email deliveries
deliveries = BookingEmailDelivery.objects.all()
for d in deliveries:
    print(f"Booking {d.booking_id}: {d.status} (attempts: {d.attempts})")

# Check specific booking
delivery = BookingEmailDelivery.objects.get(booking_id=1)
print(f"Status: {delivery.status}")
print(f"Attempts: {delivery.attempts}")
print(f"Error: {delivery.last_error}")
```

---

## 🎓 Summary

```
QUESTION: If create order, do I get confirmation?

ANSWER: ✓ YES!

When a customer:
1. Selects seats → Booking created (HELD)
2. Creates payment → Payment order created
3. Completes payment → Payment verified
4. Booking confirmed → Automatic confirmation email sent!

The email includes:
✓ Booking confirmation message
✓ Event details (name, date, venue)
✓ Seat information (seat numbers)
✓ Ticket QR codes (as PNG attachments)

The email is sent:
✓ Automatically (via Celery)
✓ Asynchronously (doesn't block user request)
✓ Within 70 seconds (usually faster)
✓ With automatic retries (if it fails)
✓ Tracked in database (admin can monitor)

It's fully implemented and production-ready! 🚀
```

---

## 📂 Related Files

For more details, check:
- `bookings/email_services.py` - Email sending logic
- `bookings/tasks.py` - Celery tasks
- `bookings/payment_services.py` - Payment verification
- `bookings/models.py` - Booking and Payment models
- `bookings/outbox.py` - Outbox pattern
- EMAIL_DOCUMENTATION_INDEX.md - Complete email guides

---

**Next Step:** Configure your email backend and start receiving confirmations! 📧✓
