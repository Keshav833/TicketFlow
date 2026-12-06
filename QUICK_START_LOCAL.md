# TicketFlow - 5-Minute Quick Start

## Prerequisites

- ✅ Docker Desktop installed
- ✅ Git installed
- ✅ Project cloned at `d:\Github_Repos\TicketFlow`

## 🚀 Start Full Stack (All-in-One Command)

```bash
cd d:\Github_Repos\TicketFlow

# Start all services (backend, database, cache, jobs)
docker-compose up -d

# Wait 30 seconds for services to initialize...
# Then check status
docker-compose ps
```

**Expected Output** (all should show `healthy` or `up`):
```
NAME                COMMAND                SERVICE   STATUS
ticketflow-db-1     postgres               db        healthy
ticketflow-redis-1  redis-server           redis     healthy  
ticketflow-web-1    python manage.py...    web       healthy
ticketflow-worker-1 celery worker          worker    up
ticketflow-beat-1   celery beat            beat      up
```

## ✅ Setup Database (1 Minute)

```bash
# Run migrations
docker-compose exec web python manage.py migrate

# Create admin user
docker-compose exec web python manage.py createsuperuser

# When prompted:
# Username: admin
# Email: admin@example.com
# Password: password123 (or your choice)
```

## 🌐 Access Services

| Service | URL | Purpose |
|---------|-----|---------|
| **Admin Panel** | http://localhost:8000/admin | Login with credentials above |
| **API Docs** | http://localhost:8000/api/docs/ | Interactive API documentation |
| **Frontend** | http://localhost:5173 | React app (start separately) |

## 🎨 Start Frontend (Separate Terminal)

```bash
cd d:\Github_Repos\TicketFlow\frontend

# Install dependencies (first time only)
npm install

# Start development server
npm run dev
```

**Access at**: http://localhost:5173

## 🧪 Test Everything Works

```bash
# Test backend API
curl http://localhost:8000/api/health/

# Test database connection
docker-compose exec web python manage.py shell
# In shell: from django.db import connection; connection.ensure_connection(); print("OK")

# View all logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f web          # Backend
docker-compose logs -f worker       # Celery worker
docker-compose logs -f beat         # Celery scheduler
```

## 📝 Key API Endpoints to Test

```bash
# Get JWT token (testing)
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"password123"}'

# List events
curl http://localhost:8000/api/events/

# Interactive Swagger UI
# Open: http://localhost:8000/api/docs/
```

## 🛑 Stop Everything

```bash
# Stop all services
docker-compose down

# Stop and remove all data (WARNING: deletes database!)
docker-compose down -v

# Stop specific service
docker-compose stop web
docker-compose restart web
```

## 📊 Check Status Anytime

```bash
# See all running services
docker-compose ps

# View real-time logs
docker-compose logs -f

# Check specific service health
docker-compose exec web python manage.py migrate --plan
```

## 🔧 Common Tasks

### Run Tests
```bash
docker-compose exec web pytest
```

### Access Django Shell
```bash
docker-compose exec web python manage.py shell
```

### Access PostgreSQL CLI
```bash
docker-compose exec db psql -U ticketflow -d ticketflow
```

### Access Redis CLI
```bash
docker-compose exec redis redis-cli
```

### Create Sample Data
```bash
docker-compose exec web python manage.py shell < seed.py
```

### View Environment Variables
```bash
cat .env
```

## 🐛 Troubleshooting

### Services won't start?
```bash
# Rebuild containers
docker-compose build --no-cache
docker-compose up -d

# Check logs
docker-compose logs -f
```

### Port already in use?
```bash
# Stop all Docker containers
docker-compose down

# Or use different port
PORT=8001 docker-compose up -d
```

### Database connection error?
```bash
# Wait a bit longer and check health
docker-compose ps

# Restart database service
docker-compose restart db

# Check database logs
docker-compose logs db
```

### Frontend not loading?
```bash
# Kill any process on port 5173
# Windows: Get-Process -Id (Get-NetTCPConnection -LocalPort 5173).OwningProcess | Stop-Process -Force
# macOS/Linux: lsof -ti:5173 | xargs kill -9

# Restart frontend
cd frontend
npm run dev
```

## 📚 Next Steps

1. **Explore Admin Panel**: http://localhost:8000/admin
   - Create events, venues, and seats
   
2. **Try API Docs**: http://localhost:8000/api/docs/
   - Test endpoints interactively
   
3. **Frontend Development**: http://localhost:5173
   - Make changes and see hot reload
   
4. **Read Full Documentation**: 
   - See `LOCAL_DEVELOPMENT_SETUP.md` for detailed guide
   - See `PROJECT_REPORT.md` for architecture overview

## 💡 Development Tips

- **Auto Reload**: Changes to Python files auto-reload (no restart needed)
- **Logs**: Check `docker-compose logs -f` to see what's happening
- **Database**: Use `docker-compose exec web python manage.py shell` to debug
- **Frontend**: Vite auto-reloads when you save files
- **Email**: Check console backend output in `docker-compose logs web`

## 🎯 Common First Tasks

1. **Create an event**
   ```bash
   docker-compose exec web python manage.py shell
   # Then create events/venues/seats
   ```

2. **Login to admin**
   - Visit http://localhost:8000/admin
   - Use superuser credentials you created

3. **Test booking flow**
   - Frontend: Select event and seats
   - Confirm order
   - Test payment with Razorpay test card: 4111 1111 1111 1111

4. **Check background jobs**
   - View Celery worker logs: `docker-compose logs worker`
   - View Celery beat logs: `docker-compose logs beat`

---

## ⚡ One-Liner Status Check

```bash
docker-compose ps && docker-compose exec web python -c "import django; django.setup(); from django.db import connection; connection.ensure_connection(); print('✅ All services healthy')"
```

## 📞 Still Need Help?

See full documentation:
- `LOCAL_DEVELOPMENT_SETUP.md` - Complete setup guide
- `PROJECT_REPORT.md` - Architecture & components
- `README.md` - Project overview

---

**You're all set!** 🚀 Backend and database are running.

**Next**: Start frontend with `npm run dev` and visit http://localhost:5173
