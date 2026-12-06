# TicketFlow - Production Deployment Guide

This guide covers deploying TicketFlow to Render with PostgreSQL on Neon and Redis on Upstash.

## Files Updated for Production

### 1. **requirements.txt**
- Added `dj-database-url==2.1.0` for DATABASE_URL parsing
- Already included: `gunicorn`, `whitenoise`, `psycopg2-binary`, `redis`, `celery`

### 2. **config/settings.py**
Key production changes:
- `DEBUG` now defaults to `False` (read from `DJANGO_DEBUG` env var)
- `ALLOWED_HOSTS` includes `.onrender.com` by default
- `DATABASE_URL` support: automatically configures PostgreSQL from `DATABASE_URL` env var with:
  - Connection pooling: `conn_max_age=600`
  - SSL enforcement: `ssl_require=True`
  - Fallback to local PostgreSQL for development if `DATABASE_URL` not set
- `REDIS_URL` support: reads from env var with TLS/SSL support for `rediss://` (Upstash)
- WhiteNoise middleware: already configured for static file serving
- Static files: `STATIC_ROOT = BASE_DIR / 'staticfiles'` with compressed manifest storage
- Celery: configured with TLS support for `rediss://` connections
- Cache: uses Redis in production, in-memory for tests

### 3. **start.sh** (NEW)
Entrypoint script that:
1. Runs database migrations with `--noinput`
2. Collects static files
3. Starts Celery worker in background (with Beat scheduler enabled, `-B` flag)
   - Configured for 512MB RAM container: `--concurrency=1`, gossip/mingle disabled
4. Starts Gunicorn in foreground on `0.0.0.0:${PORT:-8000}` with 2 workers
   - Max 1000 requests per worker before restart (memory leak prevention)

### 4. **Dockerfile** (UPDATED)
- Base: `python:3.11-slim` (matches your environment)
- System dependencies: `libpq-dev` for PostgreSQL client
- Non-root user: app user for security
- Build stage: collects static files with dummy `SECRET_KEY` (safe, they're built assets)
- Entrypoint: `./start.sh`

### 5. **.dockerignore** (UPDATED)
- Added `*.sqlite3` to exclude local SQLite databases

## Render Environment Variables

Set these in Render's environment settings:

### Required
```
SECRET_KEY=<your-secret-key>  # Generate with: python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
DATABASE_URL=postgresql://user:password@host/dbname  # From Neon
REDIS_URL=rediss://:password@host:port  # From Upstash (note: rediss://, not redis://)
```

### Recommended
```
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=your-app.onrender.com
DJANGO_SECURE_SSL_REDIRECT=true
DJANGO_SESSION_COOKIE_SECURE=true
DJANGO_CSRF_COOKIE_SECURE=true
DJANGO_SECURE_HSTS_SECONDS=31536000
```

## Local Development (unchanged)

Your local setup continues to work without changes:
- `.env` file with local PostgreSQL or SQLite
- Local Redis (optional, falls back to in-memory cache)
- `DEBUG=true` by default

```bash
python manage.py runserver
celery -A config worker -l info -B
```

## Deployment Steps

1. **Prepare Neon PostgreSQL:**
   - Create a database in Neon
   - Copy the connection string (DATABASE_URL)
   - Render will auto-run migrations via `start.sh`

2. **Prepare Upstash Redis:**
   - Create a Redis database with TLS enabled
   - Copy the connection string (note: use `rediss://` for TLS)

3. **Push to GitHub:**
   ```bash
   git add .
   git commit -m "prepare for production deployment on Render"
   git push origin main
   ```

4. **Connect to Render:**
   - Create a new Web Service
   - Connect your GitHub repository
   - Set environment variables (see above)
   - Render auto-builds Docker image and deploys

## Troubleshooting

### "No module named 'dj_database_url'"
- Ensure `dj-database-url==2.1.0` is in requirements.txt ✓

### Static files not loading
- Run collectstatic locally: `python manage.py collectstatic --noinput`
- Check Render build logs for errors
- Verify `STATIC_URL` and `STATIC_ROOT` paths

### Celery tasks not running
- Check Render logs: `tail -f ~/.render/logs`
- Verify `REDIS_URL` is set correctly with `rediss://` for TLS
- Confirm Celery worker started: search logs for "worker online"

### Database connection errors
- Test locally: `export DATABASE_URL=<your-url> && python manage.py migrate`
- Verify Neon connection string format: `postgresql://user:pass@host/db`
- Check SSL certificate by connecting with `psql` command

### Memory issues with 512MB container
- Celery worker: `--concurrency=1` (already set)
- Gunicorn: `--workers 2` (already set)
- If still issues, reduce to `--workers 1` in `start.sh`

## Security Checklist

- [ ] `SECRET_KEY` is random and not in git
- [ ] `DEBUG=false` in production
- [ ] `ALLOWED_HOSTS` restricted to your domain
- [ ] `DJANGO_SECURE_SSL_REDIRECT=true`
- [ ] All sensitive env vars use Render secrets (not plaintext)
- [ ] `.env` file is in `.gitignore`
- [ ] Database user has minimal required permissions
