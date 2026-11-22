# TicketFlow Integration Testing Guide

**Objective**: Verify frontend-to-backend API integration and end-to-end workflows
**Scope**: Phase 5 frontend components with Phase 1-4 backend services
**Prerequisites**: PostgreSQL running, backend server on http://localhost:8000, frontend on http://localhost:5173

---

## Setup for Integration Testing

### 1. Backend Setup

```bash
cd backend

# Create test database
createdb ticketflow_test

# Apply migrations
python manage.py migrate --database=test

# Create test user (admin)
python manage.py shell
>>> from django.contrib.auth import get_user_model
>>> User = get_user_model()
>>> User.objects.create_superuser(
...     username='admin', 
...     email='admin@test.com', 
...     password='testpass123',
...     role='admin'
... )

# Create test organizer
>>> User.objects.create_user(
...     username='organizer1',
...     email='organizer@test.com',
...     password='testpass123',
...     role='organizer'
... )

# Start backend server
python manage.py runserver 0.0.0.0:8000
```

### 2. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Create .env.test
cat > .env.test << 'EOF'
VITE_API_URL=http://localhost:8000
VITE_API_TIMEOUT=30000
VITE_JWT_STORAGE_KEY=ticketflow_jwt_test
VITE_REFRESH_TOKEN_STORAGE_KEY=ticketflow_refresh_test
EOF

# Start dev server
npm run dev -- --mode test
# Browser opens at http://localhost:5173
```

---

## Integration Test Cases

### Section 1: Authentication Flow

#### Test 1.1: Admin Login

**Steps**:
1. Navigate to http://localhost:5173/login
2. Enter credentials:
   - Email: admin@test.com
   - Password: testpass123
3. Click "Sign In"

**Expected**:
- ✓ Redirects to admin dashboard (/admin)
- ✓ JWT token stored in localStorage
- ✓ User info displayed in sidebar/header
- ✓ No console errors

**Verification**:
```javascript
// In browser console
localStorage.getItem('ticketflow_jwt')  // Should have token
localStorage.getItem('ticketflow_user')  // Should have user info
```

#### Test 1.2: JWT Token Refresh

**Steps**:
1. Login as admin
2. Open browser DevTools (F12)
3. Go to Application → Local Storage
4. Note current JWT token
5. Wait 24 hours (or modify token expiry for testing)
6. Make API call

**Expected**:
- ✓ Automatic token refresh occurs
- ✓ New token stored in localStorage
- ✓ API call succeeds
- ✓ User remains logged in

**Verification**:
```bash
# In backend shell
curl -X GET http://localhost:8000/api/admin/stats/ \
  -H "Authorization: Bearer <old-token>"
# Should trigger refresh and return data
```

#### Test 1.3: Logout

**Steps**:
1. Login as admin
2. Click logout button
3. Verify redirected to login page

**Expected**:
- ✓ localStorage cleared
- ✓ Redirects to /login
- ✓ Cannot access protected routes without re-login

---

### Section 2: Admin Dashboard Integration

#### Test 2.1: Admin Dashboard Stats Endpoint

**Steps**:
1. Login as admin
2. Navigate to Admin Dashboard (/admin)
3. Wait for stats to load

**Expected**:
- ✓ Dashboard loads without errors
- ✓ Stats cards display (users, events, revenue, etc.)
- ✓ Real-time refresh works (every 30 seconds)
- ✓ No 401/403 errors in console

**Verification**:
```bash
# In backend logs
# Should see GET request to /api/admin/stats/
# Should return 200 with stats data

tail -f /var/log/django.log | grep "admin/stats"
```

**Code Check**:
```typescript
// frontend/src/pages/admin/AdminDashboardEnhanced.tsx
// Should make API call like:
const response = await axios.get('/api/admin/stats/');
// And display data in stats cards
```

#### Test 2.2: Admin Refund Management

**Steps**:
1. Login as admin
2. Go to Admin Dashboard → Refunds tab
3. Click "Approve" on a pending refund
4. Enter approval reason
5. Click "Submit"

**Expected**:
- ✓ Refund status updates to "Approved"
- ✓ Reason saved in backend
- ✓ Audit log entry created
- ✓ Success notification shown
- ✓ No errors in console

**Verification**:
```bash
# Backend verification
python manage.py shell
>>> from bookings.models import Refund
>>> refund = Refund.objects.latest('id')
>>> refund.status  # Should be 'approved'
>>> refund.approval_reason  # Should be your reason
```

#### Test 2.3: Admin Audit Log

**Steps**:
1. Login as admin
2. Go to Admin Dashboard → Audit Log tab
3. Scroll through audit log
4. Verify entries include recent actions

**Expected**:
- ✓ Audit log loads and displays entries
- ✓ Shows actor, action, timestamp, details
- ✓ Pagination works
- ✓ Filter by action/user works

**Verification**:
```bash
# Backend verification
curl -X GET "http://localhost:8000/api/admin/audit-logs/?action=refund_approved" \
  -H "Authorization: Bearer <token>"
# Should return filtered audit logs
```

#### Test 2.4: Admin Event Analytics

**Steps**:
1. Login as admin
2. Go to Admin Dashboard → Event Analytics tab
3. Verify bar chart displays revenue by event

**Expected**:
- ✓ Chart renders with event data
- ✓ Hover tooltips show event details
- ✓ Chart is responsive
- ✓ Table below shows per-event breakdown

**Verification**:
```bash
# Backend endpoint
curl -X GET http://localhost:8000/api/admin/event-analytics/ \
  -H "Authorization: Bearer <token>"
# Should return event data like:
# {
#   "events": [
#     {"event_id": 1, "name": "Concert", "revenue": 5000.00, "attendees": 250},
#     ...
#   ]
# }
```

---

### Section 3: Organizer Dashboard Integration

#### Test 3.1: Organizer Event List

**Steps**:
1. Login as organizer
2. Navigate to Organizer Dashboard (/organizer)
3. Verify list of organizer's events

**Expected**:
- ✓ Dashboard loads
- ✓ Event list displays (name, date, attendees, revenue)
- ✓ Event selector dropdown works
- ✓ No 401/403 errors

**Verification**:
```bash
# Backend endpoint
curl -X GET http://localhost:8000/api/organizer/events/ \
  -H "Authorization: Bearer <organizer-token>"
# Should return only organizer's events
```

#### Test 3.2: Organizer Attendee List

**Steps**:
1. Login as organizer
2. Go to Organizer Dashboard → Attendees tab
3. Select an event
4. Verify attendee list loads

**Expected**:
- ✓ Attendee list displays (name, email, ticket status, check-in time)
- ✓ Search/filter works
- ✓ "Export to CSV" button works
- ✓ Check-in indicator shows correct status

**Verification**:
```bash
# Backend endpoint
curl -X GET "http://localhost:8000/api/organizer/events/1/attendees/" \
  -H "Authorization: Bearer <organizer-token>"
# Should return attendees for event 1

# CSV export
curl -X GET "http://localhost:8000/api/organizer/events/1/attendees/?format=csv" \
  -H "Authorization: Bearer <organizer-token>" > attendees.csv
```

#### Test 3.3: Organizer Sales Analytics

**Steps**:
1. Login as organizer
2. Go to Organizer Dashboard → Sales tab
3. Verify line chart shows revenue over time
4. Verify revenue by ticket tier

**Expected**:
- ✓ Revenue chart displays correctly
- ✓ Time series data aggregates properly
- ✓ Ticket tier breakdown shows in table
- ✓ Refund impact calculated correctly

**Verification**:
```bash
# Backend endpoint
curl -X GET "http://localhost:8000/api/organizer/events/1/sales-analytics/" \
  -H "Authorization: Bearer <organizer-token>"
# Should return sales data like:
# {
#   "total_revenue": 10000.00,
#   "refund_count": 2,
#   "refund_amount": 200.00,
#   "ticket_tiers": [
#     {"tier": "VIP", "count": 50, "revenue": 7500.00}
#   ],
#   "daily_revenue": [
#     {"date": "2026-11-22", "amount": 500.00}
#   ]
# }
```

#### Test 3.4: Organizer Staff Performance

**Steps**:
1. Login as organizer
2. Go to Organizer Dashboard → Staff Performance tab
3. Verify staff member metrics displayed

**Expected**:
- ✓ Staff list displays (name, role, tickets scanned, accuracy)
- ✓ Duplicate scan count shown
- ✓ Performance metrics accurate

**Verification**:
```bash
# Backend endpoint
curl -X GET "http://localhost:8000/api/organizer/events/1/staff-performance/" \
  -H "Authorization: Bearer <organizer-token>"
# Should return staff metrics
```

#### Test 3.5: Organizer Duplicate Detection

**Steps**:
1. Login as organizer
2. Go to Organizer Dashboard → Duplicates tab
3. Verify duplicate scan attempts listed

**Expected**:
- ✓ Duplicate scans listed (timestamp, scanner, ticket, attempt count)
- ✓ Can click to view full scan history
- ✓ Duplicate count matches backend

**Verification**:
```bash
# Backend endpoint
curl -X GET "http://localhost:8000/api/organizer/events/1/duplicate-scans/" \
  -H "Authorization: Bearer <organizer-token>"
# Should return duplicate scan attempts
```

---

### Section 4: API Response Validation

#### Test 4.1: HTTP Status Codes

**Steps**:
1. Test various API endpoints with different auth states

**Expected Responses**:

| Endpoint | No Auth | Invalid Token | Valid Token | Wrong Role |
|----------|---------|---------------|-----------|-----------| 
| /api/admin/stats/ | 401 | 401 | 200 | 403 |
| /api/organizer/events/ | 401 | 401 | 200 | 403 |
| /api/admin/refunds/ | 401 | 401 | 200 | 403 |
| /api/events/ | 401 | 401 | 200 | 200 |

**Verification**:
```bash
# No auth
curl -I http://localhost:8000/api/admin/stats/
# HTTP/1.1 401 Unauthorized

# Invalid token
curl -I -H "Authorization: Bearer invalid" http://localhost:8000/api/admin/stats/
# HTTP/1.1 401 Unauthorized

# Valid token, wrong role (organizer accessing admin)
curl -I -H "Authorization: Bearer <organizer-token>" http://localhost:8000/api/admin/stats/
# HTTP/1.1 403 Forbidden
```

#### Test 4.2: Response Format Validation

**Steps**:
1. Make API call
2. Validate response structure

**Expected**:
```json
{
  "success": true,
  "data": { /* endpoint-specific data */ },
  "timestamp": "2026-11-22T12:00:00Z",
  "request_id": "uuid"
}
```

**Verification**:
```bash
# Validate response structure
curl -X GET http://localhost:8000/api/admin/stats/ \
  -H "Authorization: Bearer <token>" | jq '.'

# Should have all expected fields
```

#### Test 4.3: Pagination

**Steps**:
1. Request paginated endpoint
2. Verify page/limit parameters work

**Expected**:
```json
{
  "count": 100,
  "next": "http://localhost:8000/api/admin/audit-logs/?page=2",
  "previous": null,
  "results": [/* data */]
}
```

**Verification**:
```bash
# Default page 1
curl "http://localhost:8000/api/admin/audit-logs/?page=1&page_size=10" \
  -H "Authorization: Bearer <token>" | jq '.count, .next, .results | length'

# Should show pagination metadata
```

---

### Section 5: Error Handling

#### Test 5.1: 404 Errors

**Steps**:
1. Request non-existent resource

**Expected**:
```json
{
  "detail": "Not found."
}
```

**Verification**:
```bash
curl http://localhost:8000/api/admin/events/99999/ \
  -H "Authorization: Bearer <token>"
# HTTP/1.1 404 Not Found
```

#### Test 5.2: 400 Bad Request

**Steps**:
1. Send invalid request data

**Expected**:
```json
{
  "field_name": ["Error message"]
}
```

**Verification**:
```bash
# Missing required field
curl -X POST http://localhost:8000/api/admin/refunds/1/approve/ \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{}' 
# HTTP/1.1 400 Bad Request
```

#### Test 5.3: Frontend Error Handling

**Steps**:
1. With DevTools open, disconnect internet
2. Reload dashboard
3. Verify error message shown
4. Reconnect internet
5. Verify retry works

**Expected**:
- ✓ Error message displayed gracefully
- ✓ No white screen of death
- ✓ Retry button available
- ✓ Dashboard recovers on reconnect

---

### Section 6: Real-Time Features

#### Test 6.1: Auto-Refresh Stats

**Steps**:
1. Login as admin
2. Open Admin Dashboard → Stats tab
3. Wait 30 seconds
4. Verify stats refresh automatically

**Expected**:
- ✓ Stats update without page reload
- ✓ Spinner/loading indicator shows during refresh
- ✓ Smooth transition

**Code Verification**:
```typescript
// Should have interval-based refresh
useEffect(() => {
  const interval = setInterval(() => {
    fetchStats();
  }, 30000); // 30 seconds
  return () => clearInterval(interval);
}, []);
```

#### Test 6.2: Chart Interactivity

**Steps**:
1. Login as admin
2. Go to Event Analytics tab
3. Hover over chart bars
4. Click chart elements

**Expected**:
- ✓ Tooltips show on hover
- ✓ Smooth hover animations
- ✓ Responsive to mouse events
- ✓ No console errors

---

### Section 7: Performance Testing

#### Test 7.1: API Response Time

**Steps**:
```bash
# Measure response time
time curl -X GET http://localhost:8000/api/admin/stats/ \
  -H "Authorization: Bearer <token>"
```

**Expected**:
- ✓ Response time < 500ms
- ✓ Even with 10,000 events in database

**Measurement**:
```bash
# Average of 10 requests
for i in {1..10}; do 
  curl -s -o /dev/null -w "%{time_total}\n" \
    http://localhost:8000/api/admin/stats/ \
    -H "Authorization: Bearer <token>"
done | awk '{sum+=$1} END {print "Average:", sum/NR}'
```

#### Test 7.2: Frontend Bundle Size

**Steps**:
```bash
npm run build
du -h dist/
```

**Expected**:
- ✓ Total bundle < 500KB (gzipped)
- ✓ React component < 100KB each
- ✓ Chart library < 50KB

#### Test 7.3: Database Query Performance

**Steps**:
```bash
# Backend shell
python manage.py shell
>>> from django.test.utils import CaptureQueriesContext
>>> from django.db import connection
>>> with CaptureQueriesContext(connection) as ctx:
...     # Run dashboard query
...     from bookings.admin_dashboard import AdminDashboardStatsView
>>> len(ctx.captured_queries)  # Should be < 10
```

**Expected**:
- ✓ < 10 database queries per endpoint
- ✓ No N+1 queries
- ✓ Proper use of select_related/prefetch_related

---

### Section 8: Browser Compatibility

#### Test 8.1: Chrome/Chromium

**Steps**:
1. Open http://localhost:5173 in Chrome
2. Test all dashboards

**Expected**:
- ✓ All features work
- ✓ No console errors/warnings

#### Test 8.2: Firefox

**Steps**:
1. Open http://localhost:5173 in Firefox
2. Test all dashboards

**Expected**:
- ✓ All features work
- ✓ No console errors

#### Test 8.3: Safari

**Steps**:
1. Open http://localhost:5173 in Safari
2. Test all dashboards

**Expected**:
- ✓ All features work
- ✓ Charts render correctly
- ✓ CSS styling consistent

#### Test 8.4: Mobile (Responsive)

**Steps**:
1. Open DevTools (F12)
2. Click device toggle (mobile icon)
3. Test iPhone/Android layouts

**Expected**:
- ✓ Dashboard responsive on mobile
- ✓ Tables convert to cards
- ✓ Touch interactions work
- ✓ No horizontal scroll

---

### Section 9: Security Testing

#### Test 9.1: CSRF Protection

**Steps**:
```bash
# Try POST without CSRF token
curl -X POST http://localhost:8000/api/admin/refunds/1/approve/ \
  -H "Authorization: Bearer <token>" \
  -d '{}'
```

**Expected**:
- ✓ Request rejected with 403 (if CSRF required)
- ✓ Or CSRF token automatically included by frontend

#### Test 9.2: XSS Prevention

**Steps**:
1. Try to input malicious script in refund reason

**Input**: `<script>alert('xss')</script>`

**Expected**:
- ✓ Script escaped/sanitized
- ✓ No alert shown
- ✓ Stored safely in database

**Verification**:
```bash
# Backend verification
curl -X GET http://localhost:8000/api/admin/refunds/ \
  -H "Authorization: Bearer <token>" | jq '.results[0].reason'
# Should show escaped HTML
```

#### Test 9.3: JWT Token Security

**Steps**:
1. Inspect JWT token in localStorage

**Expected**:
- ✓ Token is JWT format (3 parts separated by dots)
- ✓ Token contains user ID and role
- ✓ Token expires in reasonable time
- ✓ Token httpOnly if possible (backend check)

**Verification**:
```javascript
// In browser console
const token = localStorage.getItem('ticketflow_jwt');
const payload = JSON.parse(atob(token.split('.')[1]));
console.log(payload);  // Should show exp, user_id, role
```

---

## Test Execution Checklist

- [ ] Section 1: Authentication (3 tests)
- [ ] Section 2: Admin Dashboard (4 tests)
- [ ] Section 3: Organizer Dashboard (5 tests)
- [ ] Section 4: API Response Validation (3 tests)
- [ ] Section 5: Error Handling (3 tests)
- [ ] Section 6: Real-Time Features (2 tests)
- [ ] Section 7: Performance (3 tests)
- [ ] Section 8: Browser Compatibility (4 tests)
- [ ] Section 9: Security (3 tests)

**Total**: 30 integration tests

---

## Logging & Debugging

### View API Requests

```javascript
// Add to frontend API interceptor
axios.interceptors.request.use(config => {
  console.log('API Request:', config.method.toUpperCase(), config.url);
  return config;
});

axios.interceptors.response.use(
  response => {
    console.log('API Response:', response.status, response.data);
    return response;
  },
  error => {
    console.error('API Error:', error.response?.status, error.response?.data);
    throw error;
  }
);
```

### View Backend Requests

```bash
# Terminal 1: Watch Django logs
python manage.py runserver --verbosity 2

# Terminal 2: Watch database queries
python manage.py shell
>>> from django.db import connection
>>> from django.test.utils import CaptureQueriesContext
>>> from django.db import connection
# Then run operations and inspect connection.queries
```

### Browser DevTools

1. **Console** (F12 → Console): Check for errors
2. **Network** (F12 → Network): Check API calls and response times
3. **Application** (F12 → Application): Check localStorage, cookies
4. **Performance** (F12 → Performance): Profile slow operations

---

## Post-Testing Report

**Date**: _______________
**Tester**: _______________

| Test Section | Status | Notes |
|-------------|--------|-------|
| Authentication | ✓/✗ | |
| Admin Dashboard | ✓/✗ | |
| Organizer Dashboard | ✓/✗ | |
| API Responses | ✓/✗ | |
| Error Handling | ✓/✗ | |
| Real-Time Features | ✓/✗ | |
| Performance | ✓/✗ | |
| Browser Compatibility | ✓/✗ | |
| Security | ✓/✗ | |

**Issues Found**: 
- [ ] None
- [ ] Minor (can proceed)
- [ ] Major (fix before deploy)
- [ ] Critical (halt deployment)

**Sign-Off**: ✓ Ready for Production / ✗ Needs Fixes
