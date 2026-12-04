"""
Quick script to reset stuck payments in CREATING status.
Run with: python fix_stuck_payment.py
"""

import os
import sys
import django

# Add project to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Setup Django with minimal config to avoid celery import
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

# Monkey patch to avoid celery import error
import config
config.celery = type('obj', (object,), {'app': None})

django.setup()

from bookings.models import Payment, Booking

def fix_stuck_payments():
    """Reset payments stuck in CREATING status to FAILED."""
    
    stuck_payments = Payment.objects.filter(
        status=Payment.Status.CREATING
    ).select_related('booking')
    
    if not stuck_payments.exists():
        print("✓ No stuck payments found.")
        return
    
    print(f"\nFound {stuck_payments.count()} stuck payment(s):\n")
    
    for payment in stuck_payments:
        print(f"Payment ID: {payment.id}")
        print(f"  Booking ID: {payment.booking_id}")
        print(f"  Amount: ₹{payment.amount}")
        print(f"  Created: {payment.created_at}")
        print(f"  Provider Order ID: {payment.provider_order_id or 'Not created'}")
        print()
    
    response = input("Reset these payments to FAILED status? (yes/no): ").strip().lower()
    
    if response == 'yes':
        count = stuck_payments.update(status=Payment.Status.FAILED)
        print(f"\n✓ Reset {count} payment(s) to FAILED status.")
        print("You can now create a new payment order.")
    else:
        print("\nNo changes made.")

if __name__ == '__main__':
    fix_stuck_payments()
