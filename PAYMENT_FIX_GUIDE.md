# Payment Error Fix - Quick Guide

## ✅ What Was Fixed

### 1. **Proper Error Logging**
- Now logs actual Razorpay API errors with full details
- Distinguishes between different error types (auth, network, server)
- Helps diagnose the real problem instead of showing generic message

### 2. **Auto-Cleanup Failed Payments**
- Payments that fail during API call are immediately marked as `FAILED`
- Allows users to retry without manual intervention
- Prevents "stuck in CREATING" state

### 3. **Retry Logic**
- Failed payments (with no `provider_order_id`) can be retried automatically
- Fixed idempotency key to allow multiple retry attempts
- Now uses timestamp: `booking_{id}_razorpay_{timestamp}`

### 4. **Periodic Cleanup Task**
- Celery task runs every 5 minutes
- Auto-marks stuck payments (>5 mins in CREATING) as FAILED
- Prevents indefinite blocking

---

## 🚀 How to Use

### Step 1: Restart Your Server
```bash
# Stop current server (Ctrl+C)
python manage.py runserver
```

### Step 2: Try Payment Again
Your payment creation should now work and show better error messages if it fails.

### Step 3: Monitor Logs
Check your console/logs for detailed error messages:
- `AuthenticationError` → Check Razorpay credentials
- `ConnectionError` → Network issue
- `BadRequestError` → Invalid request data

---

## 🔧 Manual Cleanup (If Needed)

### Option 1: Management Command
```bash
# Dry run to see what would be cleaned
python manage.py cleanup_stuck_payments --dry-run

# Actually clean up stuck payments
python manage.py cleanup_stuck_payments

# Custom age threshold (default 5 minutes)
python manage.py cleanup_stuck_payments --age-minutes 10
```

### Option 2: SQL Query
```bash
# Connect to database
$env:PGPASSWORD='Kalu3112'
psql -U ticketflow -d ticketflow -h 127.0.0.1 -p 5433

# Run cleanup
UPDATE bookings_payment 
SET status = 'failed', updated_at = NOW()
WHERE status = 'creating' 
  AND created_at < NOW() - INTERVAL '5 minutes';
```

### Option 3: Django Shell
```bash
python manage.py shell
```

```python
from bookings.models import Payment
from django.utils import timezone
from datetime import timedelta

# Find stuck payments
threshold = timezone.now() - timedelta(minutes=5)
stuck = Payment.objects.filter(status='creating', created_at__lt=threshold)
print(f"Found {stuck.count()} stuck payments")

# Mark as failed
stuck.update(status='failed', updated_at=timezone.now())
print("Cleaned up!")
```

---

## 📊 Monitoring

### Check Payment Status
```sql
-- Current status distribution
SELECT status, COUNT(*) 
FROM bookings_payment 
GROUP BY status;

-- Stuck payments (should be 0)
SELECT id, booking_id, created_at, 
       EXTRACT(EPOCH FROM (NOW() - created_at))/60 as age_minutes
FROM bookings_payment 
WHERE status = 'creating'
ORDER BY created_at DESC;

-- Failed payments ready for retry
SELECT id, booking_id, provider_order_id, created_at
FROM bookings_payment
WHERE status = 'failed' AND provider_order_id = ''
ORDER BY created_at DESC
LIMIT 10;
```

### View Logs
```bash
# Real-time logs
tail -f logs/django.log

# Search for payment errors
grep "Razorpay.*error" logs/django.log

# Count errors by type
grep "Razorpay" logs/django.log | cut -d':' -f4 | sort | uniq -c
```

---

## 🐛 Troubleshooting

### Error: "Payment order creation failed due to invalid request"
**Cause:** Razorpay rejected the request (wrong credentials, invalid amount, etc.)

**Fix:**
1. Check `.env` for correct `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`
2. Verify you're using test credentials for test mode
3. Check amount is positive and valid

### Error: "Payment gateway is temporarily unavailable"
**Cause:** Network/server error when calling Razorpay

**Fix:**
1. Check internet connection
2. Verify Razorpay status: https://status.razorpay.com/
3. Wait a few minutes and retry
4. Contact support if persistent

### Error: "An existing payment requires reconciliation"
**Cause:** Previous payment in uncertain state

**Fix:**
```bash
# Clean up stuck payments
python manage.py cleanup_stuck_payments
```

### Payment Stuck in CREATING
**Auto-fixed by:** Celery task runs every 5 minutes

**Manual fix:**
```bash
python manage.py cleanup_stuck_payments
```

---

## 📝 New Error Messages

### Before (Unhelpful)
```
"Payment order creation could not be confirmed. 
The payment attempt needs reconciliation before retrying."
```

### After (Helpful)
- **Auth Error:** "Payment order creation failed due to invalid request. Please try again or contact support."
- **Network Error:** "Payment gateway is temporarily unavailable. Please contact support with booking ID: 123."
- **Unknown Error:** "Payment order creation failed unexpectedly. Please try again or contact support."

Plus detailed logs showing the actual exception!

---

## 🔄 Testing the Fix

### 1. Test Normal Payment
```bash
# Should work normally
curl -X POST http://localhost:8000/api/bookings/payments/create-order/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"booking_id": 1}'
```

### 2. Test Invalid Credentials
```bash
# Edit .env temporarily
RAZORPAY_KEY_ID=invalid_key

# Restart server and try payment
# Should see: "Payment order creation failed due to invalid request"
# Payment should be marked FAILED immediately
```

### 3. Test Retry After Failure
```bash
# Fix credentials in .env
RAZORPAY_KEY_ID=rzp_test_U7sRfLNzk9tzFv

# Restart and try payment again for same booking
# Should work now!
```

### 4. Verify Cleanup Task
```bash
# Check current payment status
psql -U ticketflow -d ticketflow -h 127.0.0.1 -p 5433 \
  -c "SELECT id, status, created_at FROM bookings_payment WHERE status='creating';"

# Wait 5 minutes (or run manually)
python manage.py cleanup_stuck_payments

# Should be cleaned up
```

---

## 🎯 Key Changes in Code

### File: `bookings/payment_services.py`

**Line 130:** Idempotency key now includes timestamp
```python
idempotency_key=f"booking_{booking.id}_razorpay_{timestamp}"
```

**Lines 155-200:** Enhanced error handling
- Catches specific Razorpay exceptions
- Logs full error details
- Marks payments as FAILED appropriately
- Shows helpful error messages

**Lines 73-82:** Allows retry for failed payments
```python
if existing_payment.status == Payment.Status.FAILED and not existing_payment.provider_order_id:
    pass  # Allow retry
```

### File: `bookings/tasks.py`

**New task:** `cleanup_stuck_payments()`
- Runs every 5 minutes via Celery Beat
- Auto-marks stuck payments as FAILED

### File: `bookings/management/commands/cleanup_stuck_payments.py`

**New command:** Manual cleanup tool
- `python manage.py cleanup_stuck_payments`

---

## ✨ Benefits

1. **Better UX:** Users can retry failed payments automatically
2. **Better Debugging:** Logs show actual errors
3. **Auto-Recovery:** Stuck payments cleaned up automatically
4. **Proper Monitoring:** Easy to see what's failing and why

---

## 📞 Support

If you still encounter issues:

1. **Check logs** for the actual error
2. **Run cleanup command** to clear stuck payments
3. **Verify credentials** in `.env`
4. **Contact support** with:
   - Booking ID
   - Payment ID (from logs)
   - Exact error message
   - Timestamp when error occurred
