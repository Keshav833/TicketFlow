# TicketFlow Render Deployment - Critical Fix

## Problem
Your Render deployment is failing because:
1. Render is running `python manage.py runserver` instead of using the Dockerfile
2. It's trying to connect to a local PostgreSQL socket instead of using DATABASE_URL
3. The service is configured as a **Python** service, not a **Docker** service

## Solution

### Step 1: Delete Current Service and Create a New One

1. Go to your Render dashboard
2. Find your TicketFlow service
3. Click Settings → Danger Zone → Delete Service
4. Confirm deletion

### Step 2: Create a New Web Service with Docker

1. Go to Render dashboard
2. Click "New +" → "Web Service"
3. Connect your GitHub repository
4. Under "Runtime", select **Docker** (NOT Python)
5. Leave "Dockerfile path" as `./Dockerfile` (default)
6. Click "Create Web Service"

### Step 3: Set Environment Variables

Once the service is created, go to Settings → Environment and add:

**Required:**
```
SECRET_KEY=<your-random-key>
DATABASE_URL=postgresql://user:password@host/database
REDIS_URL=rediss://:token@host:port
```

**Recommended:**
```
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=your-app.onrender.com
DJANGO_SECURE_SSL_REDIRECT=true
DJANGO_SESSION_COOKIE_SECURE=true
DJANGO_CSRF_COOKIE_SECURE=true
```

### Step 4: Push Changes and Deploy

```bash
git add .
git commit -m "fix: add render.yaml and update start.sh for DATABASE_URL detection"
git push origin main
```

Render will automatically:
1. Build the Docker image
2. Set `PYTHONDONTWRITEBYTECODE=1` and `PYTHONUNBUFFERED=1`
3. Run `start.sh` as the entrypoint
4. start.sh will:
   - Run migrations (if DATABASE_URL is set)
   - Collect static files
   - Start Celery worker with Beat scheduler
   - Start Gunicorn on the PORT env var (Render sets this automatically)

## What Was Fixed

### Updated Files

**start.sh**
- Now checks if `DATABASE_URL` is set before running migrations
- Added informative logging for debugging
- Gracefully skips migrations if DATABASE_URL is missing (safe for first deployment)

**Dockerfile**
- Removed the problematic `collectstatic` during build (it now runs in start.sh at runtime)
- Build now completes without needing DATABASE_URL or SECRET_KEY
- Properly sets CMD to `./start.sh`

**render.yaml** (NEW)
- Explicitly configures Render to use Docker runtime
- Tells Render to use ./Dockerfile
- Reminder to set environment variables

## Deployment Flow

```
GitHub Push
    ↓
Render detects Docker service
    ↓
Builds Docker image using Dockerfile
    ↓
Runs container with start.sh as entrypoint
    ↓
start.sh checks DATABASE_URL
    ↓
Runs migrations (if DATABASE_URL set)
    ↓
Collects static files
    ↓
Starts Celery worker in background (-B flag for Beat)
    ↓
Starts Gunicorn in foreground on 0.0.0.0:PORT
```

## Troubleshooting

### "No such file or directory" for PostgreSQL socket
- **Cause**: SERVICE IS PYTHON-BASED, NOT DOCKER-BASED
- **Fix**: Delete service and create new Docker service (see Step 2 above)
- **Verify**: In Render dashboard, service should show "Docker" as runtime, not "Python"

### "DATABASE_URL not set, skipping migrations"
- **This is OK on first deploy** - set DATABASE_URL in Render environment and redeploy
- Migrations will run on next restart

### Static files not loading
- Check Render logs: search for "Collecting static files"
- Verify collectstatic output has no errors
- Ensure WhiteNoise middleware is in MIDDLEWARE list

### Celery worker not running
- Check logs for "Starting Celery worker"
- Verify REDIS_URL is set correctly with `rediss://` for Upstash
- Check that `-B` flag appears in logs (Beat scheduler)

### Port binding error
- Render automatically sets PORT env var (e.g., 8000)
- Gunicorn respects `${PORT:-8000}` fallback
- No manual port configuration needed

## Health Checks

Once deployed, test these:

```bash
# Test API endpoint (replace with your domain)
curl https://your-app.onrender.com/api/health/

# Check static files
curl https://your-app.onrender.com/static/admin/css/base.css

# Check Render logs
# (Render dashboard → Service → Logs)
```

## Key Differences from Original Setup

✅ **What Changed**
- Dockerfile now skips collectstatic during build
- start.sh checks DATABASE_URL before migrating
- Added start.sh logging for debugging
- Added render.yaml for explicit Docker configuration

✅ **What Stayed the Same**
- Local development unchanged (use `python manage.py runserver`)
- All Django settings work identically
- Environment variable names unchanged
- requirements.txt unchanged
- Database/Redis configuration unchanged

## Next Steps

1. Delete the Python service on Render
2. Create a new Docker service (follow Step 2)
3. Set environment variables (follow Step 3)
4. Push updated code (follow Step 4)
5. Wait 2-3 minutes for build
6. Check logs and test health endpoint

Your deployment should now succeed! 🚀
