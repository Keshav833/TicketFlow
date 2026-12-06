# TicketFlow - Frontend & Backend Development Checklist

## 📋 Pre-Development Checklist

### System Setup
- [ ] Docker Desktop installed & running
- [ ] Node.js 18+ installed (`node --version`)
- [ ] npm installed (`npm --version`)
- [ ] Python 3.14+ available (if running locally without Docker)
- [ ] PostgreSQL available (if running locally without Docker)
- [ ] Redis available (if running locally without Docker)
- [ ] Git installed (`git --version`)

### Project Setup
- [ ] Project cloned: `d:\Github_Repos\TicketFlow`
- [ ] `.env` file exists with test credentials
- [ ] Read `README.md` for project overview
- [ ] Read `PROJECT_REPORT.md` for architecture

---

## 🚀 Backend Startup Checklist

### Docker-Based Development (Recommended)

#### Phase 1: Start Services (5 minutes)
```bash
cd d:\Github_Repos\TicketFlow
docker-compose up -d
```

Verify each service:
- [ ] `docker-compose ps` shows all services as `healthy` or `up`
- [ ] PostgreSQL responds: `docker-compose exec db psql -U ticketflow -d ticketflow -c "SELECT 1"`
- [ ] Redis responds: `docker-compose exec redis redis-cli ping`

#### Phase 2: Initialize Database (5 minutes)
```bash
# Run migrations
docker-compose exec web python manage.py migrate

# Create superuser
docker-compose exec web python manage.py createsuperuser
```

Verification:
- [ ] Migrations run without errors
- [ ] Superuser created successfully
- [ ] Can login to admin at http://localhost:8000/admin

#### Phase 3: Verify Services (3 minutes)

Backend API:
- [ ] http://localhost:8000/api/health/ returns `200 OK`
- [ ] http://localhost:8000/api/docs/ loads Swagger UI
- [ ] http://localhost:8000/admin/ loads admin panel

Database:
- [ ] Can access Django shell: `docker-compose exec web python manage.py shell`
- [ ] Can query database: `from django.db import connection; connection.ensure_connection()`

Celery:
- [ ] Worker running: `docker-compose logs worker | grep "ready"`
- [ ] Beat running: `docker-compose logs beat | grep "ready"`

---

## 🎨 Frontend Startup Checklist

### Phase 1: Install Dependencies (2 minutes)
```bash
cd d:\Github_Repos\TicketFlow\frontend
npm install
```

Verification:
- [ ] `node_modules/` directory created
- [ ] `package-lock.json` exists
- [ ] No npm errors during install

### Phase 2: Start Dev Server (1 minute)
```bash
npm run dev
```

Expected output:
- [ ] "VITE v8.3.5 ready in XXX ms"
- [ ] "Local: http://localhost:5173"
- [ ] "press h to show help"

Verification:
- [ ] http://localhost:5173 loads in browser
- [ ] React app displays (shows TicketFlow logo or home page)
- [ ] No TypeScript errors in terminal
- [ ] No console errors in browser DevTools

### Phase 3: Test API Connection (3 minutes)

```bash
# In browser console at http://localhost:5173
fetch('/api/health/').then(r => r.json()).then(console.log)
```

Verification:
- [ ] API request succeeds (`status: 200`)
- [ ] Response contains data
- [ ] No CORS errors in console

### Phase 4: Build Frontend (Optional, 2 minutes)
```bash
npm run build
```

Verification:
- [ ] `dist/` directory created
- [ ] TypeScript compilation successful
- [ ] No build errors
- [ ] All files in `dist/` have size > 0

---

## 🧪 Testing Checklist

### Backend Unit Tests
```bash
# Run all tests
docker-compose exec web pytest

# Run with coverage
docker-compose exec web pytest --cov=bookings tests/

# Run specific test file
docker-compose exec web pytest bookings/tests/test_api.py
```

Verification:
- [ ] All tests pass (shows "passed" count)
- [ ] No test failures or errors
- [ ] Coverage report generated (if using `--cov`)

### Frontend Unit Tests
```bash
cd frontend
npm run test
```

Verification:
- [ ] Test runner starts (Vitest)
- [ ] All tests pass or show clear failures
- [ ] No unhandled errors

### Manual API Testing

#### Using Swagger UI
1. [ ] Open http://localhost:8000/api/docs/
2. [ ] Try "Execute" on any endpoint
3. [ ] Response shows proper data

#### Using curl
```bash
# Health check
curl http://localhost:8000/api/health/

# List events
curl http://localhost:8000/api/events/

# Get JWT token (if implemented)
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"your-password"}'
```

Verification:
- [ ] API responses are valid JSON
- [ ] No 500 errors
- [ ] Response codes are correct (200, 404, 400, etc.)

### Manual Frontend Testing

#### Home Page
- [ ] Page loads without errors
- [ ] All elements display correctly
- [ ] Navigation works
- [ ] No console errors

#### Event Listing
- [ ] Events display correctly
- [ ] Can click on event
- [ ] Responsive design works on different screen sizes

#### Seat Selection (if implemented)
- [ ] Can select seats
- [ ] Hold expires are shown
- [ ] Can proceed to payment

#### Payment Flow (if implemented)
- [ ] Can initiate checkout
- [ ] Razorpay modal opens
- [ ] Test payment works with card: 4111 1111 1111 1111

---

## 📊 Data & Configuration Checklist

### Environment Variables
- [ ] `.env` file exists
- [ ] All required variables are set:
  - [ ] `SECRET_KEY` - non-empty
  - [ ] `DB_NAME=ticketflow`
  - [ ] `DB_USER=ticketflow`
  - [ ] `DB_PASSWORD` - set
  - [ ] `RAZORPAY_KEY_ID` - test key set
  - [ ] `RAZORPAY_KEY_SECRET` - test secret set
  - [ ] `REDIS_URL` - points to running Redis

### Database Schema
- [ ] All migrations applied successfully
- [ ] Tables exist in PostgreSQL:
  - [ ] `auth_user`
  - [ ] `bookings_event`
  - [ ] `bookings_booking`
  - [ ] `bookings_seat`
  - [ ] `bookings_hold`

Verify with:
```bash
docker-compose exec db psql -U ticketflow -d ticketflow -c "\dt"
```

### Sample Data
- [ ] Can create test event in admin
- [ ] Can create test venue/spaces
- [ ] Can create test seats
- [ ] Events visible in API: `GET /api/events/`

---

## 🔄 Development Workflow Checklist

### File Changes & Hot Reload

Backend:
- [ ] Edit Python file in `bookings/` app
- [ ] File auto-reloads in Docker container
- [ ] Changes take effect immediately (no restart needed)

Frontend:
- [ ] Edit React component in `frontend/src/`
- [ ] Browser auto-refreshes
- [ ] Changes visible in browser immediately

### Database Migrations

When you change Django models:
- [ ] Create migration: `docker-compose exec web python manage.py makemigrations`
- [ ] Review migration file created
- [ ] Apply migration: `docker-compose exec web python manage.py migrate`
- [ ] Schema updated in database

### Git Workflow

- [ ] Working branch created for feature
- [ ] Changes committed locally
- [ ] Can push to remote: `git push origin feature-branch`
- [ ] `.env` with secrets is NOT committed (`.gitignore` includes it)

---

## 🐛 Debugging & Logs Checklist

### View Logs

Real-time logs:
```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f web
docker-compose logs -f worker
```

- [ ] Can see request logs from web service
- [ ] Can see Celery job logs from worker
- [ ] Can see errors and warnings

### Django Shell for Debugging

```bash
docker-compose exec web python manage.py shell
```

In shell:
- [ ] Can import models: `from bookings.models import Event`
- [ ] Can query database: `Event.objects.all()`
- [ ] Can access Django ORM: `from django.contrib.auth.models import User`

### Database Inspection

```bash
docker-compose exec db psql -U ticketflow -d ticketflow
```

In psql:
- [ ] Can list tables: `\dt`
- [ ] Can query: `SELECT * FROM bookings_event;`
- [ ] Can check schema: `\d bookings_event`

---

## 📈 Performance Checklist

### Backend Performance
- [ ] API response time < 500ms (check Swagger UI)
- [ ] No N+1 query issues (check Django logs)
- [ ] Database indexes present (for slow queries)
- [ ] Redis caching working (if implemented)

### Frontend Performance
- [ ] Page load time < 2s
- [ ] No console errors or warnings
- [ ] No memory leaks (check DevTools Memory tab)
- [ ] Images optimized
- [ ] Bundle size reasonable (check with `npm run build`)

### Celery Performance
- [ ] Background jobs processed quickly
- [ ] No stuck tasks (check worker logs)
- [ ] Email sent successfully (check console backend output)
- [ ] Beat scheduler running (check beat logs)

---

## 🚀 Deployment Readiness Checklist

### Code Quality
- [ ] All tests pass: `docker-compose exec web pytest`
- [ ] No console errors in browser
- [ ] No unhandled exceptions in logs
- [ ] Code follows project style conventions

### Configuration
- [ ] Environment variables documented in `.env.example`
- [ ] No hardcoded secrets in code
- [ ] `DEBUG=0` for production mode
- [ ] `ALLOWED_HOSTS` configured for production domain

### Database
- [ ] All migrations applied
- [ ] Data backups available
- [ ] Database credentials secure
- [ ] Can restore from backup

### Frontend
- [ ] `npm run build` completes successfully
- [ ] `dist/` directory created
- [ ] No build warnings
- [ ] Can serve static files

### Security
- [ ] CORS configured properly
- [ ] Rate limiting enabled
- [ ] JWT tokens working
- [ ] No SQL injection vulnerabilities (using Django ORM)
- [ ] HTTPS ready (SSL certificate configured)

---

## 🎯 First-Time Developer Checklist

If you're new to this project:

### Day 1: Setup & Exploration
- [ ] Clone project locally
- [ ] Read `README.md`
- [ ] Read `PROJECT_REPORT.md`
- [ ] Start Docker: `docker-compose up -d`
- [ ] Access admin at http://localhost:8000/admin
- [ ] Explore Swagger docs at http://localhost:8000/api/docs/
- [ ] Start frontend: `npm run dev`
- [ ] Browse code structure

### Day 2: Code Understanding
- [ ] Understand booking flow (read `bookings/models.py`)
- [ ] Understand API structure (read `bookings/views.py`)
- [ ] Understand frontend components (read `frontend/src/components/`)
- [ ] Run tests: `docker-compose exec web pytest`
- [ ] Debug with Django shell

### Day 3: First Contribution
- [ ] Create feature branch
- [ ] Make small change (fix typo, add comment)
- [ ] Run tests to verify no breaking changes
- [ ] Commit and push
- [ ] Submit pull request

---

## 📞 Quick Reference Commands

### Common Operations

```bash
# Backend
docker-compose up -d                           # Start all services
docker-compose down                            # Stop all services
docker-compose ps                              # View status
docker-compose logs -f                         # View logs
docker-compose exec web python manage.py migrate  # Run migrations
docker-compose exec web pytest                 # Run tests
docker-compose exec web python manage.py shell    # Django shell

# Frontend
npm install                                    # Install dependencies
npm run dev                                    # Start dev server
npm run build                                  # Build for production
npm run test                                   # Run tests

# Database
docker-compose exec db psql -U ticketflow -d ticketflow  # Connect to DB
docker-compose exec redis redis-cli            # Connect to Redis

# Git
git status                                     # View changes
git add .                                      # Stage all changes
git commit -m "message"                        # Commit
git push origin branch-name                    # Push to remote
```

---

## ✅ Ready to Start Development!

Once you've completed all checklists:
- [ ] Backend is running and healthy
- [ ] Frontend is running and hot-reloading
- [ ] Can access admin panel
- [ ] Can access API docs
- [ ] Tests pass
- [ ] Logs show no errors

**You're ready to develop!** 🚀

Start by:
1. Reading code in `bookings/` app to understand business logic
2. Modifying a small feature
3. Running tests to verify changes
4. Committing to git

Happy coding! 💻
