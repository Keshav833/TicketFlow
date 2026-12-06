# TicketFlow Email Service - Quick Start Guide

## ✅ Status: Already Fully Implemented

Your TicketFlow project **already has a complete email confirmation system** that sends:
- Booking confirmations with ticket QR codes attached
- Hold notifications (confirmation, warning, expiry, cancellation)
- Automatic retries via Celery
- Error tracking and logging

---

## Quick Setup for Different Email Services

### Option 1: Development (Console - No External Service)
**Default setup. Emails print to console/logs. Perfect for testing.**

```bash
# No setup needed! Already configured in .env.example
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
```

Then run:
```bash
docker compose up -d
docker compose logs -f web  # See emails in console
```

---

### Option 2: Gmail SMTP (Easy, Free)
**For small-scale testing. Limited sending capacity.**

#### Step 1: Enable Gmail App Password
1. Go to myaccount.google.com
2. Security → 2-Step Verification (enable if needed)
3. Security → App passwords
4. Create password for "Mail" and "Windows Computer"
5. Copy the 16-character password

#### Step 2: Update .env
```env
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=xxxx-xxxx-xxxx-xxxx  # Paste the 16-char password
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
DEFAULT_FROM_EMAIL=TicketFlow <your-email@gmail.com>
```

#### Step 3: Restart Celery & Web
```bash
docker compose down
docker compose up -d
```

#### Step 4: Test
```bash
docker compose exec web python manage.py shell
```

```python
from django.core.mail import send_mail
send_mail(
    'Test Subject',
    'Test Body',
    'your-email@gmail.com',
    ['test@example.com'],
)
# Check your Gmail account for the sent mail
```

---

### Option 3: SendGrid (Recommended for Production)
**Best for production. Free tier: 100 emails/day.**

#### Step 1: Create SendGrid Account
1. Go to sendgrid.com
2. Sign up (free tier available)
3. Verify sender email address
4. Create API key (Settings → API Keys → Create Key)

#### Step 2: Install Package
```bash
pip install sendgrid-django
# Update requirements.txt
```

#### Step 3: Update .env
```env
EMAIL_BACKEND=sendgrid_backend.SendgridBackend
SENDGRID_API_KEY=SG.xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
DEFAULT_FROM_EMAIL=TicketFlow <noreply@yourcompany.com>
```

#### Step 4: Update settings.py
```python
# config/settings.py
INSTALLED_APPS = [
    # ... existing apps ...
    'sendgrid_backend',
]
```

#### Step 5: Restart
```bash
docker compose down
docker compose up --build -d
```

---

### Option 4: AWS SES (High Volume, $0.10 per 1,000 emails)
**Best if you're already on AWS.**

#### Step 1: Set Up SES
1. AWS Console → SES → Email Addresses
2. Verify your domain or email address
3. IAM → Create user with SES permissions
4. Get Access Key ID and Secret Access Key

#### Step 2: Install Package
```bash
pip install django-ses
```

#### Step 3: Update .env
```env
EMAIL_BACKEND=django_ses.SESBackend
AWS_SES_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SES_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
AWS_SES_REGION=us-east-1
AWS_SES_REGION_ENDPOINT=email.us-east-1.amazonaws.com
DEFAULT_FROM_EMAIL=TicketFlow <noreply@example.com>
```

#### Step 4: Restart
```bash
docker compose down
docker compose up --build -d
```

---

### Option 5: Mailgun (Flexible, Pay-as-you-go)
**Good alternative to SendGrid.**

#### Step 1: Create Mailgun Account
1. Go to mailgun.com
2. Sign up and verify domain
3. Get API Key from settings

#### Step 2: Install Package
```bash
pip install django-anymail
```

#### Step 3: Update .env
```env
EMAIL_BACKEND=anymail.backends.mailgun.EmailBackend
ANYMAIL_MAILGUN_API_KEY=key-xxxxxxxxxxxxxxxx
ANYMAIL_MAILGUN_SENDER_DOMAIN=ticketflow.com
DEFAULT_FROM_EMAIL=TicketFlow <noreply@ticketflow.com>
```

#### Step 4: Restart
```bash
docker compose down
docker compose up --build -d
```

---

## How to Test Email Sending

### Method 1: Send Test Email via Django Shell
```bash
docker compose exec web python manage.py shell
```

```python
from django.core.mail import send_mail

result = send_mail(
    subject='Test Email from TicketFlow',
    message='This is a test email.',
    from_email='noreply@ticketflow.com',
    recipient_list=['test@example.com'],
    fail_silently=False,
)

print(f"Emails sent: {result}")  # Should print: 1
```

### Method 2: Trigger Real Booking Email
```bash
docker compose exec web python manage.py shell
```

```python
from bookings.email_services import send_booking_confirmation_email

# Replace with actual booking ID
booking_id = 1
result = send_booking_confirmation_email(booking_id)
print(f"Email sent: {result}")  # Should print: 1
```

### Method 3: Check Celery Logs
```bash
docker compose logs -f worker | grep -i email
```

You should see output like:
```
worker | Generated 1 tickets for booking 1 via outbox
worker | Email delivery failed for booking 1 (attempt 1/6)
```

---

## Verify Email Is Being Sent

### Check 1: Celery Worker Status
```bash
docker compose ps
# Worker should be in "Up" status
```

### Check 2: Celery Logs
```bash
docker compose logs worker | head -50
# Should show successful task processing
```

### Check 3: Database Records
```bash
docker compose exec web python manage.py shell
```

```python
from bookings.models import BookingEmailDelivery

# Find email delivery records
deliveries = BookingEmailDelivery.objects.all()
for d in deliveries:
    print(f"Booking {d.booking_id}: {d.status} (attempts: {d.attempts})")
```

Expected output:
```
Booking 1: sent (attempts: 1)
Booking 2: failed (attempts: 2) # Will retry
```

---

## Common Issues & Solutions

### Issue: "No module named 'sendgrid_backend'"

**Solution:** Install the package
```bash
pip install sendgrid-django
docker compose down
docker compose up --build -d
```

### Issue: "Permission denied" / "SMTPAuthenticationError"

**Solution:** Check credentials
```bash
# For Gmail, verify you used an App Password (not your regular password)
# For SendGrid, verify your API key is correct

docker compose exec web python -c "
from django.conf import settings
print(f'Backend: {settings.EMAIL_BACKEND}')
print(f'Host: {settings.EMAIL_HOST}')
print(f'Port: {settings.EMAIL_PORT}')
"
```

### Issue: "SMTPServerDisconnected" or timeout

**Solution:** Check firewall/network
```bash
# Test SMTP connection
docker compose exec web python -c "
import smtplib
try:
    server = smtplib.SMTP('smtp.gmail.com', 587, timeout=5)
    server.starttls()
    print('Connection successful')
except Exception as e:
    print(f'Connection failed: {e}')
"
```

### Issue: Emails sent but not received

**Solution:** Check spam folder and sender verification
1. Add `DEFAULT_FROM_EMAIL` to your verified senders
2. For Gmail: Check "Sent Mail" folder
3. For production: Set up DKIM/SPF records

### Issue: Celery tasks not running

**Solution:** Restart Celery and Celery Beat
```bash
docker compose restart worker beat
docker compose logs -f worker beat
```

---

## Email Content Customization

### Add Company Logo to Email
```python
# bookings/email_services.py

from django.core.mail import EmailMultiAlternatives
from django.templatetags.static import static

email = EmailMultiAlternatives(
    subject=subject,
    body=message,
    from_email=settings.DEFAULT_FROM_EMAIL,
    to=[user.email],
)

# Add HTML template with logo
html_content = f"""
<html>
  <body>
    <img src="https://yourcompany.com/logo.png" alt="Logo">
    <p>{message}</p>
  </body>
</html>
"""

email.attach_alternative(html_content, "text/html")
return email.send()
```

### Use HTML Templates
```python
# bookings/email_services.py

from django.template.loader import render_to_string

html_content = render_to_string(
    'bookings/emails/confirmation.html',
    {'booking': booking, 'tickets': tickets}
)

email.attach_alternative(html_content, "text/html")
```

Then create template:
```html
<!-- bookings/templates/bookings/emails/confirmation.html -->
<html>
  <body>
    <h1>Booking Confirmed!</h1>
    <p>Hi {{ booking.user.first_name }},</p>
    
    <h2>Your Tickets:</h2>
    <ul>
      {% for ticket in tickets %}
        <li>{{ ticket.ticket_number }}</li>
      {% endfor %}
    </ul>
    
    <p>Thank you for booking with TicketFlow!</p>
  </body>
</html>
```

---

## Monitor Email Health in Production

### Set Up Email Delivery Alerts
```python
# bookings/admin.py

@admin.register(BookingEmailDelivery)
class BookingEmailDeliveryAdmin(admin.ModelAdmin):
    list_display = ['booking', 'status', 'attempts', 'updated_at']
    list_filter = ['status', 'updated_at']
    search_fields = ['booking__id', 'booking__user__email']
    
    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        
        # Count failed emails
        failed_count = BookingEmailDelivery.objects.filter(
            status='failed'
        ).count()
        
        extra_context['failed_emails'] = failed_count
        
        return super().changelist_view(request, extra_context)
```

### View in Admin
1. Go to http://localhost:8000/admin/
2. Click "Booking Email Deliveries"
3. Filter by status "failed"
4. Manually retry by updating status to "pending"

---

## Production Deployment Checklist

- [ ] Choose email backend (SendGrid recommended)
- [ ] Set up account and get API key
- [ ] Add credentials to environment variables
- [ ] Test email sending with test booking
- [ ] Set up bounce/complaint handling
- [ ] Configure DKIM/SPF records with your domain
- [ ] Monitor failed emails: `BookingEmailDelivery.objects.filter(status='failed')`
- [ ] Set up alerts for failed emails
- [ ] Document recovery procedure
- [ ] Test with staging environment first

---

## Summary

**Current Status:** ✅ Email system fully implemented and working

**To use it:**
1. Pick an email backend (Gmail, SendGrid, AWS SES, etc.)
2. Add credentials to `.env`
3. Restart Docker: `docker compose down && docker compose up -d`
4. Test: `docker compose exec web python manage.py shell` then send test email

**When a customer books:**
1. ✅ Hold created → Hold confirmation email sent
2. ✅ Payment received → Booking confirmed
3. ✅ Tickets generated → Confirmation email sent with QR codes attached
4. ✅ Hold expires → Expiry email sent
5. ✅ Failed email → Automatic retry every 60 seconds (up to 6 times)

That's it! Your email system is production-ready. 🚀
