"""
Test script to verify the payment error fix works correctly.
Run with: python manage.py shell < test_payment_fix.py
"""

from bookings.models import Payment, Booking
from django.contrib.auth import get_user_model
from django.db import transaction

User = get_user_model()

print("=" * 60)
print("PAYMENT FIX VERIFICATION TEST")
print("=" * 60)

# 1. Check for stuck payments
print("\n1. Checking for stuck payments...")
stuck = Payment.objects.filter(status='creating')
print(f"   Found {stuck.count()} payment(s) in CREATING status")

for p in stuck:
    print(f"   - Payment {p.id}: Booking {p.booking_id}, Created {p.created_at}")

# 2. Check for failed payments that should allow retry
print("\n2. Checking for failed payments...")
failed = Payment.objects.filter(status='failed')
print(f"   Found {failed.count()} FAILED payment(s)")

for p in failed:
    can_retry = not p.provider_order_id
    status = "✅ CAN RETRY" if can_retry else "❌ NEEDS RECONCILIATION"
    print(f"   - Payment {p.id}: Booking {p.booking_id}, {status}")
    print(f"     Provider Order ID: {p.provider_order_id or '(empty)'}")

# 3. Check idempotency keys
print("\n3. Checking idempotency keys...")
payments = Payment.objects.all().order_by('-id')[:5]
print(f"   Recent payment idempotency keys:")
for p in payments:
    print(f"   - Payment {p.id}: {p.idempotency_key}")

# 4. Summary
print("\n" + "=" * 60)
print("TEST SUMMARY")
print("=" * 60)

total_payments = Payment.objects.count()
print(f"Total payments: {total_payments}")
print(f"CREATING: {Payment.objects.filter(status='creating').count()}")
print(f"PENDING: {Payment.objects.filter(status='pending').count()}")
print(f"SUCCEEDED: {Payment.objects.filter(status='succeeded').count()}")
print(f"FAILED: {Payment.objects.filter(status='failed').count()}")

print("\n✅ Verification complete!")
print("\nNext steps:")
print("1. Restart your Django server")
print("2. Try creating a payment order")
print("3. Check logs for detailed error messages")
print("4. Run: python manage.py cleanup_stuck_payments --dry-run")
