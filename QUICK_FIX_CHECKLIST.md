# TicketFlow Render Deployment - Quick Fix Checklist

## ⚠️ Current Issue
Render is running `python manage.py runserver` instead of using your Docker setup. This needs to be fixed by switching from Python service to Docker service.

## ✅ Immediate Actions (5 minutes)

### 1. Delete Old Service
- [ ] Go to https://dashboard.render.com
- [ ] Find your TicketFlow service
- [ ] Click Settings → Danger Zone → Delete Service
- [ ] Confirm deletion

### 2. Create New Docker Service
- [ ] Click "New +" → "Web Service"
- [ ] Connect your GitHub (TicketFlow repo)
- [ ] Under "Runtime", select **Docker** ⭐ (THIS IS CRITICAL)
- [ ] Dockerfile path: `./Dockerfile` (leave default)
- [ ] Click "Create Web Service"

### 3. Set Environment Variables
In Render dashboard → Service → Environment Variables:

```
SECRET_KEY=<run: python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())">

DATABASE_URL=<from Neon: postgresql://user:password@host/database>

REDIS_URL=<from Upstash: rediss://:token@host:port>

DJANGO_DEBUG=false

DJANGO_ALLOWED_HOSTS=your-app.onrender.com
```

### 4. Push Code
```bash
cd d:\Github_Repos\TicketFlow
git add .
git commit -m "fix: docker deployment configuration"
git push origin main
```

### 5. Watch Deployment
- [ ] Go to Render dashboard
- [ ] Click your service
- [ ] Watch "Logs" for build progress
- [ ] Should see:
  - `Building Docker image...`
  - `Step 1/X : FROM python:3.11-slim`
  - `...` (dependency installs)
  - `Starting TicketFlow...`
  - `Running database migrations...` (if DATABASE_URL set)
  - `Collecting static files...`
  - `Starting Celery worker...`
  - `Starting Gunicorn...`

### 6. Test
- [ ] Wait 2-3 minutes for build
- [ ] Visit `https://your-app.onrender.com`
- [ ] Check for 500 errors (might happen on first deploy, needs SECRET_KEY)
- [ ] Look at Render logs for errors

---

## 🔧 What Changed in Your Code

| File | Change | Why |
|------|--------|-----|
| `start.sh` | Added DATABASE_URL check | Build doesn't fail if DATABASE_URL not set yet |
| `Dockerfile` | Removed build-time collectstatic | Prevents build failure without DATABASE_URL |
| `render.yaml` | NEW | Tells Render to use Docker (not Python service) |

## ⚡ Files Already Production-Ready

- ✅ `requirements.txt` - All deps included (gunicorn, redis, dj-database-url, etc.)
- ✅ `config/settings.py` - DATABASE_URL and REDIS_URL support with TLS
- ✅ `.dockerignore` - Excludes build artifacts
- ✅ `config/celery.py` - Already configured for Redis
- ✅ `config/wsgi.py` - Ready for Gunicorn

## 🚨 Critical: Why Previous Deploy Failed

```
Render detected: Python service
Tried to run: python manage.py runserver
Expected: docker run .../<image>
Result: Tried to connect to local PostgreSQL socket ❌
```

**Fix**: Create Docker service instead of Python service.

## ✅ Expected Behavior After Fix

1. **Build Phase** (3-5 min)
   - Docker image builds without needing DATABASE_URL
   - All Python packages installed
   - Container ready

2. **Runtime Phase** (immediate)
   - Container starts
   - `start.sh` runs
   - If DATABASE_URL set → runs migrations
   - Collects static files → Gunicorn starts
   - Celery worker starts with Beat scheduler
   - Service online at `https://your-app.onrender.com`

## 📝 Environment Variables Needed

| Variable | From | Example |
|----------|------|---------|
| `SECRET_KEY` | Generate locally | `django-insecure-abc123...xyz` |
| `DATABASE_URL` | Neon dashboard | `postgresql://user:pass@neon.host/db` |
| `REDIS_URL` | Upstash dashboard | `rediss://:token@redis.upstash.io:38217` |
| `DJANGO_DEBUG` | Set manually | `false` |
| `DJANGO_ALLOWED_HOSTS` | Set manually | `your-app.onrender.com` |

## 🧪 Local Development (Unchanged)

```bash
# Still works exactly the same
python manage.py runserver

# In another terminal
celery -A config worker -l info -B

# Tests
pytest
```

## 📞 Need Help?

- Check Render logs for exact error
- Verify runtime is "Docker" (not Python)
- Confirm all 3 URLs in environment variables are set
- Try redeploying after setting env vars

---

**Status**: 🔴 Currently broken (Python service)
**After Fix**: 🟢 Ready for production (Docker service)

**Time to fix**: ~10 minutes
