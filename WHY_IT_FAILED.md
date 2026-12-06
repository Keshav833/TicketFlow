# Why Your Render Deployment Failed (And How to Fix It)

## The Error You Saw

```
Traceback (most recent call last):
  ...
  psycopg.OperationalError: connection is bad: connection to server on socket 
  "/var/run/postgresql/.s.PGSQL.5432" failed: No such file or directory
```

This error says: "I'm trying to connect to a PostgreSQL server on this machine's local socket, but there's no PostgreSQL running here."

## Why This Happened

### Root Cause: Wrong Service Type

Your Render service was configured as a **Python service**, not a **Docker service**.

**Python Service** does this:
```
GitHub push → Render detects Python app
           → Automatically runs: python manage.py runserver
           → Tries to connect to local PostgreSQL
           → Fails because there's no local database ❌
```

**Docker Service** does this:
```
GitHub push → Render detects Dockerfile
           → Builds Docker image
           → Runs image with start.sh entrypoint
           → start.sh checks for DATABASE_URL in environment
           → Uses Neon PostgreSQL from environment
           → Success ✅
```

## Why Render Tried `runserver`

When you created the service, Render detected a Python project and automatically assumed:
- Language: Python
- Framework: Django
- Default command: `python manage.py runserver`

It never read your Dockerfile or start.sh because it thought it was a simple Python app.

## The Old Dockerfile Was Wrong Too

Your old Dockerfile had:
```dockerfile
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000", "--noreload"]
```

Even if Render had used the Dockerfile, this command:
1. ❌ Runs development server (not production-safe)
2. ❌ Requires local database connection
3. ❌ Doesn't start Celery workers
4. ❌ Not suitable for production

## What We Fixed

### 1. Removed `runserver` from Dockerfile
**Before:**
```dockerfile
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000", "--noreload"]
```

**After:**
```dockerfile
CMD ["./start.sh"]
```

Now it runs the production-ready start.sh script.

### 2. Created `start.sh` with Smart Database Handling
**Key insight:** Build doesn't need DATABASE_URL, but runtime does.

```bash
# Check if DATABASE_URL is set
if [ -n "$DATABASE_URL" ]; then
  echo "Running database migrations..."
  python manage.py migrate --noinput
else
  echo "Warning: DATABASE_URL not set, skipping migrations"
fi

# Then start Gunicorn (production server)
exec gunicorn config.wsgi:application ...
```

This means:
- Build phase: Doesn't fail if DATABASE_URL not set
- Runtime phase: Uses DATABASE_URL from environment
- Safe to deploy even before setting all env vars

### 3. Updated Django Settings for Environment Variables
**Before:**
```python
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME"),           # Individual env vars
        "USER": os.getenv("DB_USER"),
        "PASSWORD": os.getenv("DB_PASSWORD"),
        "HOST": os.getenv("DB_HOST"),
        "PORT": os.getenv("DB_PORT", "5432"),
    }
}
```

**After:**
```python
if os.getenv("DATABASE_URL"):
    DATABASES = {
        "default": dj_database_url.config(
            default=os.getenv("DATABASE_URL"),  # Single Neon URL
            conn_max_age=600,                   # Connection pooling
            conn_health_checks=True,
            ssl_require=True,                   # Force SSL/TLS
        )
    }
else:
    # Fallback for local development
    DATABASES = {...}
```

This means:
- Production: Use single DATABASE_URL from Render environment
- Local: Use individual DB_* env vars from .env
- Both work without conflicts

### 4. Added Upstash Redis TLS Support

**Before:**
```python
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/1")
# No TLS support
```

**After:**
```python
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/1")
_is_redis_tls = REDIS_URL.startswith("rediss://")

if _is_redis_tls:
    CELERY_BROKER_USE_SSL = {"ssl_cert_reqs": "none"}
    CELERY_REDIS_BACKEND_USE_SSL = {"ssl_cert_reqs": "none"}
```

Upstash uses `rediss://` (with TLS) instead of `redis://`. Now we detect it automatically.

### 5. Created `render.yaml` to Explicitly Tell Render to Use Docker

**What it does:**
```yaml
services:
  - type: web
    name: ticketflow
    runtime: docker                # ← THIS is the critical line
    dockerfilePath: ./Dockerfile
```

This tells Render: "Hey, this is a Docker service, use the Dockerfile, not Python defaults."

## Why the Previous Attempt Failed

```
Render: "I see a Python project"
Render: "Let me run python manage.py runserver"
Render: "Django is trying to connect to database..."
Django: "I need to check DATABASE_URL"
os.getenv("DATABASE_URL"): None
Django: "No DATABASE_URL, trying local PostgreSQL"
psycopg: "Trying socket /var/run/postgresql/.s.PGSQL.5432"
psycopg: "Socket doesn't exist!"
Result: ❌ CRASH
```

## Why the Fix Works

```
Render: "I see a Docker service"
Render: "Let me build the Docker image"
Build: "Installing Python, dependencies, copying files..."
Build: "No DATABASE_URL needed, just copying static code"
Build: "✅ Image ready"
Render: "Let me run the container with start.sh"
start.sh: "Is DATABASE_URL set?"
os.getenv("DATABASE_URL"): "postgresql://user:pass@neon.host/db"
start.sh: "Yes! Running migrations..."
Django: "Connecting to Neon PostgreSQL via DATABASE_URL"
Neon: "✅ Connection successful"
Migrations: "✅ Done"
start.sh: "Starting Gunicorn..."
Gunicorn: "✅ Listening on 0.0.0.0:PORT"
Result: ✅ SUCCESS
```

## The Service Type Difference Explained

| Aspect | Python Service | Docker Service |
|--------|----------------|----------------|
| Detection | Auto-detects Python | Looks for Dockerfile |
| Build | pip install requirements.txt | docker build (no code run) |
| Environment | Limited env var support | Full Docker env support |
| Startup Command | Auto `runserver` | Uses Dockerfile CMD |
| Local Connection | Tries localhost | Uses environment URLs |
| Production-Ready | No (dev server) | Yes (custom command) |
| Free Tier | 512MB RAM | 512MB RAM |

## Why We Also Fixed These Things

### 1. Removed build-time `collectstatic`
**Old Dockerfile:**
```dockerfile
RUN SECRET_KEY=dummy-build-key python manage.py collectstatic --noinput || true
```

**Problem:** This tries to import Django settings during build, which might connect to database.

**Solution:** Moved to start.sh, runs at runtime when env vars are available.

### 2. Added `dj-database-url` to requirements.txt
**Why:** `dj-database_url.config()` parses DATABASE_URL into Django database config.

Instead of:
```python
DATABASE_URL = "postgresql://user:pass@host/db"
```

We get:
```python
{
    'ENGINE': 'django.db.backends.postgresql',
    'NAME': 'db',
    'USER': 'user',
    'PASSWORD': 'pass',
    'HOST': 'host',
    'PORT': 5432,
    'ATOMIC_REQUESTS': False,
    'AUTOCOMMIT': True,
    'CONN_MAX_AGE': 600,
    'OPTIONS': {},
    'TIME_ZONE': None,
    'TEST': {},
}
```

### 3. Free-Tier Optimizations
```bash
# In start.sh:
celery -A config worker \
  --concurrency=1          # 1 worker process (512MB friendly)
  --without-gossip         # Disable Redis gossip (uses less bandwidth)
  --without-mingle         # Disable pool synchronization
  -B &                     # Enable Beat scheduler

gunicorn \
  --workers 2              # 2 Gunicorn workers (can reduce to 1)
  --max-requests 1000      # Restart worker every 1000 requests (memory leak prevention)
```

## Summary of Root Cause

| Level | Problem | Solution |
|-------|---------|----------|
| **Service Type** | Python instead of Docker | Delete service, create Docker service |
| **Startup Command** | `runserver` instead of custom | Use start.sh as CMD |
| **Database Config** | Individual env vars | Use DATABASE_URL |
| **TLS Support** | No rediss:// support | Auto-detect with _is_redis_tls |
| **Build Phase** | Tries to import Django | Move collectstatic to runtime |
| **Documentation** | No clear Render config | Add render.yaml and docs |

## Key Lesson

**Don't confuse service types.**

If you need custom startup commands (Celery + Gunicorn), you MUST use Docker service, not Python service. Python service is only for simple `runserver` or Gunicorn-only apps.

---

**Now you understand why it failed and why the fix works.** 🎯

The code was always correct. It was just being run with the wrong service type on Render.

**The fix: Use Docker service. The end.** ✅
