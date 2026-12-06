# TicketFlow - Full Development Setup Guide

## Project Overview

**TicketFlow** is a Django REST Framework backend for event ticket bookings with Razorpay payments and background job processing using Celery.

### Tech Stack
- **Backend**: Django 6.1.2 + Django REST Framework
- **Frontend**: React 18 + TypeScript + Vite + TailwindCSS
- **Database**: PostgreSQL 16
- **Cache/Queue**: Redis 7
- **Background Jobs**: Celery 5.5 (worker + beat)
- **Payments**: Razorpay (test mode)
- **Auth**: JWT (djangorestframework_simplejwt)
- **Containerization**: Docker + Docker Compose
- **Testing**: pytest + pytest-django

### Key Features
- Event & seat management
- Seat holds with 10-minute expiry
- Booking state machine (held → payment_pending → confirmed)
- Idempotent webhook handling
- Background email sending & ticket PDF generation
- Rate limiting & JWT authentication
- OpenAPI documentation
- Load testing capabilities

---

## Project Structure

```
TicketFlow/
├── backend/
│   ├── config/                    # Django settings & routing
│   ├── accounts/                  # User accounts app
│   ├── bookings/                  # Core booking logic
│   ├── events/                    # Events & sessions
│   ├── users/                     # User profiles
│   ├── core/                      # Shared utilities
│   ├── apps/                      # Additional features
│   ├── manage.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── docker-compose.yml
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   └── tailwind.config.js
├── .env.example                   # Template for environment variables
└── README.md
```

---

## Prerequisites

### System Requirements
- **OS**: Windows, macOS, or Linux
- **Docker**: 20.10+ ([Download Docker Desktop](https://www.docker.com/products/docker-desktop))
- **Node.js**: 18+ (for frontend local development)
- **Python**: 3.14+ (if running backend without Docker)

### Install Docker
- **Windows/macOS**: Download [Docker Desktop](https://www.docker.com/products/docker-desktop)
- **Linux**: 
  ```bash
  sudo apt-get install docker.io docker-compose
  sudo usermod -aG docker $USER
  ```

### Verify Installation
```bash
docker --version
docker-compose --version
node --version
npm --version
```

---

## Quick Start: Full Stack with Docker

### 1. Clone & Setup Environment

```bash
cd d:\Github_Repos\TicketFlow

# Copy environment template
cp .env.example .env

# Update .env if needed (already configured with test credentials)
# Key settings in .env:
# - DB_HOST=db (Docker service name)
# - DB_PORT=5432
# - REDIS_URL=redis://redis:6379
```

### 2. Start All Services

```bash
# Build and start all containers
docker-compose up -d

# Check status
docker-compose ps

# Expected output:
# NAME                COMMAND                  SERVICE             STATUS
# ticketflow-db-1     postgres                 db                  healthy
# ticketflow-redis-1  redis-server             redis               healthy
# ticketflow-web-1    python manage.py...      web                 healthy
# ticketflow-worker-1 celery worker            worker              healthy
# ticketflow-beat-1   celery beat              beat                healthy
```

### 3. Run Migrations & Create Admin

```bash
# Run database migrations
docker-compose exec web python manage.py migrate

# Create superuser for admin panel
docker-compose exec web python manage.py createsuperuser

# Create test data (optional)
docker-compose exec web python manage.py shell < seed.py
```

### 4. Access Services

| Service | URL | Credentials |
|---------|-----|-------------|
| **Django Admin** | http://localhost:8000/admin | Use superuser credentials |
| **API Docs (Swagger)** | http://localhost:8000/api/docs/ | - |
| **API Schema** | http://localhost:8000/api/schema/ | - |

### 5. Start Frontend (Local Dev)

In a new terminal:

```bash
cd frontend

# Install dependencies
npm install

# Start Vite dev server
npm run dev

# Access frontend
# http://localhost:5173
# (Proxies API calls to http://localhost:8000)
```

### 6. Verify Everything Works

```bash
# Test backend API
curl http://localhost:8000/api/health/

# Check Celery worker
docker-compose logs worker

# Check beat scheduler
docker-compose logs beat

# View all logs
docker-compose logs -f
```

---

## Local Development (Without Docker)

### Backend Setup

#### 1. Install PostgreSQL & Redis

**Windows (Chocolatey)**:
```powershell
choco install postgresql redis -y
```

**macOS (Homebrew)**:
```bash
brew install postgresql redis
```

**Linux (Ubuntu)**:
```bash
sudo apt-get install postgresql postgresql-contrib redis-server
```

#### 2. Start Services

**PostgreSQL**:
```bash
# Windows (should start automatically)
# macOS/Linux
brew services start postgresql

# Create database
createdb ticketflow
createuser ticketflow
psql -c "ALTER USER ticketflow WITH PASSWORD 'Kalu3112';"
psql -c "GRANT ALL PRIVILEGES ON DATABASE ticketflow TO ticketflow;"
```

**Redis**:
```bash
# Windows: redis-cli
# macOS
brew services start redis

# Linux
sudo service redis-server start
```

#### 3. Setup Python Environment

```bash
# Navigate to project root
cd d:\Github_Repos\TicketFlow

# Create virtual environment
python -m venv venv

# Activate venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Update .env for local development
# Change DB_HOST from db to 127.0.0.1
# Change REDIS_URL from redis://redis:6379 to redis://127.0.0.1:6379
```

#### 4. Run Django

```bash
# Run migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Start development server
python manage.py runserver

# Access at http://localhost:8000/admin/
```

#### 5. Run Celery (In Separate Terminal)

```bash
# Activate venv first
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

# Run worker
celery -A config worker --loglevel=info

# In another terminal, run beat
celery -A config beat --loglevel=info
```

#### 6. Frontend

```bash
cd frontend

npm install
npm run dev

# Access at http://localhost:5173
```

---

## Docker Commands Reference

### View Logs
```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f web
docker-compose logs -f worker
docker-compose logs -f beat
docker-compose logs -f db
docker-compose logs -f redis
```

### Database Access
```bash
# Connect to PostgreSQL
docker-compose exec db psql -U ticketflow -d ticketflow

# Run Django shell
docker-compose exec web python manage.py shell
```

### Stop & Clean
```bash
# Stop all services
docker-compose down

# Stop and remove volumes (WARNING: deletes data)
docker-compose down -v

# Rebuild images
docker-compose build --no-cache
```

### Run Management Commands
```bash
# Makemigrations
docker-compose exec web python manage.py makemigrations

# Migrate
docker-compose exec web python manage.py migrate

# Create user
docker-compose exec web python manage.py createsuperuser

# Run tests
docker-compose exec web pytest

# Collect static files
docker-compose exec web python manage.py collectstatic --noinput
```

---

## Running Tests

### Backend Tests (Docker)
```bash
# Run all tests
docker-compose exec web pytest

# Run specific test file
docker-compose exec web pytest bookings/tests/test_api.py

# Run with coverage
docker-compose exec web pytest --cov=bookings tests/
```

### Backend Tests (Local)
```bash
# Activate venv
source venv/bin/activate  # or venv\Scripts\activate on Windows

# Run pytest
pytest

# With coverage
pytest --cov=bookings tests/
```

### Frontend Tests
```bash
cd frontend

npm run test
```

---

## Configuration & Environment Variables

### .env Variables

```env
# Django
SECRET_KEY=your-long-random-secret-key
DJANGO_DEBUG=1                                      # 0 for production
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

# PostgreSQL
DB_NAME=ticketflow
DB_USER=ticketflow
DB_PASSWORD=your-secure-password
DB_HOST=127.0.0.1                                  # Use 'db' in Docker
DB_PORT=5432

# Redis
REDIS_URL=redis://127.0.0.1:6379
CELERY_BROKER_URL=redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND=redis://127.0.0.1:6379/1

# Razorpay (Test Mode)
RAZORPAY_KEY_ID=rzp_test_xxx
RAZORPAY_KEY_SECRET=xxx
RAZORPAY_WEBHOOK_SECRET=xxx

# Email
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
SENDGRID_API_KEY=SG.xxx
DEFAULT_FROM_EMAIL=TicketFlow <noreply@example.com>
```

### Key Databases (Redis)
- **DB 0**: Celery broker
- **DB 1**: Celery result backend
- **DB 2**: Django cache

---

## API Endpoints Overview

### Events & Venues
- `GET /api/events/` - List events
- `GET /api/events/{id}/` - Event detail
- `GET /api/events/{id}/sessions/` - Event sessions
- `GET /api/venue-spaces/` - Venue spaces

### Bookings
- `POST /api/bookings/` - Create booking (hold)
- `GET /api/bookings/{id}/` - Booking detail
- `POST /api/bookings/{id}/checkout/` - Initiate checkout
- `POST /api/bookings/{id}/payment-verify/` - Verify payment

### Tickets
- `GET /api/tickets/` - List tickets
- `GET /api/tickets/{id}/download/` - Download ticket PDF

### Authentication
- `POST /api/auth/login/` - Get JWT token
- `POST /api/auth/refresh/` - Refresh token

### Admin & Health
- `GET /api/health/` - Health check
- `/admin/` - Django admin panel

---

## Common Issues & Troubleshooting

### Docker Issues

**Problem**: "Cannot connect to Docker daemon"
```bash
# Solution: Start Docker Desktop or daemon
docker --version  # Should work after starting Docker
```

**Problem**: "Port 8000 is already in use"
```bash
# Solution: Use different port
docker-compose -f docker-compose.yml up -p 8001:8000
# or kill process using port 8000
```

**Problem**: "Database connection refused"
```bash
# Solution: Check if db service is healthy
docker-compose ps

# Restart db service
docker-compose restart db
```

### Local Development Issues

**Problem**: "psycopg2: cannot import name 'OperationalError'"
```bash
# Solution: Install binary version
pip install --force-reinstall psycopg2-binary
```

**Problem**: "Redis connection refused"
```bash
# Solution: Start Redis
# macOS
brew services start redis
# Linux
sudo service redis-server start
```

**Problem**: "No module named 'config'"
```bash
# Solution: Ensure PYTHONPATH is set
export PYTHONPATH=/path/to/TicketFlow
python manage.py runserver
```

### Frontend Issues

**Problem**: "npm ERR! code ENOENT"
```bash
# Solution: Install dependencies
cd frontend
npm install
```

**Problem**: "API calls returning 404"
```bash
# Solution: Ensure vite proxy is configured correctly
# Check vite.config.ts - proxy should point to http://127.0.0.1:8000
```

---

## Development Workflow

### 1. Backend Development
```bash
# Start Docker containers
docker-compose up -d

# Make code changes in Django apps
# Docker watches files and auto-reloads

# Run migrations if you change models
docker-compose exec web python manage.py makemigrations
docker-compose exec web python manage.py migrate

# Run tests
docker-compose exec web pytest
```

### 2. Frontend Development
```bash
# In separate terminal
cd frontend
npm run dev

# Make changes in src/
# Vite auto-reloads on save
```

### 3. Database Changes
```bash
# Create migration
docker-compose exec web python manage.py makemigrations

# Apply migration
docker-compose exec web python manage.py migrate

# Or both in one command
docker-compose exec web python manage.py makemigrations && docker-compose exec web python manage.py migrate
```

### 4. Testing
```bash
# Backend
docker-compose exec web pytest -v

# Frontend
cd frontend
npm run test
```

---

## Production Deployment Checklist

- [ ] Set `DJANGO_DEBUG=0` in .env
- [ ] Generate strong `SECRET_KEY`
- [ ] Update `DJANGO_ALLOWED_HOSTS` with domain
- [ ] Set secure database credentials
- [ ] Configure email backend (SendGrid, etc.)
- [ ] Enable `DJANGO_SECURE_SSL_REDIRECT=1`
- [ ] Set up HTTPS/SSL certificate
- [ ] Run `collectstatic` for static files
- [ ] Set up monitoring & logging
- [ ] Run security checks: `python manage.py check --deploy`
- [ ] Test backup & restore procedures

See `DEPLOYMENT_GUIDE.md` for detailed deployment instructions.

---

## Next Steps

1. **Local Setup**: Follow "Quick Start: Full Stack with Docker" section
2. **Explore API**: Visit http://localhost:8000/api/docs/
3. **Admin Panel**: Log in at http://localhost:8000/admin/
4. **Frontend**: Access http://localhost:5173
5. **Run Tests**: `docker-compose exec web pytest`
6. **Read Code**: Start with `bookings/` and `events/` apps

---

## Support & Resources

- **Django Docs**: https://docs.djangoproject.com/
- **Django REST Framework**: https://www.django-rest-framework.org/
- **Celery**: https://docs.celeryproject.org/
- **React**: https://react.dev/
- **Docker**: https://docs.docker.com/
- **Project README**: See `README.md`

---

## Quick Command Reference

```bash
# Start all services
docker-compose up -d

# Stop all services
docker-compose down

# View logs
docker-compose logs -f

# Run migrations
docker-compose exec web python manage.py migrate

# Create superuser
docker-compose exec web python manage.py createsuperuser

# Run tests
docker-compose exec web pytest

# Access Django shell
docker-compose exec web python manage.py shell

# Start frontend dev
cd frontend && npm run dev

# Build frontend
cd frontend && npm run build

# Access PostgreSQL
docker-compose exec db psql -U ticketflow -d ticketflow

# Access Redis CLI
docker-compose exec redis redis-cli
```

---

**Last Updated**: December 2026
**Version**: 1.0
