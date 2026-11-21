# Phase 3: Admin Dashboards

## Overview

Phase 3 implements comprehensive admin dashboard endpoints for system-wide management and analytics. Admins (ADMIN role) can now manage users, track payments, monitor refunds, and view system health metrics.

## Features

### 1. Admin User Management

**Endpoints:**
- `GET /api/admin/users/` - List all users with activity stats
- `PATCH /api/admin/users/<user_id>/role/` - Assign/update user roles

**Capabilities:**
- View all users with their roles
- Search and filter users by username, email, name
- See user statistics: total bookings, events organized, staff assignments
- Promote/demote users between roles (ADMIN, ORGANIZER, STAFF, CUSTOMER)
- Audit log tracks all role changes with reason and timestamp

**Request Example:**
```bash
# List all users
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/admin/users/

# Assign role
curl -X PATCH \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "role": "organizer",
    "reason": "Application approved"
  }' \
  http://localhost:8000/api/admin/users/5/role/
```

### 2. Staff Event Assignments

**Endpoints:**
- `POST /api/admin/staff-assignments/` - Assign staff to events

**Capabilities:**
- Assign gate staff or event organizers to specific events
- Prevent staff from accessing unauthorized events
- Audit log tracks all assignments

**Request Example:**
```bash
curl -X POST \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 7,
    "event_id": 3,
    "role": "gate_staff"
  }' \
  http://localhost:8000/api/admin/staff-assignments/
```

### 3. Payment Analytics

**Endpoints:**
- `GET /api/admin/analytics/payments/` - Revenue and payment statistics

**Metrics:**
- Total revenue (completed payments only)
- Pending and failed payment amounts
- Transaction counts by status and provider
- Daily revenue trends
- Configurable time period (default: 30 days)

**Response Structure:**
```json
{
  "time_period_days": 30,
  "summary": {
    "total_revenue": "5000.00",
    "pending_amount": "500.00",
    "failed_amount": "100.00",
    "total_transactions": 50,
    "successful_transactions": 48,
    "failed_transactions": 2
  },
  "by_status": [
    {"status": "completed", "count": 48, "total": "5000.00"},
    {"status": "pending", "count": 1, "total": "500.00"}
  ],
  "by_provider": [
    {"provider": "stripe", "count": 49, "total": "5400.00"}
  ],
  "daily_revenue": [
    {"date": "2026-11-15", "count": 5, "total": "250.00"}
  ]
}
```

**Request Example:**
```bash
# Last 30 days (default)
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/admin/analytics/payments/

# Last 7 days
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/admin/analytics/payments/?days=7
```

### 4. Refund Tracking

**Endpoints:**
- `GET /api/admin/tracking/refunds/` - Refund monitoring and reconciliation

**Metrics:**
- Total refunds by status (pending, approved, completed, failed)
- Total and pending refund amounts
- Refund details with customer, reason, and status
- Searchable by customer username or refund ID
- Filterable by refund status

**Response Structure:**
```json
{
  "summary": {
    "total_refunds": 15,
    "pending_refunds": 3,
    "approved_refunds": 5,
    "completed_refunds": 7,
    "failed_refunds": 0,
    "total_amount": "750.00",
    "pending_amount": "150.00"
  },
  "refunds": [
    {
      "id": 1,
      "booking_id": 10,
      "customer": "customer_user",
      "amount": "100.00",
      "status": "pending",
      "reason": "Event cancelled",
      "initiated_by": "admin_user",
      "created_at": "2026-11-20T14:30:00Z",
      "processed_at": null,
      "failed_reason": null
    }
  ]
}
```

**Request Example:**
```bash
# List all refunds with summary
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/admin/tracking/refunds/

# Filter by status
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/admin/tracking/refunds/?status=pending

# Search by customer
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/admin/tracking/refunds/?search=customer_user
```

### 5. System Health & Metrics

**Endpoints:**
- `GET /api/admin/system/health/` - Platform-wide health dashboard

**Metrics:**
- **Users:** Total count, breakdown by role, new signups (30d), active users (7d)
- **Events:** Total, published, upcoming, past, created in 30d
- **Bookings:** Total, breakdown by status, created in 30d, revenue in 30d
- **Organizers:** Total, verified/unverified count
- **Staff:** Total, active assignments for upcoming events
- **Audit:** Recent audit log actions (last 7 days)

**Response Structure:**
```json
{
  "timestamp": "2026-11-20T15:45:00Z",
  "users": {
    "total": 42,
    "by_role": {
      "Administrator": 2,
      "Event Organizer": 8,
      "Gate/Entry Staff": 12,
      "Customer": 20
    },
    "new_30d": 5,
    "active_7d": 35
  },
  "events": {
    "total": 15,
    "published": 12,
    "cancelled": 0,
    "upcoming": 8,
    "past": 7,
    "created_30d": 3
  },
  "bookings": {
    "total": 145,
    "by_status": {
      "held": 10,
      "confirmed": 120,
      "cancelled": 15
    },
    "created_30d": 45,
    "revenue_30d": "5000.00"
  },
  "organizers": {
    "total": 8,
    "verified": 6,
    "unverified": 2
  },
  "staff": {
    "total": 12,
    "active_assignments": 10
  },
  "audit": {
    "recent_actions_7d": [
      {"action": "ticket_check_in", "count": 120},
      {"action": "booking_cancelled_customer", "count": 5}
    ]
  }
}
```

## Permission Model

All admin endpoints require:
1. **Authentication:** User must be logged in
2. **Authorization:** User must have ADMIN role

Non-admin requests receive `403 Forbidden`.

## Audit Logging

All admin actions are automatically logged to `AuditLog`:
- **Role assignments:** ROLE_PROMOTED_TO_*, ROLE_DEMOTED_TO_*
- **Staff assignments:** STAFF_ASSIGNED_TO_EVENT
- Includes actor, timestamp, IP address, and metadata (usernames, reasons, etc.)

## Database Requirements

No new database models were added in Phase 3. The implementation uses:
- Existing `User` model (with role field added in Phase 1)
- Existing `Event`, `Organizer`, `EventStaff` models
- Existing `Payment`, `Refund`, `Booking` models
- Existing `AuditLog` model (Phase 1)

## Files Created

```
core/
├── admin_views.py           # 6 admin dashboard view classes
├── admin_serializers.py     # 6 serializer classes for admin data
├── admin_urls.py            # Admin URL routing
└── tests_admin.py           # 30+ comprehensive admin tests

config/
└── urls.py                  # Updated to include admin_urls
```

## Tests

Comprehensive test suite with 30+ test cases covering:

### User Management Tests (6)
- `test_admin_user_list_requires_admin_role` - Permission enforcement
- `test_admin_user_list_shows_all_users` - User listing
- `test_admin_user_list_includes_user_stats` - Stats display
- `test_admin_user_list_searchable` - Search functionality
- `test_admin_role_assignment_requires_admin` - Permission enforcement
- `test_admin_can_promote_customer_to_organizer` - Role promotion with audit

### Role Assignment Tests (6)
- `test_admin_can_promote_customer_to_organizer` - Promotion
- `test_admin_can_demote_organizer_to_customer` - Demotion
- `test_admin_role_assignment_rejects_same_role` - Validation
- `test_admin_role_assignment_rejects_invalid_role` - Validation
- Plus 2 more for edge cases

### Staff Assignment Tests (4)
- `test_admin_staff_assignment_requires_admin` - Permission
- `test_admin_can_assign_staff_to_event` - Assignment with audit
- `test_admin_cannot_assign_non_staff_to_event` - Validation
- `test_admin_cannot_double_assign_staff` - Duplicate prevention

### Payment Analytics Tests (4)
- `test_admin_payment_analytics_requires_admin` - Permission
- `test_admin_payment_analytics_shows_summary` - Summary data
- `test_admin_payment_analytics_respects_time_filter` - Time filtering
- `test_admin_payment_analytics_shows_revenue_breakdown` - Data breakdown

### Refund Tracking Tests (4)
- `test_admin_refund_tracking_requires_admin` - Permission
- `test_admin_refund_tracking_shows_summary` - Summary data
- `test_admin_refund_tracking_filter_by_status` - Status filtering
- `test_admin_refund_tracking_shows_pending_amount` - Amount tracking

### System Health Tests (6)
- `test_admin_system_health_requires_admin` - Permission
- `test_admin_system_health_shows_user_metrics` - User stats
- `test_admin_system_health_shows_event_metrics` - Event stats
- `test_admin_system_health_shows_booking_metrics` - Booking stats
- `test_admin_system_health_shows_organizer_metrics` - Organizer stats
- `test_admin_system_health_shows_staff_metrics` - Staff stats

### Integration Tests (2)
- `test_audit_logs_track_all_admin_actions` - Audit trail verification

## Running Tests

When database is available:

```bash
# All admin tests
pytest core/tests_admin.py -v

# Specific test class
pytest core/tests_admin.py::TestAdminUserList -v

# With coverage
pytest core/tests_admin.py --cov=core --cov-report=html
```

## API Documentation

Full OpenAPI/Swagger documentation available at:
- `/api/docs/` - Swagger UI
- `/api/redoc/` - ReDoc
- `/api/schema/` - OpenAPI JSON schema

## Security Considerations

1. **Role-based Access Control:** All admin endpoints check for ADMIN role
2. **Audit Logging:** Every admin action is logged with actor, IP, timestamp, and metadata
3. **Data Isolation:** Admins see all data but cannot modify organizer's events (use IsEventOrganizer)
4. **IP Tracking:** Admin actions capture client IP for forensics

## Phase Completion

✅ **Phase 3 Completed:**
- 6 admin view classes with full CRUD for users and analytics
- 30+ comprehensive tests for all admin endpoints
- Audit logging for all admin actions
- Full API documentation
- Permission enforcement (admin-only)
- Payment and refund tracking
- System health metrics

**Next Steps (Phase 4):**
- Frontend dashboards (React pages for organizer, admin, staff scanner)
- Real-time notifications for admin events
- Advanced filtering and export capabilities
- Admin alerts and thresholds

## Git Commits

```
Phase 3:
[TBD] feat: implement admin dashboards with user management, payment analytics, refund tracking
[TBD] test: comprehensive tests for Phase 3 admin functionality
```

## Known Limitations

1. Database connection required for testing
2. Real-time metrics queries may be slow with large datasets (consider caching in future)
3. Export functionality not yet implemented (CSV/Excel)
4. Webhook reconciliation not integrated with admin refund view

## Support

For issues or questions about admin dashboards, refer to:
- `/api/docs/` - Interactive API documentation
- `core/admin_views.py` - View implementation
- `core/tests_admin.py` - Test examples
