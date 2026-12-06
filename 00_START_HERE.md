# 🎫 TicketFlow - START HERE

Welcome to TicketFlow! This is your complete guide to get the full stack running in minutes.

---

## 📖 What is TicketFlow?

TicketFlow is a **complete event ticketing platform** with:
- 🎪 Event management (venues, sessions, seats)
- 🎫 Booking system with seat holds (10-min expiry)
- 💳 Razorpay payment integration (test mode)
- 📧 Email notifications & ticket PDFs
- ⚡ Background job processing (Celery)
- 🔐 JWT authentication & rate limiting
- 🎨 Modern React frontend
- 🐳 Full Docker setup for development & production

---

## 🚀 Quick Start (3 Steps)

### Step 1: Start Backend & Database (1 minute)

```bash
cd d:\Github_Repos\TicketFlow
docker-compose up -d
```

✅ This starts:
- PostgreSQL database
- Redis cache & job queue
- Django REST API server
- Celery worker & scheduler

### Step 2: Initialize Database (2 minutes)

```bash
# Run database migrations
docker-compose exec web python manage.py migrate

# Create admin user
docker-compose exec web python manage.py createsuperuser
```

### Step 3: Start Frontend (1 minute)

In a **new terminal**:

```bash
cd d:\Github_Repos\TicketFlow\frontend
npm install  # First time only
npm run dev
```

---

## 📌 Access Everything

| Service | URL | Purpose |
|---------|-----|---------|
| **Admin Panel** | http://localhost:8000/admin | Manage events, venues, users |
| **API Docs** | http://localhost:8000/api/docs | Interactive API testing |
| **Frontend** | http://localhost:5173 | React app (bookings, tickets) |
| **API Schema** | http://localhost:8000/api/schema | OpenAPI schema |

---

## 📚 Documentation

### For Quick Setup
👉 **[QUICK_START_LOCAL.md](./QUICK_START_LOCAL.md)** - 5-minute guide (start here!)

### For Complete Development Setup
👉 **[LOCAL_DEVELOPMENT_SETUP.md](./LOCAL_DEVELOPMENT_SETUP.md)** - Full guide with all options

### For Project Understanding
👉 **[PROJECT_REPORT.md](./PROJECT_REPORT.md)** - Architecture, database schema, all details

### For Step-by-Step Checklist
👉 **[FRONTEND_BACKEND_CHECKLIST.md](./FRONTEND_BACKEND_CHECKLIST.md)** - Verify everything works

---

## 🎯 Next: Choose Your Path

### 👨‍💻 I Just Want to Code

1. Start backend: `docker-compose up -d`
2. Start frontend: `npm run dev`
3. Open http://localhost:5173 and start building
4. See **[QUICK_START_LOCAL.md](./QUICK_START_LOCAL.md)**

### 🏗️ I Want to Understand the Architecture

1. Read **[PROJECT_REPORT.md](./PROJECT_REPORT.md)** - 10 minute read
2. Covers: Technology stack, database schema, API endpoints, services
3. Then follow quick start above

### 🧪 I Want to Test Everything

1. Start backend: `docker-compose up -d`
2. Run tests: `docker-compose exec web pytest`
3. See **[FRONTEND_BACKEND_CHECKLIST.md](./FRONTEND_BACKEND_CHECKLIST.md)**

### 🚀 I Want to Deploy to Production

1. Read **[DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md)** (if exists)
2. Or see **[START_HEROKU_DEPLOYMENT.md](./START_HEROKU_DEPLOYMENT.md)** for Heroku

### 📖 I Want Everything Detailed

1. Read **[LOCAL_DEVELOPMENT_SETUP.md](./LOCAL_DEVELOPMENT_SETUP.md)** - Most comprehensive guide

---

## 🔧 System Requirements

- ✅ Docker Desktop (or Docker + Docker Compose)
- ✅ Node.js 18+ (for frontend)
- ✅ Git
- ✅ Terminal/PowerShell

**Don't have Docker?** See "Local Development Without Docker" in [LOCAL_DEVELOPMENT_SETUP.md](./LOCAL_DEVELOPMENT_SETUP.md)

---

## 📊 Project Structure

```
TicketFlow/
├── config/              # Django settings & routing
├── bookings/            # Core booking logic ⭐ START HERE
├── events/              # Events & venues
├── accounts/            # User accounts & auth
├── users/               # User profiles
├── frontend/            # React app 🎨
├── manage.py            # Django CLI
├── docker-compose.yml   # Services definition
├── Dockerfile           # Backend image
└── requirements.txt     # Python dependencies
```

**Key file to explore**: `bookings/models.py` and `bookings/views.py`

---

## 🧠 Understanding the System

### High-Level Flow

```
User Books Ticket
    ↓
Frontend → Django API
    ↓
Check Seat Availability → Create Hold (10 min expiry)
    ↓
Generate Razorpay Order
    ↓
User Pays (Test Card: 4111 1111 1111 1111)
    ↓
Webhook Verification
    ↓
Booking Confirmed
    ↓
Celery Job: Send Email + Generate Ticket PDF
```

### Technologies

| Component | Technology | Port |
|-----------|-----------|------|
| Backend API | Django REST Framework | 8000 |
| Frontend | React + TypeScript + Vite | 5173 |
| Database | PostgreSQL | 5432 |
| Cache | Redis | 6379 |
| Background Jobs | Celery | (async) |
| Payments | Razorpay | (external) |

---

## ⚡ Common Commands

### Backend

```bash
# Start all services
docker-compose up -d

# Stop all services
docker-compose down

# View logs
docker-compose logs -f

# Run tests
docker-compose exec web pytest

# Access Django shell
docker-compose exec web python manage.py shell

# Access database
docker-compose exec db psql -U ticketflow -d ticketflow
```

### Frontend

```bash
# Install dependencies
npm install

# Start dev server
npm run dev

# Build for production
npm run build

# Run tests
npm run test
```

---

## 🐛 Something Not Working?

### Docker Won't Start

```bash
# Make sure Docker Desktop is running
docker --version

# Rebuild containers
docker-compose build --no-cache
docker-compose up -d
```

### Port Already in Use

```bash
# Check what's running on the port
# Then stop it or use different port
docker-compose down
docker-compose up -d
```

### Database Connection Error

```bash
# Wait a moment for database to be healthy
sleep 10

# Check status
docker-compose ps

# See if database is healthy
docker-compose logs db
```

### More Issues?

👉 See **"Troubleshooting"** section in [LOCAL_DEVELOPMENT_SETUP.md](./LOCAL_DEVELOPMENT_SETUP.md)

---

## 🎓 Learning Resources

- **Django Tutorial**: https://docs.djangoproject.com/
- **Django REST Framework**: https://www.django-rest-framework.org/
- **React**: https://react.dev/
- **Celery**: https://docs.celeryproject.org/
- **Docker**: https://docs.docker.com/

---

## 📋 Checklist Before You Code

- [ ] Docker installed and running
- [ ] Node.js installed (`node --version`)
- [ ] Project cloned at `d:\Github_Repos\TicketFlow`
- [ ] `.env` file exists with credentials
- [ ] `docker-compose up -d` works
- [ ] Can access http://localhost:8000/admin
- [ ] `npm run dev` starts frontend
- [ ] Can access http://localhost:5173

---

## 🎯 Your First Task: Create Test Event

1. Open http://localhost:8000/admin
2. Login with superuser credentials
3. Click **+ Add** next to **Events**
4. Create event: "Test Concert"
5. Save
6. Go to http://localhost:5173
7. See your event listed

**Congratulations!** 🎉 You've successfully:
- ✅ Started backend & database
- ✅ Created data via admin
- ✅ Verified API connection
- ✅ Loaded data in frontend

---

## 🚀 Ready to Develop?

### Backend Development

1. Edit Django files (Python)
2. Changes auto-reload in Docker
3. Run tests: `docker-compose exec web pytest`
4. See [LOCAL_DEVELOPMENT_SETUP.md](./LOCAL_DEVELOPMENT_SETUP.md) for details

### Frontend Development

1. Edit React files (TypeScript/JSX)
2. Vite auto-reloads on save
3. See changes instantly in http://localhost:5173
4. Run tests: `npm run test`

---

## 📞 Still Have Questions?

Pick a document:

| Question | Document |
|----------|----------|
| "How do I start?" | **[QUICK_START_LOCAL.md](./QUICK_START_LOCAL.md)** |
| "What goes where?" | **[PROJECT_REPORT.md](./PROJECT_REPORT.md)** |
| "How do I know it works?" | **[FRONTEND_BACKEND_CHECKLIST.md](./FRONTEND_BACKEND_CHECKLIST.md)** |
| "Tell me everything" | **[LOCAL_DEVELOPMENT_SETUP.md](./LOCAL_DEVELOPMENT_SETUP.md)** |
| "How do I deploy?" | **[DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md)** or **[START_HEROKU_DEPLOYMENT.md](./START_HEROKU_DEPLOYMENT.md)** |

---

## 🎉 You're All Set!

**Next step**: Follow [QUICK_START_LOCAL.md](./QUICK_START_LOCAL.md) (5 minutes)

```bash
cd d:\Github_Repos\TicketFlow
docker-compose up -d
npm run dev
```

Then visit:
- http://localhost:8000/admin (admin panel)
- http://localhost:5173 (frontend)

**Happy coding!** 💻

---

**TicketFlow - Event Ticketing Platform**  
Built with ❤️ using Django + React + Docker  
Ready for development & production 🚀

---

## 📅 Quick Timeline

| When | What |
|------|------|
| Now | Read this file (you are here) |
| Next 5 min | Follow [QUICK_START_LOCAL.md](./QUICK_START_LOCAL.md) |
| Next 10 min | Access admin & API docs |
| Next 15 min | Start frontend development |
| Later | Read [PROJECT_REPORT.md](./PROJECT_REPORT.md) for deep dive |

---

**Questions?** Check the relevant doc above. Everything is documented! ✅
