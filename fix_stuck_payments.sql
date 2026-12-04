-- SQL script to view and fix stuck payments
-- Run with: psql -U ticketflow -d ticketflow -h 127.0.0.1 -p 5433 -f fix_stuck_payments.sql

-- First, let's see what stuck payments exist
\echo '==============================================='
\echo 'STUCK PAYMENTS IN CREATING/PENDING STATUS'
\echo '==============================================='
\echo ''

SELECT 
    id as payment_id,
    booking_id,
    status,
    amount,
    provider_order_id,
    provider_payment_id,
    created_at,
    updated_at
FROM bookings_payment
WHERE status IN ('creating', 'pending')
ORDER BY created_at DESC;

\echo ''
\echo '==============================================='
\echo 'RESETTING STUCK PAYMENTS TO FAILED STATUS'
\echo '==============================================='
\echo ''

-- Update stuck payments to FAILED
UPDATE bookings_payment
SET 
    status = 'failed',
    updated_at = NOW()
WHERE status IN ('creating', 'pending')
RETURNING id, booking_id, status;

\echo ''
\echo '✓ Payments have been reset to FAILED status.'
\echo 'You can now create a new payment order.'
\echo ''
