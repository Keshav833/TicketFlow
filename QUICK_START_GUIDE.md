# TicketFlow Quick Start Guide

**For**: Developers, DevOps, QA teams
**Last Updated**: 2026-11-22
**Status**: Production Ready (All 5 Phases Complete)

---

## 30-Second Overview

TicketFlow is a **production-ready event ticketing platform** with:
- ✅ Role-based access control (ADMIN, ORGANIZER, STAFF, CUSTOMER)
- ✅ Hardened ticket scanning with HMAC-SHA256 token signing
- ✅ Admin & Organizer dashboards with real-time analytics
- ✅ React frontend with TypeScript, Recharts, Tailwind CSS
- ✅ 155+ tests, 10,000+ LOC backend, 1,000+ LOC frontend
- ✅ 30 clean git commits with semantic versioning
- ✅ Complete deployment & testing documentation

---

## Repository Structure

```
TicketFlow/
├── backend/                          # Django application
│   ├── users/                        # User roles & permissions
│   ├── events/                       # Events & organizer management
│   ├── bookings/                     # Tickets, scanning, refunds
│   ├── core/                         # Audit logging & permissions
│   ├── manage.py                     # Django CLI
│   ├── requirements.txt              # Python dependencies
│   └── tests/                        # 155+ test cases
│
├── frontend/                         # React application
│   ├── src/
│   │   ├── pages/admin/
│   │   │   ├── AdminDashboard.tsx           # Phase 4 (basic)
│   │   │   └── AdminDashboardEnhanced.tsx   # Phase 5 (enhanced)
│   │   ├── pages/organizer/
│   │   │   ├── OrganizerDashboard.tsx       # Phase 4 (basic)
│   │   │   └── OrganizerDashboardEnhanced.tsx # Phase 5 (enhanced)
│   │   ├── auth/                           # JWT authentication
│   │   ├── components/                     # Reusable components
│   │   ├── App.tsx                         # Main router
│   │   └── main.tsx                        # Entry point
│   ├── package.json
│   ├── vite.config.ts
│   └── tsconfig.json
│
├── PHASES_1_2_3_4_5_COMPLETE.md           # Comprehensive guide (600+ lines)
├── PHASE5_COMPLETION_SUMMARY.md           # Phase 5 summary
├── PHASE5_SUMMARY.md                      # Phase 5 technical details
├── DEPLOYMENT_CHECKLIST.md                # Production deployment (600+ lines)
├── INTEGRATION_TESTING_GUIDE.md           # 30+ test cases (800+ lines)
├── QUICK_START_GUIDE.md                   # This file
└── README.md                              # Project overview
```

---

## Local Development Setup (5 minutes)

### Prerequisites

```bash
# Check versions
python --version          # 3.9+
node --version            # 16+
npm --version             # 7+
psql --version            # 12+
```

### Backend Setup

```bash
# 1. Navigate to backend
cd backend

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate    # On Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up database
createdb ticketflow_dev
python manage.py migrate

# 5. Create superuser (admin)
python manage.py createsuperuser

# 6. Start development server
python manage.py runserver 0.0.0.0:8000

# Server runs at: http://localhost:8000
# Admin interface: http://localhost:8000/admin
# API docs: http://localhost:8000/api/docs (if Swagger enabled)
```

### Frontend Setup

```bash
# 1. Navigate to frontend
cd frontend

# 2. Install dependencies
npm install

# 3. Create .env.local
cat > .env.local << 'EOF'
VITE_API_URL=http://localhost:8000
VITE_API_TIMEOUT=30000
VITE_JWT_STORAGE_KEY=ticketflow_jwt
VITE_REFRESH_TOKEN_STORAGE_KEY=ticketflow_refresh
EOF

# 4. Start dev server
npm run dev

# Browser opens at: http://localhost:5173
```

### Verify Everything Works

```bash
# Terminal 1: Backend running
curl http://localhost:8000/api/health/
# Should return: {"status": "healthy"}

# Terminal 2: Frontend running
npm run build
# Should complete without errors

# Browser: http://localhost:5173
# Should load login page
```

---

## Common Development Tasks

### Add a New API Endpoint

1. **Define model** in `backend/<app>/models.py`
2. **Create serializer** in `backend/<app>/serializers.py`
3. **Create view** in `backend/<app>/views.py`
4. **Add route** in `backend/<app>/urls.py`
5. **Write tests** in `backend/tests/test_<feature>.py`
6. **Create migration** (if model changed):
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

### Add a New React Component

1. **Create component** in `frontend/src/components/`
2. **Add TypeScript types** (strict typing)
3. **Use React hooks** (useState, useEffect, useContext)
4. **Handle errors** with try/catch
5. **Show loading states** with spinners
6. **Write CSS** with Tailwind classes
7. **Verify types**: `npx tsc --noEmit`

### Run Tests

```bash
# Backend tests
cd backend
pytest tests/ -v                                    # Run all tests
pytest tests/test_phase1_roles.py -v              # Run specific phase
pytest tests/test_phase5_integration.py -v        # Run integration tests
pytest tests/ --cov=. --cov-report=html           # With coverage report

# Frontend tests
cd frontend
npm run build                                       # Verify build
npm run type-check                                 # TypeScript check
npm run lint                                        # Linting
npx tsc --noEmit                                   # Type checking
```

### Debug Backend Issues

```bash
# Check database
psql ticketflow_dev -c "SELECT COUNT(*) FROM users_user;"

# View Django logs
python manage.py runserver --verbosity 2

# Debug specific query
python manage.py shell
>>> from users.models import User
>>> User.objects.all().query
```

### Debug Frontend Issues

```bash
# Check browser console
# F12 → Console tab → Look for red errors

# Check API calls
# F12 → Network tab → Filter by XHR → Click requests

# Check local storage
# F12 → Application → Local Storage → View tokens

# Type checking
npx tsc --noEmit

# Debug specific component
npm run dev -- --host          # Accessible from other machines
```

---

## Key Files by Feature

### Authentication

| File | Purpose |
|------|---------|
| `backend/users/models.py` | User model with roles |
| `backend/core/permissions.py` | Permission classes |
| `frontend/src/auth/AuthProvider.tsx` | JWT token management |
| `frontend/src/pages/AuthPage.tsx` | Login/register UI |

### Ticket Scanning

| File | Purpose |
|------|---------|
| `backend/bookings/ticket_token_service.py` | HMAC-SHA256 token signing |
| `backend/bookings/ticket_services.py` | Atomic check-in & duplicate detection |
| `backend/bookings/models.py` | Ticket & ScanLog models |
| `frontend/src/pages/staff/StaffScanner.tsx` | Scanning interface |

### Admin Dashboard

| File | Purpose |
|------|---------|
| `backend/bookings/admin_dashboard.py` | Admin endpoints |
| `frontend/src/pages/admin/AdminDashboardEnhanced.tsx` | Admin UI |

### Organizer Dashboard

| File | Purpose |
|------|---------|
| `backend/events/organizer_dashboard.py` | Organizer endpoints |
| `frontend/src/pages/organizer/OrganizerDashboardEnhanced.tsx` | Organizer UI |

---

## API Endpoints Quick Reference

### Authentication

```bash
POST   /api/auth/login/              # Login (email, password)
POST   /api/auth/register/           # Register new user
POST   /api/auth/refresh/            # Refresh JWT token
POST   /api/auth/logout/             # Logout
```

### Admin Endpoints

```bash
GET    /api/admin/stats/             # Dashboard statistics
GET    /api/admin/refunds/           # List refunds
POST   /api/admin/refunds/{id}/approve/  # Approve refund
POST   /api/admin/refunds/{id}/reject/   # Reject refund
GET    /api/admin/audit-logs/        # Audit trail
GET    /api/admin/event-analytics/   # Per-event analytics
```

### Organizer Endpoints

```bash
GET    /api/organizer/events/        # List organizer's events
GET    /api/organizer/events/{id}/attendees/        # Attendees list
GET    /api/organizer/events/{id}/sales-analytics/  # Sales data
GET    /api/organizer/events/{id}/staff-performance/ # Staff metrics
GET    /api/organizer/events/{id}/duplicate-scans/  # Duplicates
```

### Events & Bookings

```bash
GET    /api/events/                  # List all events
GET    /api/events/{id}/             # Event details
POST   /api/bookings/                # Create booking
GET    /api/my-tickets/              # User's tickets
POST   /api/tickets/{id}/check-in/   # Check in ticket
```

---

## Deployment Overview

### Development → Staging

```bash
# 1. Push to staging branch
git checkout -b staging
git push origin staging

# 2. CI/CD automatically:
#    - Runs tests (155+)
#    - Builds frontend (npm run build)
#    - Deploys to staging.yourdomain.com

# 3. Manual testing on staging
# 4. Merge to master when ready
```

### Staging → Production

```bash
# 1. Merge to master
git merge staging
git push origin master

# 2. Create release tag
git tag v5.0.0
git push origin v5.0.0

# 3. Follow DEPLOYMENT_CHECKLIST.md
# 4. Verify post-deployment (first 24 hours)
# 5. Monitor error rates & performance
```

See `DEPLOYMENT_CHECKLIST.md` for full production deployment procedures.

---

## Performance Tips

### Backend Optimization

```python
# Use select_related for ForeignKey
users = User.objects.select_related('profile')

# Use prefetch_related for ManyToMany
events = Event.objects.prefetch_related('staff')

# Use only/defer to limit fields
users = User.objects.only('id', 'email', 'role')

# Cache expensive queries
from django.views.decorators.cache import cache_page
@cache_page(300)  # Cache for 5 minutes
def get_stats(request):
    # ...

# Use database indexes
class Meta:
    indexes = [
        models.Index(fields=['event', 'status']),
    ]
```

### Frontend Optimization

```typescript
// Use React.memo for expensive components
const StatCard = React.memo(({ title, value }) => (
  <div>{title}: {value}</div>
));

// Use useCallback to memoize functions
const handleRefresh = useCallback(() => {
  fetchStats();
}, []);

// Use useMemo for expensive computations
const totalRevenue = useMemo(() => {
  return bookings.reduce((sum, b) => sum + b.amount, 0);
}, [bookings]);

// Lazy load heavy components
const DashboardChart = React.lazy(() => import('./DashboardChart'));
```

---

## Troubleshooting

### "No such table: users_user"

**Solution**: Run migrations
```bash
python manage.py migrate
```

### "CORS error" or "No 'Access-Control-Allow-Origin' header"

**Solution**: Check CORS settings in backend
```python
# settings.py
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "https://yourdomain.com",
]
```

### "JWT token invalid"

**Solution**: Check token expiration and refresh
```bash
# In browser console
localStorage.getItem('ticketflow_jwt')  # Check token exists
# Token should refresh automatically
```

### "Module not found" error

**Solution**: Reinstall dependencies
```bash
npm install
# Or clear cache
npm cache clean --force
npm install
```

### "Port 8000 already in use"

**Solution**: Kill process or use different port
```bash
# Find process
lsof -i :8000
# Kill it
kill -9 <PID>
# Or use different port
python manage.py runserver 0.0.0.0:8001
```

---

## Git Workflow

### Creating a Feature Branch

```bash
# 1. Update master
git checkout master
git pull origin master

# 2. Create feature branch
git checkout -b feature/your-feature-name

# 3. Make changes and commit
git add .
git commit -m "feat: add your feature description"

# 4. Push to remote
git push origin feature/your-feature-name

# 5. Create Pull Request on GitHub
# - Add description
# - Request reviewers
# - Wait for approval & tests to pass

# 6. Merge to master
git merge feature/your-feature-name
git push origin master
```

### Commit Message Format

```
<type>(<scope>): <subject>

<body>

<footer>
```

**Types**: feat, fix, docs, style, refactor, test, chore
**Scope**: phase1, phase2, phase3, etc.

**Examples**:
- `feat(phase5): add enhanced admin dashboard`
- `fix(auth): correct JWT token refresh logic`
- `docs(deployment): update production checklist`

---

## Documentation Map

| Document | Purpose | Read Time |
|----------|---------|-----------|
| `README.md` | Project overview | 10 min |
| `QUICK_START_GUIDE.md` | This file - quick reference | 10 min |
| `PHASES_1_2_3_4_5_COMPLETE.md` | Complete implementation guide | 30 min |
| `PHASE5_COMPLETION_SUMMARY.md` | Phase 5 sign-off | 15 min |
| `DEPLOYMENT_CHECKLIST.md` | Production deployment | 20 min |
| `INTEGRATION_TESTING_GUIDE.md` | Testing procedures (30+ tests) | 30 min |

---

## Support & Help

### For Backend Questions

```bash
# Check existing tests
grep -r "your_question" tests/

# View model documentation
python manage.py help migrate

# Debug in Django shell
python manage.py shell
>>> from users.models import User
>>> User.objects.filter(role='admin')
```

### For Frontend Questions

```bash
# Check TypeScript types
grep -r "interface.*Your" src/

# View component tests
cat src/pages/admin/AdminDashboardEnhanced.tsx

# Debug in browser console
localStorage.getItem('ticketflow_jwt')
```

### Emergency Rollback

```bash
# Revert last commit
git reset --hard HEAD~1

# Revert last N commits
git reset --hard HEAD~3

# Restore database backup
pg_restore -d ticketflow_prod /backups/backup.sql.gz

# Restart services
systemctl restart ticketflow ticketflow-frontend
```

---

## Next Steps

### For New Developers

1. Read `README.md` (10 min)
2. Follow "Local Development Setup" above (15 min)
3. Run tests: `pytest tests/ -v` (10 min)
4. Explore code: `frontend/src/pages/admin/AdminDashboardEnhanced.tsx` (20 min)
5. Pick a task from issues/backlog

### For DevOps/Infrastructure

1. Read `DEPLOYMENT_CHECKLIST.md` (20 min)
2. Set up PostgreSQL & environments (30 min)
3. Configure SSL/TLS (15 min)
4. Set up monitoring & logging (30 min)
5. Test deployment pipeline (60 min)

### For QA/Testers

1. Read `INTEGRATION_TESTING_GUIDE.md` (30 min)
2. Set up test environment (15 min)
3. Run test cases one by one (120 min)
4. Document any issues found (30 min)
5. Create regression test suite

### For Product/Business

1. Read `PHASE5_COMPLETION_SUMMARY.md` (15 min)
2. Review `PHASES_1_2_3_4_5_COMPLETE.md` features (30 min)
3. Plan go-live communication (60 min)
4. Prepare user training materials (120 min)

---

## Checklist Before Going Live

- [ ] All 155+ tests passing
- [ ] Staging environment verified
- [ ] Database backups configured
- [ ] Monitoring/alerting set up
- [ ] Team trained on procedures
- [ ] Runbooks prepared
- [ ] 24/7 on-call schedule confirmed
- [ ] Rollback plan documented and tested
- [ ] Security audit complete
- [ ] Performance testing passed (< 500ms API response)

---

## Quick Links

| Link | Purpose |
|------|---------|
| `http://localhost:8000/admin/` | Django admin (dev only) |
| `http://localhost:5173/` | Frontend (dev) |
| `http://localhost:8000/api/health/` | API health check |
| https://github.com/your-org/ticketflow | Repository |
| #ticketflow-dev | Slack channel |

---

**TicketFlow is production-ready. All documentation is in place. Your team is ready to go.**

For detailed information, see the full documentation files listed in "Documentation Map" above.
