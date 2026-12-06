# TicketFlow - Push Code and Deploy

## 📋 Pre-Commit Checklist

Before pushing, verify:

- [ ] Read `QUICK_FIX_CHECKLIST.md` for Render service recreation
- [ ] All files updated:
  - [x] `start.sh` - entrypoint script
  - [x] `Dockerfile` - container definition
  - [x] `render.yaml` - Render configuration
  - [x] `requirements.txt` - dependencies with dj-database-url
  - [x] `config/settings.py` - DATABASE_URL, REDIS_URL, TLS support
  - [x] `.dockerignore` - build artifacts excluded

## 🚀 Push Code to GitHub

```bash
# Navigate to project
cd d:\Github_Repos\TicketFlow

# Stage all production files
git add start.sh Dockerfile render.yaml requirements.txt config/settings.py .dockerignore

# Optional: also commit documentation
git add CURRENT_STATUS.md RENDER_DEPLOYMENT_FIX.md QUICK_FIX_CHECKLIST.md PRODUCTION_READY_SUMMARY.md DEPLOYMENT_GUIDE.md PUSH_AND_DEPLOY.md

# Commit with descriptive message
git commit -m "feat: prepare for production deployment on Render with Docker

- Add start.sh: smart entrypoint with DATABASE_URL detection
- Update Dockerfile: Python 3.11-slim, non-root user, proper CMD
- Add render.yaml: explicit Docker runtime configuration
- Update requirements.txt: add dj-database-url for DATABASE_URL parsing
- Update config/settings.py: DATABASE_URL, REDIS_URL with TLS support
- Update .dockerignore: exclude *.sqlite3 files
- Add comprehensive documentation for Render deployment

BREAKING: requires Docker service on Render (not Python service)"

# Push to main
git push origin main
```

## 🔴 → 🟢 Render Service Migration

After pushing code, you MUST recreate the Render service:

### Delete Old (Python) Service
1. Go to https://dashboard.render.com
2. Find TicketFlow service
3. Settings → Danger Zone → Delete Service
4. Wait for deletion to complete

### Create New (Docker) Service
1. Click "New +" → "Web Service"
2. Connect GitHub → Select TicketFlow repo
3. **Runtime: Docker** ⭐ (THIS IS CRITICAL)
4. Dockerfile path: `./Dockerfile`
5. Click "Create Web Service"

### Add Environment Variables
Once service created, go to Environment:

```
SECRET_KEY=run this locally:
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

DATABASE_URL=postgresql://user:password@host/database
(get from Neon dashboard)

REDIS_URL=rediss://:token@host:port
(get from Upstash dashboard - note: rediss://, not redis://)

DJANGO_DEBUG=false

DJANGO_ALLOWED_HOSTS=your-app.onrender.com

DJANGO_SECURE_SSL_REDIRECT=true

DJANGO_SESSION_COOKIE_SECURE=true

DJANGO_CSRF_COOKIE_SECURE=true
```

## ⏱️ Deployment Timeline

```
Now
├─ Delete old service (1 min)
├─ Create new Docker service (2 min)
├─ Set environment variables (2 min)
│
+5 min
├─ Render auto-deploys (GitHub connected)
├─ Fetches latest code from main branch
├─ Builds Docker image (3-5 min)
│  ├─ Installs Python 3.11-slim base
│  ├─ Installs system dependencies (libpq-dev)
│  ├─ Installs Python packages from requirements.txt
│  ├─ Copies project files
│  └─ Sets start.sh as CMD
│
+10-15 min
├─ Container starts
├─ start.sh runs:
│  ├─ Runs: python manage.py migrate --noinput
│  ├─ Runs: python manage.py collectstatic --noinput
│  ├─ Runs: celery worker with -B flag (background)
│  └─ Runs: gunicorn (foreground)
│
+15-20 min
└─ ✅ Service online at https://your-app.onrender.com
```

## 🧪 Test Deployment

Once service is live (green status in Render dashboard):

```bash
# Test homepage
curl https://your-app.onrender.com/

# Test API endpoint (adjust as needed)
curl https://your-app.onrender.com/api/

# Test static files
curl https://your-app.onrender.com/static/admin/css/base.css

# View logs in Render dashboard
# Service → Logs → watch for errors
```

## 🔍 Monitoring Logs

### Build Phase Logs
Look for:
```
Building Docker image...
Step 1/X : FROM python:3.11-slim
...
#12 pushing layers
==> Deploying...
```

### Runtime Phase Logs
Look for:
```
Starting TicketFlow...
Running database migrations...
Collecting static files...
Starting Celery worker...
Starting Gunicorn...
```

### Error Indicators
Watch for:
```
ERROR: ...
Traceback ...
ImportError ...
psycopg.OperationalError ...
```

## ✅ Success Indicators

If everything works, you should see in Render logs:
- ✅ Build completed without errors
- ✅ Container started
- ✅ Database migrations ran
- ✅ Static files collected
- ✅ Gunicorn listening on 0.0.0.0:PORT
- ✅ Website accessible at your URL

## ❌ Troubleshooting

| Problem | Solution |
|---------|----------|
| "No such file or directory" (socket) | Using old Python service. Delete & create Docker service. |
| "DATABASE_URL not set, skipping migrations" | Set DATABASE_URL in Render environment and redeploy. |
| Docker build fails | Check build logs, ensure all packages in requirements.txt are correct. |
| Static files 404 | Check "Collecting static files" in logs. Run locally: `python manage.py collectstatic`. |
| Connection to Neon fails | Test: `psql DATABASE_URL`. Verify URL format correct. |
| Connection to Upstash fails | Test: `redis-cli -u REDIS_URL`. Verify `rediss://` with TLS. |

## 📝 Important Notes

1. **Service Type is Critical**: Must be Docker, not Python. The old Python service tries to run `python manage.py runserver` which fails.

2. **BUILD PHASE**: Does NOT need DATABASE_URL (removed collectstatic from build)

3. **RUNTIME PHASE**: Needs DATABASE_URL (start.sh checks and migrates)

4. **FIRST DEPLOY**: Might see "skipping migrations" - that's OK, just redeploy after setting DATABASE_URL

5. **LOGS ARE YOUR FRIEND**: Render logs will tell you exactly what's wrong if something fails

## 🎯 Final Checklist

Before pushing:
- [ ] Read QUICK_FIX_CHECKLIST.md
- [ ] Ready to delete old Render service
- [ ] Have Neon DATABASE_URL ready
- [ ] Have Upstash REDIS_URL ready
- [ ] Generated SECRET_KEY locally
- [ ] Understand Docker vs Python service difference

After pushing:
- [ ] Delete old Python service
- [ ] Create new Docker service
- [ ] Set environment variables
- [ ] Watch build logs (3-5 min)
- [ ] Test website (should be live in 10-15 min)
- [ ] Check Celery worker in logs (should see "worker online")

## 💬 Commands Reference

```bash
# Generate SECRET_KEY
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# Test Neon connection locally
psql "postgresql://user:password@host/database"

# Test Upstash connection locally
redis-cli -u "rediss://:token@host:port"

# View local logs
tail -f logs/ticketflow.log

# Check if Celery worker is running
celery -A config inspect active

# Collect static files locally
python manage.py collectstatic --noinput
```

---

**You're ready to deploy!** 🚀

Follow the steps above, and TicketFlow will be running in production on Render with PostgreSQL (Neon), Redis (Upstash), Celery, and Gunicorn.

If anything goes wrong, check the Render logs first - they're very helpful!
