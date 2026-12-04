-- SQL script to check payment status and diagnose issues
-- Run with: psql -U ticketflow -d ticketflow -h 127.0.0.1 -p 5433 -f check_payment_status.sql

\echo '=============================================='
\echo 'PAYMENT STATUS CHECKER'
\echo '=============================================='
\echo ''

\echo '1. All Payments (Last 10):'
\echo '----------------------------------------------'
SELECT 
    id,
    booking_id,
    status,
    provider_order_id,
    provider_payment_id,
    amount,
    created_at,
    EXTRACT(EPOCH FROM (NOW() - created_at))/60 as age_minutes
FROM bookings_payment
ORDER BY created_at DESC
LIMIT 10;

\echo ''
\echo '2. Stuck/Failed Payments:'
\echo '----------------------------------------------'
SELECT 
    id,
    booking_id,
    status,
    provider_order_id,
    created_at,
    CASE 
        WHEN status = 'creating' AND provider_order_id = '' THEN '❌ Stuck - Never reached Razorpay'
        WHEN status = 'creating' AND provider_order_id != '' THEN '⚠️ Stuck - Order created but uncertain'
        WHEN status = 'failed' AND provider_order_id = '' THEN '✅ Failed cleanly - Can retry'
        WHEN status = 'failed' AND provider_order_id != '' THEN '⚠️ Failed after order - Needs reconciliation'
        ELSE status
    END as diagnosis
FROM bookings_payment
WHERE status IN ('creating', 'failed')
ORDER BY created_at DESC;

\echo ''
\echo '3. Payment Status Distribution:'
\echo '----------------------------------------------'
SELECT 
    status,
    COUNT(*) as count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER(), 2) as percentage
FROM bookings_payment
GROUP BY status
ORDER BY count DESC;

\echo ''
\echo '4. Recent Payment Errors (Last 24h):'
\echo '----------------------------------------------'
SELECT 
    id,
    booking_id,
    status,
    provider_order_id,
    created_at,
    NOW() - created_at as age
FROM bookings_payment
WHERE status IN ('failed', 'creating')
  AND created_at > NOW() - INTERVAL '24 hours'
ORDER BY created_at DESC;

\echo ''
\echo '=============================================='
\echo 'DIAGNOSIS COMPLETE'
\echo '=============================================='
\echo ''
\echo 'Next Steps:'
\echo '  - If you see "Stuck - Never reached Razorpay":'
\echo '    Run: UPDATE bookings_payment SET status = '\''failed'\'' WHERE status = '\''creating'\'' AND provider_order_id = '\''\'\'';'
\echo ''
\echo '  - If you see "Failed cleanly - Can retry":'
\echo '    You can retry payment creation immediately!'
\echo ''
\echo '  - Check terminal/logs for the actual error message'
\echo ''
