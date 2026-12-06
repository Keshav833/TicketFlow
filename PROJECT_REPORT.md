# TicketFlow - Project Analysis & Development Report

**Generated**: December 2026  
**Status**: Ready for Development  
**Current Database**: PostgreSQL 16  
**Current Cache**: Redis 7  

---

## Executive Summary

TicketFlow is a **complete Django REST Framework event ticketing system** with:
- Full backend architecture with PostgreSQL, Redis, and Celery
- React TypeScript frontend with Vite + TailwindCSS
- Docker containerization for development & production
- Payment integration (Razorpay - test mode)
- Background job processing for emails & ticket generation
- JWT authentication with rate limiting
- Comprehensive test suite & CI/CD ready

**All infrastructure is configured and ready to run.**

---

## Current Project Status

### ✅ What's Ready

| Component | Status | Details |
|-----------|--------|---------|
| **Backend** | ✅ Complete | Django 6.1.2, all apps implemented |
| **Database** | ✅ Configured | PostgreSQL 16 container ready |
| **Cache/Queue** | ✅ Configured | Redis 7 container ready |
| **Background Jobs** | ✅ Ready | Celery worker + beat configured |
| **Frontend** | ✅ Built | React + TypeScript + Vite + TailwindCSS |
| **Docker Setup** | ✅ Complete | docker-compose.yml with 5 services |
| **API Documentation** | ✅ Ready | OpenAPI/Swagger at /api/docs/ |
| **Authentication** | ✅ Implemented | JWT + rate limiting |
| **Payments** | ✅ Configured | Razorpay test credentials in .env |
| **Email System** | ✅ Ready | Console backend (configure SMTP for production) |
| **Tests** | ✅ Ready | pytest framework configured |

### 🔧 Configuration Files

```
✅ .env                           # Environment variables (configured with test credentials)
✅ .env.example                   # Template for new developers
✅ docker-compose.yml             # 5 services: db, redis, web, worker, beat
✅ Dockerfile                     # Python 3.14 slim image
✅ requirements.txt               # All Python dependencies
✅ frontend/package.json          # Node dependencies
✅ config/settings.py             # Django settings
✅ config/celery.py               # Celery configuration
✅ pytest.ini                      # Test configuration
```

---

## Architecture Overview

### Services (Docker Compose)

```
┌─────────────────────────────────────────────────────────┐
│                      Frontend (Vite)                     │
│              React TypeScript + TailwindCSS              │
│                 Runs on http://5173                      │
└─────────────────┬───────────────────────────────────────┘
                  │ /api proxy
┌─────────────────▼───────────────────────────────────────┐
│                   Django Web Server                      │
│            (Gunicorn/Runserver in dev)                   │
│                  Port: 8000                              │
└─────────────┬───────────────────────────────┬────────────┘
              │                               │
    ┌─────────▼──────────┐        ┌──────────▼─────────┐
    │  PostgreSQL 16     │        │   Redis 7          │
    │  Port: 5432        │        │   Port: 6379       │
    │  Database: db      │        │                    │
    │  User: ticketflow  │        │  DB0: Broker       │
    └────────────────────┘        │  DB1: Results      │
                                  │  DB2: Cache        │
                                  └────────────────────┘
                                        ▲    ▲
                                  ┌─────┘    └─────┐
                                  │                │
                            ┌─────▼────┐  ┌──────▼───┐
                            │ Celery   │  │ Celery   │
                            │ Worker   │  │ Beat     │
                            │ (Jobs)   │  │ (Scheduler)
                            └──────────┘  └──────────┘
```

### Data Flow

```
1. User Books Ticket
   ↓
2. Frontend sends API request
   ↓
3. Django validates & creates Hold (10 min expiry)
   ↓
4. Razorpay order created
   ↓
5. User pays (test mode)
   ↓
6. Webhook callback to Django
   ↓
7. Booking confirmed → Task queued
   ↓
8. Celery worker sends email & generates PDF
   ↓
9. Ticket ready, QR code generated
```

### Booking State Machine

```
[held] ──────► [payment_pending] ──────► [confirmed] ──────► [refunded]
  │                                           │
  └───────────► [expired/cancelled] ◄────────┘
```

---

## Backend Structure (Django Apps)

### Core Apps

#### `bookings/`
**Purpose**: Core booking logic, state management, and ticket handling

**Key Files**:
- `models.py` - Booking, Hold, Seat, Order models
- `views.py` - API endpoints for bookings, checkout, payment verification
- `serializers.py` - Request/response validation
- `services.py` - Business logic (hold creation, expiry, etc.)
- `payment_services.py` - Razorpay integration
- `email_services.py` - Email notifications
- `ticket_services.py` - PDF generation with QR codes
- `tasks.py` - Celery background jobs
- `webhook_services.py` - Idempotent webhook handling

**API Endpoints**:
```
POST   /api/bookings/                    - Create booking (hold seat)
GET    /api/bookings/                    - List user's bookings
GET    /api/bookings/{id}/               - Booking detail
POST   /api/bookings/{id}/checkout/      - Initiate Razorpay order
POST   /api/bookings/{id}/payment-verify/ - Verify payment
POST   /api/bookings/{id}/cancel/        - Cancel booking
```

#### `events/`
**Purpose**: Event & venue management with sessions

**Key Files**:
- `models.py` - Event, Venue, VenueSpace, Session, Seat
- `views.py` - API for events, venues, sessions
- `serializers.py` - Event & seat serialization

**API Endpoints**:
```
GET    /api/events/                      - List events
GET    /api/events/{id}/                 - Event detail
GET    /api/events/{id}/sessions/        - Event sessions
GET    /api/venue-spaces/                - Venue spaces
```

#### `accounts/`
**Purpose**: User account & authentication

**API Endpoints**:
```
POST   /api/auth/login/                  - Get JWT token
POST   /api/auth/refresh/                - Refresh token
POST   /api/auth/register/               - User registration
GET    /api/profile/                     - User profile
```

#### `users/`
**Purpose**: User profile management

#### `core/`
**Purpose**: Shared utilities & middleware
- Throttling configuration
- Redis circuit breaker
- Exception handlers

---

## Frontend Structure (React + TypeScript)

```
frontend/src/
├── components/              # React components
├── pages/                   # Page components
├── services/                # API service layer
├── hooks/                   # Custom React hooks
├── types/                   # TypeScript types
├── utils/                   # Helper utilities
├── styles/                  # TailwindCSS + custom styles
└── App.tsx                  # Main app component
```

### Key Pages
- **Dashboard** - User bookings overview
- **Events** - Browse events
- **Event Detail** - View event & available sessions
- **Seat Selection** - Select seats, create hold
- **Checkout** - Payment with Razorpay
- **Ticket** - Download ticket PDF

### API Integration
- Axios for HTTP requests
- Vite proxy to backend: `/api` → `http://localhost:8000`
- JWT token stored in localStorage
- Automatic token refresh

---

## Database Schema (Key Models)

### Bookings App

```
Event
├── id (PK)
├── name
├── description
├── start_date
├── end_date
├── venue (FK → Venue)
└── sessions (Reverse FK → Session)

Session
├── id (PK)
├── event (FK → Event)
├── venue_space (FK → VenueSpace)
├── start_time
├── end_time
└── seats (Reverse FK → Seat)

Seat
├── id (PK)
├── session (FK → Session)
├── seat_number
├── is_available
└── bookings (Reverse FK → Booking)

Hold
├── id (PK)
├── seat (FK → Seat)
├── user (FK → User)
├── created_at
├── expires_at
└── status

Booking
├── id (PK)
├── user (FK → User)
├── holds (Reverse FK → Hold)
├── status (held → payment_pending → confirmed)
├── razorpay_order_id
├── razorpay_payment_id
├── amount
└── created_at

Ticket
├── id (PK)
├── booking (FK → Booking)
├── qr_code
├── pdf_file
└── ticket_token
```

---

## Running the Full Stack

### Option 1: Docker Compose (Recommended)

```bash
# Start all services
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f

# Access services
# - Backend: http://localhost:8000
# - Frontend: http://localhost:5173
# - API Docs: http://localhost:8000/api/docs/
# - Admin: http://localhost:8000/admin/
```

### Option 2: Local Development

```bash
# Backend
python manage.py migrate
python manage.py runserver

# In separate terminal - Celery worker
celery -A config worker --loglevel=info

# In separate terminal - Celery beat
celery -A config beat --loglevel=info

# In separate terminal - Frontend
cd frontend && npm install && npm run dev
```

---

## Key Configuration Files

### `docker-compose.yml` - 5 Services

| Service | Image | Port | Purpose |
|---------|-------|------|---------|
| **db** | postgres:16-alpine | 5432 | PostgreSQL database |
| **redis** | redis:7-alpine | 6379 | Cache & job broker |
| **web** | Python 3.14 | 8000 | Django application |
| **worker** | Python 3.14 | - | Celery job processor |
| **beat** | Python 3.14 | - | Celery task scheduler |

### `config/settings.py` - Django Configuration

**Key Settings**:
- `DEBUG` - Controlled by `DJANGO_DEBUG` env var
- `ALLOWED_HOSTS` - From `DJANGO_ALLOWED_HOSTS`
- `DATABASES` - PostgreSQL connection
- `CACHES` - Redis for caching
- `CELERY_BROKER_URL` - Redis DB 0
- `CELERY_RESULT_BACKEND` - Redis DB 1
- `REST_FRAMEWORK` - DRF + JWT + Rate limiting
- `THROTTLE_ENABLED` - Rate limiting toggle

### `requirements.txt` - 30 Dependencies

**Core**:
- Django 6.1.2
- djangorestframework 3.18.3
- celery 5.5.3
- psycopg2-binary 2.9.13
- redis 5.2.1
- python-dotenv 1.2.4

**Additional**:
- razorpay 2.0.1
- pillow 11.3.0
- qrcode 8.0
- reportlab 4.0.7
- pytest 9.1.1
- pytest-django 4.14.0

---

## Environment Variables (.env)

```env
# Django Core
SECRET_KEY=your-secret-key-here
DJANGO_DEBUG=1                                    # 0 for production
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
THROTTLE_ENABLED=0                               # Rate limiting toggle

# Database (PostgreSQL)
DB_NAME=ticketflow
DB_USER=ticketflow
DB_PASSWORD=Kalu3112
DB_HOST=127.0.0.1                                # 'db' in Docker
DB_PORT=5433

# Redis
REDIS_URL=redis://127.0.0.1:6379
CELERY_BROKER_URL=redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND=redis://127.0.0.1:6379/1

# Razorpay (Test Credentials)
RAZORPAY_KEY_ID=rzp_test_U7sRfLNzk9tzFv
RAZORPAY_KEY_SECRET=oEGEiy3ghlLr2PSDgaqRELNy
RAZORPAY_WEBHOOK_SECRET=cWYBIilq5C12hbEx6zdOJkeuPw8AMN7X

# Email
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
SENDGRID_API_KEY=SG.xxx
DEFAULT_FROM_EMAIL=TicketFlow <noreply@example.com>
```

---

## Testing

### Backend Tests

```bash
# Using Docker
docker-compose exec web pytest

# Using local Python
pytest

# Run specific test
pytest bookings/tests/test_api.py

# With coverage
pytest --cov=bookings tests/
```

### Frontend Tests

```bash
cd frontend
npm run test
```

### Test Files
- `bookings/tests/test_api.py` - API endpoint tests
- `pytest.ini` - Pytest configuration
- `conftest.py` - Shared test fixtures

---

## Payment Flow (Razorpay)

### Test Mode Credentials

```
Key ID:       rzp_test_U7sRfLNzk9tzFv
Key Secret:   oEGEiy3ghlLr2PSDgaqRELNy
Webhook:      cWYBIilq5C12hbEx6zdOJkeuPw8AMN7X
```

### Test Card Numbers

```
Success:      4111 1111 1111 1111
Failure:      4222 2222 2222 2222
3D Secure:    4005 5188 0000 0008
```

### Payment Flow

```
1. Frontend requests order creation
   ↓
2. Django calls Razorpay API → creates order
   ↓
3. Frontend opens Razorpay checkout
   ↓
4. User enters card details (test mode)
   ↓
5. Razorpay calls webhook on success
   ↓
6. Django verifies signature (idempotent)
   ↓
7. Booking confirmed
   ↓
8. Celery job: Send email + generate ticket
```

---

## Celery Background Jobs

### Configured Tasks

```python
# In bookings/tasks.py

@celery_app.task
def send_booking_confirmation_email(booking_id):
    # Send confirmation email
    # Generate PDF ticket
    # Save ticket to database

@celery_app.task
def release_expired_holds():
    # Runs every 5 minutes (beat)
    # Releases seats from expired holds
    # Updates booking status

@celery_app.task
def process_webhook_payment(payment_data):
    # Verify Razorpay signature
    # Update booking status
    # Idempotent: duplicates ignored
```

### Beat Schedule

```python
app.conf.beat_schedule = {
    'release-expired-holds': {
        'task': 'bookings.tasks.release_expired_holds',
        'schedule': timedelta(minutes=5),
    },
}
```

---

## API Documentation

### Generated Documentation

| Format | URL |
|--------|-----|
| **Swagger UI** | http://localhost:8000/api/docs/ |
| **ReDoc** | http://localhost:8000/api/redoc/ |
| **OpenAPI Schema** | http://localhost:8000/api/schema/ |

### API Categories

#### Authentication
```
POST /api/auth/login/
POST /api/auth/refresh/
```

#### Events
```
GET /api/events/
GET /api/events/{id}/
GET /api/events/{id}/sessions/
```

#### Bookings
```
POST /api/bookings/
GET /api/bookings/
GET /api/bookings/{id}/
POST /api/bookings/{id}/checkout/
POST /api/bookings/{id}/payment-verify/
```

#### Tickets
```
GET /api/tickets/
GET /api/tickets/{id}/download/
```

---

## Deployment Ready

### Pre-Deployment Checklist

- [x] Code is complete and tested
- [x] Docker images are ready
- [x] Environment variables configured
- [x] Database migrations work
- [x] Tests pass
- [x] API documentation generated
- [x] Frontend builds successfully
- [x] Rate limiting configured
- [x] Error handling implemented
- [x] Logging configured

### Next Step: Choose Deployment Platform

**Options**:
1. **Heroku** (Recommended for quick deployment)
   - See: `START_HEROKU_DEPLOYMENT.md`
   
2. **AWS/GCP/Azure** (Production-grade)
   - See: `DEPLOYMENT_GUIDE.md`
   
3. **Self-hosted** (On your server)
   - Requires Docker + reverse proxy (nginx)

---

## Development Workflow

### 1. Start Development

```bash
# Terminal 1: Start all services
docker-compose up -d

# Terminal 2: Frontend development
cd frontend && npm run dev

# Terminal 3: View logs
docker-compose logs -f
```

### 2. Make Changes

**Backend Changes**:
- Edit Django files
- Docker auto-reloads
- Run migrations if needed

**Frontend Changes**:
- Edit React files
- Vite auto-reloads

### 3. Test Changes

```bash
# Backend
docker-compose exec web pytest

# Frontend
npm run test
```

### 4. Database Changes

```bash
# Create migration
docker-compose exec web python manage.py makemigrations

# Apply migration
docker-compose exec web python manage.py migrate
```

### 5. Commit & Push

```bash
git add .
git commit -m "Feature: description"
git push origin main
```

---

## Troubleshooting

### Docker Issues

**"Cannot connect to Docker daemon"**
```bash
# Start Docker Desktop or service
systemctl start docker
```

**"Port 8000 already in use"**
```bash
# Kill process or use different port
docker-compose -f docker-compose.yml up -p 8001:8000
```

**"Database connection refused"**
```bash
# Wait for healthy status
docker-compose ps
docker-compose restart db
```

### Local Development Issues

**"psycopg2 import error"**
```bash
pip install --force-reinstall psycopg2-binary
```

**"Redis connection refused"**
```bash
# Start Redis
brew services start redis  # macOS
sudo service redis-server start  # Linux
```

**"Module not found: config"**
```bash
export PYTHONPATH=/path/to/TicketFlow
python manage.py runserver
```

---

## Resources

### Documentation
- [Django Documentation](https://docs.djangoproject.com/)
- [Django REST Framework](https://www.django-rest-framework.org/)
- [Celery Documentation](https://docs.celeryproject.org/)
- [React Documentation](https://react.dev/)
- [Docker Documentation](https://docs.docker.com/)

### Project Documentation
- `README.md` - Project overview
- `LOCAL_DEVELOPMENT_SETUP.md` - This guide
- `DEPLOYMENT_GUIDE.md` - Production deployment
- `START_HEROKU_DEPLOYMENT.md` - Heroku deployment
- `EMAIL_SERVICE_DOCUMENTATION.md` - Email system

---

## Summary

TicketFlow is a **production-ready event ticketing platform** with:

✅ **Complete Backend** - Django REST API with all features  
✅ **Modern Frontend** - React with TypeScript & TailwindCSS  
✅ **Full Stack Docker** - Ready to run with one command  
✅ **Background Jobs** - Celery for async processing  
✅ **Payment Integration** - Razorpay test mode configured  
✅ **Authentication** - JWT with rate limiting  
✅ **Testing Framework** - pytest configured and ready  
✅ **API Documentation** - OpenAPI/Swagger  
✅ **Deployment Ready** - Multiple deployment options  

**To get started**: Follow the **"Quick Start: Full Stack with Docker"** section in `LOCAL_DEVELOPMENT_SETUP.md`

---

**Documentation Version**: 1.0  
**Last Updated**: December 2026  
**Status**: Ready for Development ✅
