"""
Direct database fix for stuck payments - bypasses Django ORM setup issues.
Run with: python fix_payment_direct.py
"""

import psycopg2
from datetime import datetime

# Database connection settings from .env
DB_NAME = "ticketflow"
DB_USER = "ticketflow"
DB_PASSWORD = "Kalu3112"
DB_HOST = "127.0.0.1"
DB_PORT = "5433"

def fix_stuck_payments():
    """Reset payments stuck in CREATING status to FAILED."""
    
    try:
        # Connect to database
        conn = psycopg2.connect(
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            host=DB_HOST,
            port=DB_PORT
        )
        
        cursor = conn.cursor()
        
        # Find stuck payments
        cursor.execute("""
            SELECT id, booking_id, amount, created_at, provider_order_id, status
            FROM bookings_payment
            WHERE status IN ('creating', 'pending')
            ORDER BY id DESC
        """)
        
        stuck_payments = cursor.fetchall()
        
        if not stuck_payments:
            print("✓ No stuck payments found.")
            conn.close()
            return
        
        print(f"\nFound {len(stuck_payments)} stuck payment(s):\n")
        
        for payment in stuck_payments:
            pid, booking_id, amount, created_at, provider_order_id, status = payment
            print(f"Payment ID: {pid}")
            print(f"  Status: {status}")
            print(f"  Booking ID: {booking_id}")
            print(f"  Amount: ₹{amount}")
            print(f"  Created: {created_at}")
            print(f"  Provider Order ID: {provider_order_id or 'Not created'}")
            print()
        
        response = input("Reset these payments to FAILED status? (yes/no): ").strip().lower()
        
        if response == 'yes':
            # Update to FAILED
            cursor.execute("""
                UPDATE bookings_payment
                SET status = 'failed', updated_at = NOW()
                WHERE status IN ('creating', 'pending')
            """)
            
            count = cursor.rowcount
            conn.commit()
            
            print(f"\n✓ Reset {count} payment(s) to FAILED status.")
            print("You can now create a new payment order.")
        else:
            print("\nNo changes made.")
        
        cursor.close()
        conn.close()
        
    except psycopg2.Error as e:
        print(f"❌ Database error: {e}")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == '__main__':
    print("=" * 60)
    print("Payment Recovery Tool")
    print("=" * 60)
    fix_stuck_payments()
