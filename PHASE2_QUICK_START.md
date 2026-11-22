# Phase 2 Quick Start Guide

## Run Tests

```bash
pytest tests/test_phase2_applications_and_staff.py -v
```

## Apply for Organizer (Customer)

```bash
curl -X POST http://localhost:8000/api/organizer/apply/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "organization_name": "My Event Company",
    "phone": "555-1234",
    "description": "We organize amazing events"
  }'
```

## List Applications (Admin)

```bash
curl http://localhost:8000/api/admin/organizer-applications/ \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

Filter by status:
```bash
curl "http://localhost:8000/api/admin/organizer-applications/?status=pending" \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

## Approve Application (Admin)

```bash
curl -X POST http://localhost:8000/api/admin/organizer-applications/42/approve/ \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"review_note": "Approved!"}'
```

## Reject Application (Admin)

```bash
curl -X POST http://localhost:8000/api/admin/organizer-applications/42/reject/ \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"review_note": "Need more experience"}'
```

## Invite Staff to Event (Organizer)

```bash
curl -X POST http://localhost:8000/api/events/5/staff/invite/ \
  -H "Authorization: Bearer $ORGANIZER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "gate@example.com",
    "role": "gate_staff"
  }'
```

**Response includes token (shown once):**
```json
{
  "id": 101,
  "email": "gate@example.com",
  "status": "invited",
  "invite_token": "a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6",
  "_note": "Save the invite_token; it will not be shown again..."
}
```

**Save the token and share with staff member**

## Accept Staff Invite

```bash
curl -X POST http://localhost:8000/api/staff/accept-invite/ \
  -H "Authorization: Bearer $STAFF_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"token": "a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6"}'
```

## List Staff for Event (Organizer)

```bash
curl http://localhost:8000/api/events/5/staff/ \
  -H "Authorization: Bearer $ORGANIZER_TOKEN"
```

Filter by status:
```bash
curl "http://localhost:8000/api/events/5/staff/?status=active" \
  -H "Authorization: Bearer $ORGANIZER_TOKEN"
```

## Revoke Staff Access (Organizer)

```bash
curl -X POST http://localhost:8000/api/events/5/staff/101/revoke/ \
  -H "Authorization: Bearer $ORGANIZER_TOKEN"
```

---

## Permission Checks

| Endpoint | Role | Allowed |
|----------|------|---------|
| `POST /api/organizer/apply/` | CUSTOMER | ✅ Yes |
| `POST /api/organizer/apply/` | ORGANIZER | ❌ No |
| `GET /api/admin/organizer-applications/` | ADMIN | ✅ Yes |
| `GET /api/admin/organizer-applications/` | ORGANIZER | ❌ No |
| `POST /api/admin/organizer-applications/<id>/approve/` | ADMIN | ✅ Yes |
| `POST /api/admin/organizer-applications/<id>/approve/` | CUSTOMER | ❌ No |
| `POST /api/events/<id>/staff/invite/` | ORGANIZER (owns event) | ✅ Yes |
| `POST /api/events/<id>/staff/invite/` | CUSTOMER | ❌ No |
| `POST /api/staff/accept-invite/` | Any (with token) | ✅ Yes |
| `POST /api/staff/accept-invite/` | ORGANIZER (role check) | ❌ No |
| `GET /api/events/<id>/staff/` | ORGANIZER (owns event) | ✅ Yes |
| `GET /api/events/<id>/staff/` | CUSTOMER | ❌ No |
| `POST /api/events/<id>/staff/<id>/revoke/` | ORGANIZER (owns event) | ✅ Yes |
| `POST /api/events/<id>/staff/<id>/revoke/` | CUSTOMER | ❌ No |

---

## Error Responses

### Duplicate Application
```json
{
  "detail": "You already have a pending application."
}
```

### Duplicate Staff Invite
```json
{
  "detail": "This email already has an invited invitation for this event."
}
```

### Invalid or Expired Token
```json
{
  "token": ["Invalid or expired invite token."]
}
```

### Email Mismatch
```json
{
  "email": ["This invite was not sent to your email address."]
}
```

### Permission Denied
```json
{
  "detail": "You do not have permission to access this event."
}
```

### Not Found
```json
{
  "detail": "Event not found."
}
```

---

## Common Workflows

### Complete Organizer Application Flow

1. **Customer submits application:**
   ```bash
   POST /api/organizer/apply/
   ```

2. **Admin views pending applications:**
   ```bash
   GET /api/admin/organizer-applications/?status=pending
   ```

3. **Admin approves:**
   ```bash
   POST /api/admin/organizer-applications/42/approve/
   ```

4. **Customer now has ORGANIZER role and can:**
   - Create events
   - Invite staff
   - Manage staff

### Complete Staff Invite Flow

1. **Organizer sends invite:**
   ```bash
   POST /api/events/5/staff/invite/
   → Response includes token
   ```

2. **Organizer shares token with staff member** (via email, Slack, etc.)

3. **Staff member accepts invite:**
   ```bash
   POST /api/staff/accept-invite/
   ```

4. **Staff member now has STAFF role and can:**
   - Check in tickets for that event
   - Access staff-only endpoints

5. **Organizer can revoke access anytime:**
   ```bash
   POST /api/events/5/staff/101/revoke/
   ```

---

## Token Security

- **Generation:** 32-character hex (`secrets.token_hex(16)`)
- **Storage:** SHA-256 hash only
- **Display:** Once in creation response
- **Expiration:** 48 hours
- **Verification:** Hashed on acceptance, cleared after

**Never log or expose the raw token after creation.**

---

## Audit Trail

All actions logged to `AuditLog`:

| Action | User | Target |
|--------|------|--------|
| Application submitted | Customer | OrganizerApplication |
| Application approved | Admin | OrganizerApplication |
| Application rejected | Admin | OrganizerApplication |
| Staff invited | Organizer | EventStaff |
| Staff accepted | Staff member | EventStaff |
| Staff revoked | Organizer | EventStaff |

Query logs:
```python
from core.models import AuditLog

# View all application approvals
AuditLog.objects.filter(
    action=AuditLog.Action.APPLICATION_APPROVED
).order_by('-timestamp')

# View all staff invitations
AuditLog.objects.filter(
    action=AuditLog.Action.STAFF_INVITED
).order_by('-timestamp')
```

---

## Troubleshooting

### "Permission Denied" on application approval

- Ensure you're using ADMIN token
- Verify user has `role=ADMIN`

### "Invalid or expired invite token"

- Token expires after 48 hours
- Ensure token is copied exactly (case-sensitive)
- Regenerate token if needed (request new invite)

### "Email mismatch"

- Accept invite from the email it was sent to
- Cannot transfer invites between emails

### "Staff member not assigned to event"

- Invite may have expired (48h window)
- Invite may have been revoked
- Create new invite

---

## Test Execution

Run all Phase 2 tests:
```bash
pytest tests/test_phase2_applications_and_staff.py -v
```

Run specific test class:
```bash
pytest tests/test_phase2_applications_and_staff.py::TestOrganizerApplicationCreate -v
```

Run specific test:
```bash
pytest tests/test_phase2_applications_and_staff.py::TestOrganizerApplicationCreate::test_customer_can_apply -v
```

Generate coverage report:
```bash
pytest tests/test_phase2_applications_and_staff.py --cov=events --cov=core --cov-report=html
```

---

## Documentation

- **Implementation Guide:** `PHASE2_IMPLEMENTATION.md`
- **Summary:** `PHASE2_SUMMARY.md`
- **This File:** `PHASE2_QUICK_START.md`
- **Deliverables:** `PHASE2_DELIVERABLES.txt`

---

## Ready for Next Phase?

Phase 3 will implement **Hardened Ticket Scanning**:
- JWT-signed ticket tokens (vs current raw UUID)
- Atomic duplicate detection
- Concurrency-safe check-in
- ScanLog audit trail
- Manual lookup fallback

Expected implementation: 1 session
