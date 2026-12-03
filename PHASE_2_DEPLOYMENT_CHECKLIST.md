# Phase 2: Session-Based Bookings - Deployment Checklist

**Last Updated**: November 20, 2026  
**Status**: Ready for deployment  
**Review Date**: [To be filled by reviewer]

---

## Pre-Deployment Verification

### Code Review
- [ ] All files reviewed (models, migrations, services, views, serializers)
- [ ] No circular imports detected
- [ ] All imports resolvable
- [ ] Type hints present where applicable
- [ ] Docstrings complete and accurate
- [ ] Error handling complete (try/except with logging)
- [ ] Transaction safety verified (atomic operations)
- [ ] Concurrency safety verified (SELECT FOR UPDATE, constraints)

### Test Verification
- [ ] 15 SessionSeat tests passing locally
- [ ] 40 SessionHold tests passing locally
- [ ] 25 SessionBookingItem tests passing locally
- [ ] 30 Integration tests passing locally
- [ ] **Total: 110+ tests passing**

### Database Verification
- [ ] DBA privilege grant documented (REFERENCES on events_eventsession)
- [ ] Migration files reviewed (0019, 0020, 0021)
- [ ] No manual data migration needed
- [ ] Backward compatibility verified (Phase 1 unaffected)

### Documentation
- [ ] Architecture document reviewed
- [ ] API endpoints documented
- [ ] Data flow diagrams reviewed
- [ ] Constraints and uniqueness rules documented
- [ ] Performance characteristics documented

---

## Pre-Production Setup (Staging Environment)

### Database Preparation
- [ ] Create staging database backup
- [ ] DBA privilege grant executed:
  ```sql
  GRANT REFERENCES ON TABLE events_eventsession TO ticketflow;
  ```
- [ ] Verify grant applied:
  ```sql
  SELECT grantee, privilege_type 
  FROM information_schema.role_table_grants 
  WHERE table_name='events_eventsession' AND grantee='ticketflow';
  ```

### Code Deployment
- [ ] Create feature branch: `git checkout -b phase-2-session-bookings`
- [ ] Pull latest main: `git pull origin main`
- [ ] All Phase 2 commits squashed into logical chunks:
  - [ ] Commit 1: SessionSeat model + migration 0019
  - [ ] Commit 2: SessionHold model + migration 0020 + services
  - [ ] Commit 3: SessionBookingItem model + migration 0021 + payment integration
  - [ ] Commit 4: Tests (all phases)
  - [ ] Commit 5: Documentation

### Staging Verification
- [ ] Code deployed to staging
- [ ] All 110+ tests passing on staging:
  ```bash
  docker-compose exec web pytest \
    bookings/tests/test_session_seat_model.py \
    bookings/tests/test_session_hold_creation.py \
    bookings/tests/test_session_booking_items.py \
    bookings/tests/test_session_booking_integration.py \
    -v --tb=short
  ```
- [ ] No new warnings or errors in logs

### Manual Testing on Staging

**Scenario 1: Create Session Seats**
- [ ] Navigate to admin: /admin/bookings/sessionseat/
- [ ] Verify 5+ SessionSeats created for test session
- [ ] Verify status = AVAILABLE
- [ ] Verify tier linked correctly

**Scenario 2: Create Hold**
- [ ] POST /api/bookings/session-holds/
- [ ] Request body:
  ```json
  {
    "session_id": 1,
    "session_seat_ids": [1, 2, 3]
  }
  ```
- [ ] Verify response: Booking with status=HELD
- [ ] Verify 3 SessionHolds created with status=ACTIVE
- [ ] Verify 3 SessionSeats marked as HELD
- [ ] Verify expires_at = now + ~10 minutes

**Scenario 3: Verify Hold Expiry Calculation**
- [ ] Check SessionHold.expires_at vs timezone.now()
- [ ] Verify difference ≈ 600 seconds (10 minutes)

**Scenario 4: Simulate Payment Verification**
- [ ] Update Booking.status to CONFIRMED
- [ ] Run convert_session_holds_to_booking_items()
- [ ] Verify SessionBookingItem[] created (3 items)
- [ ] Verify price snapshot = Decimal('500.00')
- [ ] Verify SessionHold[].status = CONVERTED
- [ ] Verify SessionSeat[].status = SOLD

**Scenario 5: Double-Booking Prevention**
- [ ] Create hold on seat #1 (Customer A)
- [ ] Try to create hold on seat #1 (Customer B)
- [ ] Verify second hold fails with IntegrityError/ValidationError
- [ ] Verify no duplicate holds created

**Scenario 6: Backward Compatibility**
- [ ] Create EventSeat booking (Phase 1)
- [ ] Verify no SessionHold created
- [ ] Verify payment verification still works
- [ ] Verify booking fulfillment still works

---

## Production Deployment

### Pre-Production Checklist
- [ ] Production database backup taken
- [ ] DBA on standby
- [ ] Rollback plan documented (see Rollback section below)
- [ ] All team members notified
- [ ] Deployment window approved
- [ ] No active bookings in progress (if possible)

### Migration Execution (Step-by-step)

**Step 1: Grant DBA Privileges**
```bash
# This is a one-time operation
docker-compose exec db psql -U postgres -d ticketflow -c \
  "GRANT REFERENCES ON TABLE events_eventsession TO ticketflow;"

# Verify
docker-compose exec db psql -U postgres -d ticketflow -c \
  "SELECT grantee, privilege_type FROM information_schema.role_table_grants \
   WHERE table_name='events_eventsession' AND grantee='ticketflow';"
```

Expected output should include REFERENCES privilege.

**Step 2: Deploy Code**
```bash
# Pull code into production
git pull origin phase-2-session-bookings

# Install any new dependencies (if any)
pip install -r requirements.txt

# Collect static files
python manage.py collectstatic --noinput
```

**Step 3: Apply Migration 0019 (SessionSeat)**
```bash
docker-compose exec -T web python manage.py migrate bookings 0019

# Verify table created
docker-compose exec db psql -U postgres -d ticketflow -c \
  "\d bookings_sessionseat"
```

Expected output: Table with columns (id, session_id, seat_id, tier_id, status, price, created_at, updated_at)

**Step 4: Apply Migration 0020 (SessionHold)**
```bash
docker-compose exec -T web python manage.py migrate bookings 0020

# Verify table created
docker-compose exec db psql -U postgres -d ticketflow -c \
  "\d bookings_sessionhold"
```

Expected output: Table with columns (id, session_seat_id, booking_id, user_id, status, expires_at, created_at, updated_at)

**Step 5: Apply Migration 0021 (SessionBookingItem)**
```bash
docker-compose exec -T web python manage.py migrate bookings 0021

# Verify table created
docker-compose exec db psql -U postgres -d ticketflow -c \
  "\d bookings_sessionbookingitem"
```

Expected output: Table with columns (id, session_seat_id, booking_id, price, created_at, updated_at)

**Step 6: Run Tests**
```bash
docker-compose exec -T web pytest \
  bookings/tests/test_session_seat_model.py \
  bookings/tests/test_session_hold_creation.py \
  bookings/tests/test_session_booking_items.py \
  bookings/tests/test_session_booking_integration.py \
  -v --tb=short 2>&1 | tee deployment_test_results.log
```

Expected: **110+ tests PASSED**

### Post-Deployment Verification

- [ ] All web instances running without errors
- [ ] No new errors in application logs
- [ ] Monitoring dashboards showing normal metrics
- [ ] No increased error rates in APM (Datadog, New Relic, etc.)
- [ ] API endpoints responding normally

**Smoke Tests**
- [ ] POST /api/bookings/session-holds/ works (create hold)
- [ ] GET /api/bookings/{id}/ shows session_items (read booking)
- [ ] POST /api/payments/verify/ works (payment verification)

### Rollback Plan (If Needed)

**Option 1: Revert migrations (if no production data affected)**
```bash
# Reverse migrations in order
docker-compose exec -T web python manage.py migrate bookings 0018

# This will drop tables: bookings_sessionbookingitem, bookings_sessionhold, bookings_sessionseat
```

**Option 2: Revert code (keep migrations)**
```bash
git revert HEAD~5..HEAD  # Assuming 5 commits for Phase 2
docker-compose restart web

# Tables remain in database (no data loss)
# API endpoints unchanged
```

**Option 3: Full rollback (restore database backup)**
```bash
# Restore from backup
docker-compose stop db
# [Restore database backup procedure]
docker-compose start db
docker-compose exec -T web python manage.py migrate bookings 0018
```

---

## Monitoring Post-Deployment

### Metrics to Track

1. **Hold Creation**
   - Total holds created per hour
   - Average hold size (seats per booking)
   - Holds by session (most popular sessions)

2. **Hold-to-Booking Conversion**
   - Conversion rate: (confirmed bookings) / (created holds)
   - Target: > 80% (customers complete payment within 10 min)
   - Track by session, day of week, time of day

3. **Performance**
   - Hold creation latency (target: < 500ms)
   - Payment verification latency (target: < 2s)
   - Database query times (target: < 100ms for hold lookup)

4. **Errors**
   - IntegrityError on hold creation (double-booking attempts)
   - SessionHold conversion failures
   - SessionBookingItem creation failures

### Alert Thresholds

| Alert | Threshold | Action |
|-------|-----------|--------|
| Hold creation latency > 1s | 5 occurrences in 5 min | Investigate database connection pool |
| Payment verification failure | > 1% of verifications | Rollback or escalate to ops |
| Double-booking attempts | > 10% of hold creation | Indicate concurrency issue; review logs |

---

## Known Issues & Workarounds

### Issue: "permission denied for relation events_eventsession"

**Cause**: Missing REFERENCES privilege on events_eventsession table (Phase 2.1 specific)

**Resolution**: 
```sql
GRANT REFERENCES ON TABLE events_eventsession TO ticketflow;
```

**Prevention**: This is applied in Pre-Production step above.

### Issue: Hold doesn't expire automatically after 10 minutes

**Expected Behavior** (Phase 2.4): Automatic expiry job marks ACTIVE holds as EXPIRED

**Current Behavior**: Holds remain ACTIVE indefinitely until payment processed

**Workaround**: Manual monitoring job or Phase 2.4 implementation

### Issue: Booking without session seats (EventSeat only) doesn't create items

**Expected Behavior**: No SessionBookingItem created (by design for Phase 1 compat)

**Current Behavior**: convert_session_holds_to_booking_items() returns 0 (no-op)

**Workaround**: None needed; this is correct behavior for backward compatibility

---

## Documentation Updates Required

- [ ] API documentation: Add SessionHold and SessionBookingItem endpoints
- [ ] Database schema: Update ER diagram to include Phase 2 tables
- [ ] Deployment guide: Add migration steps from this checklist
- [ ] Troubleshooting: Add "Hold-related errors" section

---

## Sign-Off

| Role | Name | Date | Signature |
|------|------|------|-----------|
| Developer | [Name] | _____ | _________ |
| Code Reviewer | [Name] | _____ | _________ |
| DBA | [Name] | _____ | _________ |
| DevOps | [Name] | _____ | _________ |
| Product Manager | [Name] | _____ | _________ |

---

## Post-Deployment Follow-Up

### Day 1 (Post-deployment)
- [ ] Monitoring no errors
- [ ] Hold creation working
- [ ] Payment verification working

### Week 1
- [ ] Conversion rate > 80%
- [ ] No major performance issues
- [ ] Ticket fulfillment working
- [ ] Email notifications sent

### Week 2
- [ ] Gather feedback from support team
- [ ] Analyze hold-to-booking metrics
- [ ] Plan Phase 2.4 (expiry job, notifications)

---

## Contact & Escalation

**Deployment Lead**: [Name] - [Email] - [Phone]  
**On-Call DevOps**: [Name] - [Email] - [Phone]  
**On-Call DBA**: [Name] - [Email] - [Phone]  
**Escalation**: #ticketflow-ops in Slack

---

**Approved for Deployment**: _______________ (Signature)  
**Deployment Date**: _______________ (Date)  
**Deployment Time**: _______________ (Time)  
**Deployment Duration**: _______________ (Estimated)  
