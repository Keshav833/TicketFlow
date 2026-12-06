# TicketFlow Email Setup - Visual Guide

## Status: ✅ Already Fully Implemented

Your email system is production-ready. This guide shows how to configure different backends.

---

## 📊 Email System Flow

```
┌─────────────────────────────────────────────────────────────┐
│                   CUSTOMER BOOKS TICKETS                     │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
         ┌──────────────────────────────┐
         │   Booking Created (HELD)      │
         │   - Hold expires in 10 min   │
         └────────────┬─────────────────┘
                      │
                      ▼
         ┌──────────────────────────────┐
         │  OutboxEvent Created         │
         │  - Type: BOOKING_FULFILLMENT │
         │  - Status: PENDING           │
         └────────────┬─────────────────┘
                      │
                      ▼
    ┌────────────────────────────────────────┐
    │  Celery Beat (every 1 minute)          │
    │  dispatch_pending_outbox_events()      │
    │  ✓ Find PENDING events                 │
    │  ✓ Dispatch to workers                 │
    └────────────┬───────────────────────────┘
                 │
                 ▼
    ┌────────────────────────────────────────┐
    │  Celery Worker: fulfill_confirmed_...() │
    │  ✓ Generate tickets                     │
    │  ✓ Create QR codes (PNG)               │
    │  ✓ Queue email send task               │
    └────────────┬───────────────────────────┘
                 │
                 ▼
    ┌────────────────────────────────────────┐
    │  Celery Worker: send_email_task()       │
    │  ✓ Validate booking                     │
    │  ✓ Collect QR files                     │
    │  ✓ Build email message                  │
    │  ✓ Attach QR codes                      │
    │  ✓ Send via Email Backend               │
    │  ✓ Mark as SENT                         │
    └────────────┬───────────────────────────┘
                 │
     ┌───────────┴───────────┐
     │                       │
     ▼ Success              ▼ Failure
  SENT ✓            Retry in 60 sec
                    (up to 6 times)
                           │
                           ▼
                    Status: FAILED
                    (manual review)

┌──────────────────────────────────────────────────────────────┐
│          CUSTOMER RECEIVES EMAIL WITH TICKET ATTACHED        │
│  Subject: Your TicketFlow booking is confirmed!             │
│  Body: Booking ID, event details, venue, seat number        │
│  Attachment: ticket.png (QR code)                           │
└──────────────────────────────────────────────────────────────┘
```

---

## 🎯 Backend Setup Comparison

```
┌─────────────────┬──────────────┬────────────────┬──────────────┐
│ Backend         │ Setup Time   │ Cost           │ Scale        │
├─────────────────┼──────────────┼────────────────┼──────────────┤
│ Console         │ 0 min ⚡      │ Free           │ Dev only     │
│ Gmail SMTP      │ 5 min        │ Free           │ Testing      │
│ SendGrid        │ 10 min 🌟    │ Free (100/day) │ Production   │
│ AWS SES         │ 15 min       │ $0.10/1000     │ Production   │
│ Mailgun         │ 10 min       │ Pay-as-you-go  │ Production   │
└─────────────────┴──────────────┴────────────────┴──────────────┘

🌟 Recommended for production: SendGrid
   - Easy setup
   - Free tier for testing
   - Great dashboard
   - Excellent support
```

---

## 🚀 Setup Steps by Backend

### Option 1: Console (Already Set Up) ⚡

**Current default configuration - no setup needed!**

```bash
# 1. It's already configured in .env.example
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend

# 2. Start Docker
docker compose up -d

# 3. Watch emails in console
docker compose logs -f web

# Example output:
# web | Emails printed to console like this:
# web | --------
# web | Subject: Your TicketFlow booking is confirmed!
# web | From: TicketFlow <noreply@ticketflow.com>
# web | To: customer@example.com
# web | --------
# web | Hello John,
# web | Your booking has been confirmed...
```

✅ **Perfect for**: Development and testing  
❌ **Not for**: Production (emails don't actually send)

---

### Option 2: Gmail SMTP (5 minutes) ✉️

**Step 1: Enable Gmail App Password**

```
1. Go to myaccount.google.com
2. Left menu → Security
3. Enable 2-Step Verification (if not done)
4. Click "App passwords"
5. Select "Mail" and "Windows Computer"
6. Click "Generate"
7. Copy the 16-character password

Result: xxxx-xxxx-xxxx-xxxx
```

**Step 2: Update .env**

```env
# Change from console to SMTP
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend

# Gmail SMTP settings
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=xxxx-xxxx-xxxx-xxxx  # Paste the 16-char password
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_TIMEOUT=10

# From address
DEFAULT_FROM_EMAIL=TicketFlow <your-email@gmail.com>
```

**Step 3: Restart Docker**

```bash
docker compose down
docker compose up -d
```

**Step 4: Test**

```bash
docker compose exec web python manage.py shell
```

```python
from django.core.mail import send_mail

result = send_mail(
    'Test from TicketFlow',
    'If you see this, Gmail SMTP is working!',
    'your-email@gmail.com',
    ['test@example.com'],
)

print(f"Sent: {result}")  # Should print: 1
```

✅ **Perfect for**: Testing with real email  
⚠️ **Limitations**: Rate limited (100 emails/day)

---

### Option 3: SendGrid (10 minutes) 🌟 RECOMMENDED

**Step 1: Create SendGrid Account**

```
1. Go to sendgrid.com
2. Click "Sign Up Free"
3. Complete registration
4. Verify email
5. Go to Settings → API Keys
6. Click "Create API Key"
7. Name: "TicketFlow"
8. Full Access → Create
9. Copy the key (starts with "SG.")

Result: SG.xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

**Step 2: Verify Sender Email**

```
1. In SendGrid dashboard
2. Go to Settings → Sender Authentication
3. Click "Verify a Single Sender"
4. Add your email (noreply@yourcompany.com recommended)
5. Check inbox for verification link
```

**Step 3: Install Package**

```bash
pip install sendgrid-django

# Update requirements.txt
echo "sendgrid-django==4.2.0" >> requirements.txt
```

**Step 4: Update .env**

```env
EMAIL_BACKEND=sendgrid_backend.SendgridBackend
SENDGRID_API_KEY=SG.xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
DEFAULT_FROM_EMAIL=TicketFlow <noreply@yourcompany.com>
```

**Step 5: Rebuild and Restart**

```bash
docker compose down
docker compose up --build -d
```

**Step 6: Test**

```bash
docker compose exec web python manage.py shell
```

```python
from django.core.mail import send_mail

send_mail(
    'Test from TicketFlow',
    'SendGrid is working!',
    'noreply@yourcompany.com',
    ['test@example.com'],
)
```

✅ **Perfect for**: Production  
✅ **Free tier**: 100 emails/day  
✅ **Dashboard**: Awesome analytics  
✅ **Reliability**: 99.95% uptime

---

### Option 4: AWS SES (15 minutes)

**Step 1: Set Up AWS SES**

```
1. AWS Console → SES
2. Region: Choose closest to your users
3. Email Addresses → Verify New Email Address
4. Enter: noreply@yourcompany.com
5. Click link in verification email
6. IAM → Users → Add User
7. Username: ticketflow-ses
8. Permissions: AmazonSESFullAccess
9. Create Access Key (download CSV)
```

**Step 2: Get Credentials**

From the downloaded CSV:
```
Access key ID: AKIAIOSFODNN7EXAMPLE
Secret access key: wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
```

**Step 3: Install Package**

```bash
pip install django-ses
```

**Step 4: Update .env**

```env
EMAIL_BACKEND=django_ses.SESBackend
AWS_SES_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SES_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
AWS_SES_REGION=us-east-1
AWS_SES_REGION_ENDPOINT=email.us-east-1.amazonaws.com
DEFAULT_FROM_EMAIL=TicketFlow <noreply@yourcompany.com>
```

**Step 5: Rebuild and Restart**

```bash
docker compose down
docker compose up --build -d
```

✅ **Perfect for**: AWS users  
✅ **Cost**: $0.10 per 1,000 emails  
✅ **Scale**: Unlimited

---

## 🧪 Testing Your Setup

### Quick Test Flow

```
1. Configure backend in .env
   ↓
2. Restart Docker
   docker compose down && docker compose up -d
   ↓
3. Wait 10 seconds (containers starting)
   ↓
4. Test send via Django shell
   docker compose exec web python manage.py shell
   ↓
5. Run send_mail() command
   ↓
6. Check destination inbox / spam folder
   ↓
7. ✅ Success or ❌ Debug error
```

### Test Commands

```bash
# Test 1: Console output
docker compose logs -f web

# Test 2: Send test email
docker compose exec web python manage.py shell
# Then type:
from django.core.mail import send_mail
send_mail('Test', 'Body', 'from@example.com', ['to@example.com'])

# Test 3: Check Celery worker
docker compose logs -f worker | grep -i email

# Test 4: Run test suite
docker compose exec web pytest bookings/tests/test_emails.py -v

# Test 5: Check database
docker compose exec web python manage.py shell
from bookings.models import BookingEmailDelivery
BookingEmailDelivery.objects.all()
```

---

## 📊 Monitoring Dashboard

### Admin Panel

```
1. Go to http://localhost:8000/admin/
2. Login with superuser account
3. Click "Booking Email Deliveries"

Dashboard shows:
├── Status filter (sent/failed/pending/processing)
├── Attempts (number of retries)
├── Last Error (error message)
├── Timestamps (created/updated)
└── Quick actions (manual retry)

Example:
┌────────────────────────────────────────────────────┐
│ Booking Email Deliveries                            │
├────┬────────┬──────────┬─────────────┬──────────────┤
│ ID │ Status │ Attempts │ Last Error  │ Updated      │
├────┼────────┼──────────┼─────────────┼──────────────┤
│ 1  │ ✅ Sent│    1     │             │ 2 mins ago   │
│ 2  │ 🔄 ... │    2     │ SMTP error  │ 1 min ago    │
│ 3  │ ❌ ... │    6     │ Timeout     │ Just now     │
└────┴────────┴──────────┴─────────────┴──────────────┘
```

### Command Line Checks

```bash
# Check pending emails
docker compose exec web python manage.py shell
>>> from bookings.models import BookingEmailDelivery
>>> BookingEmailDelivery.objects.filter(status='pending')

# Check failed emails
>>> BookingEmailDelivery.objects.filter(status='failed').values('booking_id', 'last_error')

# Count by status
>>> from django.db.models import Count
>>> BookingEmailDelivery.objects.values('status').annotate(count=Count('id'))
```

---

## 🔧 Configuration Quick Reference

### All Environment Variables

```env
# Backend Selection
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
# OR
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
# OR  
EMAIL_BACKEND=sendgrid_backend.SendgridBackend
# OR
EMAIL_BACKEND=django_ses.SESBackend

# SMTP Configuration (if using SMTP backend)
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=email@gmail.com
EMAIL_HOST_PASSWORD=password
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_TIMEOUT=10

# SendGrid Configuration (if using SendGrid)
SENDGRID_API_KEY=SG.xxxxxxxx

# AWS SES Configuration (if using SES)
AWS_SES_ACCESS_KEY_ID=AKIA...
AWS_SES_SECRET_ACCESS_KEY=wJal...
AWS_SES_REGION=us-east-1

# From Address (All backends)
DEFAULT_FROM_EMAIL=TicketFlow <noreply@example.com>
```

---

## ✅ Verification Checklist

```
After setup, verify:

□ Email backend configured in .env
□ Docker restarted: docker compose down && docker compose up -d
□ Test email sent successfully
□ Email received in inbox (or spam)
□ Celery worker running: docker compose ps
□ No errors in logs: docker compose logs worker
□ Database record created: BookingEmailDelivery table
□ Status shows "sent": BookingEmailDelivery.objects.last()

If all checked: ✅ Ready for production!
```

---

## 🚨 Troubleshooting

### "Module not found: sendgrid_backend"

```bash
# Solution: Install the package
pip install sendgrid-django
docker compose down
docker compose up --build -d
```

### "SMTPAuthenticationError: 535 Authentication failed"

```bash
# Solution: Check credentials
# Gmail: Use App Password (not regular password)
# SendGrid: Check API key starts with "SG."
# AWS SES: Verify Access Key and Secret Key
```

### "Connection timeout" or "No route to host"

```bash
# Solution: Firewall/network issue
# - Check if backend service is accessible
# - For Gmail: May need to unblock less secure apps
# - For SendGrid: Check API key permissions
```

### "Email delivered but showing in spam"

```bash
# Solution: Set up authentication
# - Configure DKIM records
# - Configure SPF records
# - Configure DMARC records
# - SendGrid/SES has guides for this
```

### "Celery worker not running"

```bash
# Check status
docker compose ps

# Restart
docker compose restart worker beat

# Check logs
docker compose logs worker
```

---

## 📈 Production Deployment

```
Pre-launch checklist:

□ Email backend: SendGrid (or AWS SES)
□ Domain verified in email service
□ DKIM/SPF records configured
□ Test run completed successfully
□ Error monitoring set up
□ Backup MX record ready
□ Rate limits configured
□ Logging enabled
□ Backups scheduled
□ Documentation completed

Launch:
1. Deploy .env to production
2. Restart Celery worker
3. Monitor logs for 24 hours
4. Set up alerts for failed emails
5. Document runbooks

Post-launch:
1. Monitor delivery rates
2. Watch for bounces/complaints
3. Check error rates daily
4. Performance tune Celery workers
5. Update documentation
```

---

## Summary

```
Current Status: ✅ Email system ready to use

Quick Setup Path:
1. Console  → Dev/Testing (0 min setup)
2. Gmail    → Real testing (5 min setup)  
3. SendGrid → Production (10 min setup) 🌟

Your email sends:
✅ Booking confirmations with QR code
✅ Hold notifications
✅ Automatic retries on failure
✅ Full delivery tracking
✅ Error monitoring via admin

All Async via Celery:
✅ No request blocking
✅ Reliable delivery
✅ Automatic retries
✅ Database tracking

Production Ready: YES ✅
```

---

## Next Steps

1. **Choose a backend** (SendGrid recommended)
2. **Update .env** with credentials
3. **Restart Docker**: `docker compose down && docker compose up -d`
4. **Test**: Send a test email
5. **Deploy**: Push to staging first
6. **Monitor**: Check admin panel for delivery status
7. **Done**: Customers receive emails! 🎉

Questions? Check the detailed docs:
- EMAIL_SERVICE_DOCUMENTATION.md (complete reference)
- EMAIL_QUICK_START.md (setup guides)
- EMAIL_CODE_REFERENCE.md (code examples)
