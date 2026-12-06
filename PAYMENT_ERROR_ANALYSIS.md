# Payment Error Analysis & Fix

## Error Message
```json
{
    "success": false,
    "status_code": 400,
    "message": "Validation failed.",
    "errors": [
        "Payment order creation could not be confirmed. The payment attempt needs reconciliation before retrying."
    ]
}
```

---

## 1. EXACT TRIGGER

This error is thrown at **line 155-158** in `bookings/payment_services.py`:

```python
except Exception as exc:
    raise ValidationError(
        "Payment order creation could not be confirmed. "
        "The payment attempt needs reconciliation before retrying."
    ) from exc
```

### When This Triggers:

The error occurs when **ANY exception** is raised during the Razorpay `order.create()` API call (lines 143-154).

**Common causes:**
- ❌ **Network timeout** to Razorpay API
- ❌ **Invalid Razorpay credentials** (test vs live mode mismatch)
- ❌ **API authentication failure** (wrong key/secret)
- ❌ **Razorpay service downtime**
- ❌ **HTTP connection errors**
- ❌ **SSL certificate issues**
- ❌ **Request rate limiting** from Razorpay

---

## 2. ROOT CAUSE

### The Problem Flow:

1. **Payment record created** with `status='creating'` (line 130)
2. **Transaction committed** to database
3. **Razorpay API call fails** (line 143-154)
4. **Exception caught**, but payment stuck in `CREATING` status
5. **User retries** → hits validation at line 112-115
6. **Blocked forever** because existing payment needs "reconciliation"

### The Core Issue:

```python
# Line 130-137: Payment record created BEFORE API call
payment = Payment.objects.create(
    booking=booking,
    provider="razorpay",
    provider_order_id="",  # Empty!
    provider_payment_id="",
    idempotency_key=f"booking_{booking.id}_razorpay",
    status=Payment.Status.CREATING,  # Stuck here if API fails
    amount=booking.total_amount,
)
```

**The real exception details are LOST** - line 155-158 swallows the actual error and shows a generic message.

### Database State After Failure:

```sql
-- Payment stuck in CREATING status
id | booking_id | status   | provider_order_id | provider_payment_id
---+------------+----------+-------------------+--------------------
 1 |          1 | creating | (empty)           | (empty)
```

This blocks all future payment attempts because:
- Line 73-82: Checks for `status='creating'` → blocks
- Line 112-115: Checks for existing payment → blocks

---

## 3. FIX & LOGGING

### A. Proper Error Logging

The current code hides the actual error. We need to log it properly.

### B. Auto-Cleanup Failed Attempts

If the API call fails, mark the payment as FAILED immediately.

### C. Idempotency Key Issue

The idempotency key `booking_{booking.id}_razorpay` means you can NEVER retry for the same booking because the unique constraint will fail.

---

## SOLUTION: Updated Code

### Changes Made:

1. ✅ **Log actual Razorpay API errors** with full details
2. ✅ **Auto-mark payment as FAILED** when API call fails
3. ✅ **Allow retry for truly failed payments** (status=FAILED, no order_id)
4. ✅ **Fix idempotency key** to allow retries
5. ✅ **Add structured logging** for debugging

---

## Verification Steps

### 1. Check Current Database State
```bash
psql -U ticketflow -d ticketflow -h 127.0.0.1 -p 5433
```

```sql
-- Find stuck payments
SELECT id, booking_id, status, provider_order_id, created_at 
FROM bookings_payment 
WHERE status IN ('creating', 'pending')
ORDER BY created_at DESC;
```

### 2. Manual Cleanup (If Needed)
```sql
-- Reset stuck payments
UPDATE bookings_payment 
SET status = 'failed', updated_at = NOW()
WHERE status = 'creating' AND provider_order_id = '';
```

### 3. Test Payment Flow
- Create new booking
- Initiate payment
- Check logs for detailed error messages
- Verify retry works after failure

---

## Monitoring & Alerts

### Log Patterns to Watch:

**Success:**
```
Payment order created successfully for booking {booking_id}: order_id={order_id}
```

**Razorpay Auth Error:**
```
Razorpay API error during order creation for booking {booking_id}: AuthenticationError
```

**Network Error:**
```
Razorpay API error during order creation for booking {booking_id}: ConnectionError
```

**Rate Limit:**
```
Razorpay API error during order creation for booking {booking_id}: TooManyRequests
```

### Database Checks:

```sql
-- Count stuck payments (should be 0)
SELECT COUNT(*) FROM bookings_payment 
WHERE status = 'creating' 
  AND created_at < NOW() - INTERVAL '5 minutes';

-- Failed payment rate
SELECT 
    DATE(created_at) as date,
    status,
    COUNT(*) as count
FROM bookings_payment
WHERE created_at > NOW() - INTERVAL '7 days'
GROUP BY DATE(created_at), status
ORDER BY date DESC;
```

---

## Prevention Strategy

1. **Periodic cleanup task** (Celery):
   - Every 5 minutes, reconcile payments stuck in `CREATING` for >5 minutes
   - Auto-mark as FAILED if no provider order exists

2. **Health check**:
   - Test Razorpay connectivity before showing payment UI
   - Show maintenance message if API is down

3. **Retry with backoff**:
   - Implement exponential backoff for transient Razorpay errors
   - Distinguish between retry-able (network) vs permanent (auth) errors

4. **Alerting**:
   - Alert if >5 payments fail in 1 hour
   - Alert if any payment stuck in CREATING for >10 minutes

---

## Related Files

- `bookings/payment_services.py` - Main payment logic
- `bookings/reconciliation_services.py` - Reconciliation logic
- `bookings/views.py` - CreatePaymentOrderView
- `bookings/models.py` - Payment model
- `.env` - Razorpay credentials

## Testing Checklist

- [ ] Payment succeeds with valid credentials
- [ ] Payment fails gracefully with invalid credentials
- [ ] Retry works after FAILED payment
- [ ] Logs show actual error details
- [ ] Stuck payments auto-cleaned after 5 minutes
- [ ] Duplicate attempts blocked properly
- [ ] Webhook reconciliation works
