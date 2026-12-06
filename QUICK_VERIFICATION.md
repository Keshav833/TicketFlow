# ✅ Quick Verification Checklist

## Status: Email Configuration Complete! 

Your `.env` has been updated with email configuration. Here's how to verify everything works.

---

## 🚀 Step 1: Restart Docker

```bash
docker compose down
docker compose up -d
```

Wait 10-15 seconds for all services to start.

---

## 🧪 Step 2: Verify Services Running

```bash
docker compose ps
```

You should see:
```
NAME         STATUS
web          Up
worker       Up
beat         Up
db           Up
redis        Up
```

All should show "Up" ✓

---

## 📧 Step 3: Test Email Backend

```bash
docker compose exec web python manage.py shell
```

Then run:
```python
from django.core.mail import send_mail

result = send_mail(
    'Test Email',
    'This is a test from TicketFlow',
    'noreply@ticketflow.com',
    ['test@example.com'],
)

print(f"Result: {result}")  # Should print: 1
```

---

## 📺 Step 4: Watch Console Logs

In a new terminal:
```bash
docker compose logs -f web
```

You should see the email printed in console output:
```
web | --------
web | Subject: Test Email
web | From: TicketFlow <noreply@ticketflow.com>
web | To: test@example.com
web | --------
web | This is a test from TicketFlow
```

---

## ✅ Step 5: Create a Test Booking

Now test the full booking flow:

```bash
docker compose exec web python manage.py shell
```

```python
# Check if Celery is working
from bookings.models import BookingEmailDelivery

# View all email records
deliveries = BookingEmailDelivery.objects.all()
print(f"Total emails tracked: {deliveries.count()}")

# Check if any failed
failed = BookingEmailDelivery.objects.filter(status='failed')
print(f"Failed emails: {failed.count()}")
```

---

## 📊 Step 6: Monitor Celery Worker

In another terminal:
```bash
docker compose logs -f worker
```

When booking is confirmed, you should see:
```
worker | Generated 1 tickets for booking 1 via outbox
worker | Successfully sent confirmation email for booking 1
```

---

## ✨ Final Verification Checklist

- [ ] Docker services running (all "Up")
- [ ] Test email sent successfully (result = 1)
- [ ] Email appears in console logs
- [ ] Celery worker running (shows "Ready to accept tasks")
- [ ] Celery beat running (shows scheduled tasks)
- [ ] BookingEmailDelivery table accessible

---

## 🎯 Once All Verified, Test End-to-End

1. **Create a Booking** via API:
   ```bash
   POST /api/holds/
   ```

2. **Create Payment Order**:
   ```bash
   POST /api/payments/
   ```

3. **Verify Payment**:
   ```bash
   POST /api/payments/verify/
   ```

4. **Watch logs** for confirmation email:
   ```bash
   docker compose logs -f web worker
   ```

5. **Check database** for email tracking:
   ```bash
   docker compose exec web python manage.py shell
   >>> from bookings.models import BookingEmailDelivery
   >>> BookingEmailDelivery.objects.last()
   ```

---

## ✅ Email Confirmation Checklist

When a customer completes payment, verify:

**Database:**
- [ ] Booking.status = "confirmed"
- [ ] Payment.status = "succeeded"
- [ ] BookingEmailDelivery.status = "sent"
- [ ] Ticket records created with QR codes

**Files:**
- [ ] QR code images in media/ directory

**Logs:**
- [ ] "Email sent" message in worker logs
- [ ] No error messages

**Admin Dashboard:**
- [ ] Go to http://localhost:8000/admin/
- [ ] Click "Booking Email Deliveries"
- [ ] Find booking, verify status = "sent"

---

## 🔧 Troubleshooting

### "Module not found" error
```bash
# Install sendgrid if using that backend
pip install sendgrid-django
docker compose restart web
```

### Emails not appearing in console
```bash
# Check Celery worker is running
docker compose ps | grep worker

# Restart if needed
docker compose restart worker beat
```

### "SMTPAuthenticationError"
```bash
# If using SMTP backend, check credentials in .env
# For Gmail, use App Password (not regular password)
```

### Database connection error
```bash
# Make sure PostgreSQL is running
docker compose restart db

# Wait 10 seconds then try again
```

---

## 📚 For More Information

- **BOOKING_CONFIRMATION_FLOW.md** - Complete flow diagram
- **EMAIL_QUICK_START.md** - Setup for other backends
- **EMAIL_SERVICE_DOCUMENTATION.md** - Full technical reference
- **EMAIL_DOCUMENTATION_INDEX.md** - Navigation hub

---

## ✅ Summary

```
Configuration Status: ✅ COMPLETE
Email Backend: Console (development)
Payment Gateway: Razorpay (configured)
Database: PostgreSQL (configured)
Cache: Redis (configured)
Job Queue: Celery (configured)

Ready to Test: YES ✅

Next: 
1. Restart Docker
2. Run verification steps
3. Test booking with payment
4. Watch email appear in console
5. Done! 🚀
```

---

**Last Updated**: 2024
**Status**: Ready for Testing
**Next**: Follow verification steps above
