# TicketFlow Django Production Settings Configuration

## Overview

This document provides the exact code changes needed to configure your `config/settings.py` for production deployment on Oracle Cloud Ubuntu VPS with Caddy reverse proxy.

## ✅ Current Settings Assessment

Your `config/settings.py` is **mostly production-ready**. The following changes ensure optimal security and reliability:

---

## 1. Static Files Configuration (WhiteNoise)

### Why: Static files must be served efficiently in production

Add WhiteNoise to your `requirements.txt`:
```
whitenoise==6.6.0
```

### Update settings.py

Add WhiteNoise middleware (place it at the beginning of MIDDLEWARE list):

```python
# In config/settings.py

MIDDLEWARE = [
    'whitenoise.middleware.WhiteNoiseMiddleware',  # ← Add this first!
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
```

Configure static files:

```python
# Static files configuration
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# WhiteNoise configuration
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Cache static files for 1 year (WhiteNoise hash-based naming)
STATICFILES_DIRS = []  # Keep empty for production
```

---

## 2. Database Connection Pooling

### Why: Improves performance and prevents connection exhaustion

```python
# In config/settings.py - UPDATE existing DATABASES config

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME"),
        "USER": os.getenv("DB_USER"),
        "PASSWORD": os.getenv("DB_PASSWORD"),
        "HOST": os.getenv("DB_HOST"),
        "PORT": os.getenv("DB_PORT", "5432"),
        
        # Connection pooling (new in Django 4.1+)
        "CONN_MAX_AGE": int(os.getenv("CONN_MAX_AGE", "600")),
        
        # Additional options
        "OPTIONS": {
            "connect_timeout": 10,
            "options": "-c default_transaction_isolation=read committed",
        },
        
        # Test database configuration
        "TEST": {
            "NAME": "test_ticketflow",
            "CHARSET": "utf8",
        },
    }
}
```

---

## 3. Trusted Proxy Configuration (Caddy)

### Why: Caddy proxies requests; Django needs to trust X-Forwarded headers

```python
# In config/settings.py - ADD/UPDATE after CSRF_TRUSTED_ORIGINS

# Trust Caddy as a reverse proxy (1 proxy between client and Django)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Number of proxies between client and Django
# Set to 1 because Caddy is the only proxy
DRF_NUM_PROXIES = int(os.getenv("DRF_NUM_PROXIES", "1"))

# If behind multiple proxies (CDN + Caddy), set to 2
# DRF_NUM_PROXIES = 2
```

---

## 4. Logging Configuration (Production-Grade)

### Why: Essential for monitoring and debugging in production

Add this to `config/settings.py`:

```python
# Logging configuration for production
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {module} {process:d} {thread:d} {message}",
            "style": "{",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
        "simple": {
            "format": "{levelname} {asctime} {message}",
            "style": "{",
        },
        "json": {
            "()": "pythonjsonlogger.jsonlogger.JsonFormatter",
            "format": "%(asctime)s %(name)s %(levelname)s %(message)s",
        },
    },
    "filters": {
        "require_debug_false": {
            "()": "django.utils.log.RequireDebugFalse",
        },
        "require_debug_true": {
            "()": "django.utils.log.RequireDebugTrue",
        },
    },
    "handlers": {
        "console": {
            "level": "INFO",
            "class": "logging.StreamHandler",
            "formatter": "simple",
        },
        "file": {
            "level": "ERROR",
            "class": "logging.handlers.RotatingFileHandler",
            "filename": BASE_DIR / "logs" / "django.log",
            "maxBytes": 1024 * 1024 * 10,  # 10 MB
            "backupCount": 5,
            "formatter": "verbose",
        },
        "mail_admins": {
            "level": "ERROR",
            "filters": ["require_debug_false"],
            "class": "django.utils.log.AdminEmailHandler",
            "include_html": True,
        },
    },
    "loggers": {
        "django": {
            "handlers": ["console", "file"],
            "level": os.getenv("DJANGO_LOG_LEVEL", "INFO"),
            "propagate": False,
        },
        "django.request": {
            "handlers": ["file", "mail_admins"],
            "level": "ERROR",
            "propagate": False,
        },
        "django.db.backends": {
            "handlers": ["console"],
            "level": "DEBUG" if DEBUG else "INFO",
            "propagate": False,
        },
        "celery": {
            "handlers": ["console", "file"],
            "level": os.getenv("CELERY_LOG_LEVEL", "INFO"),
            "propagate": False,
        },
    },
}
```

Also add the optional dependency:
```bash
# Optional: For JSON logging
# pip install python-json-logger
```

---

## 5. Email Configuration for Production

### Why: Proper email sending with authentication

```python
# In config/settings.py - UPDATE existing email config

# Email configuration
if os.getenv("EMAIL_BACKEND") == "django.core.mail.backends.smtp.EmailBackend":
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = os.getenv("EMAIL_HOST")
    EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER")
    EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD")
    EMAIL_USE_TLS = _env_bool("EMAIL_USE_TLS", True)
    EMAIL_USE_SSL = _env_bool("EMAIL_USE_SSL", False)
    EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "10"))
else:
    # Fallback to console backend for testing
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "noreply@keshavchauhan.in")
SERVER_EMAIL = os.getenv("SERVER_EMAIL", "server@keshavchauhan.in")

# Admin emails (for error notifications)
ADMINS = [
    ("Your Name", "your-email@keshavchauhan.in"),
]
MANAGERS = ADMINS
```

---

## 6. Security Settings (Already Good - Verify)

Your settings already have excellent security. **Verify these are present and correct:**

```python
# These should already be in your settings.py

SECURE_SSL_REDIRECT = _env_bool("DJANGO_SECURE_SSL_REDIRECT", not DEBUG)
SESSION_COOKIE_SECURE = _env_bool("DJANGO_SESSION_COOKIE_SECURE", not DEBUG)
CSRF_COOKIE_SECURE = _env_bool("DJANGO_CSRF_COOKIE_SECURE", not DEBUG)
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SECURE_HSTS_SECONDS = int(os.getenv(
    "DJANGO_SECURE_HSTS_SECONDS",
    "31536000" if not DEBUG else "0",
))
SECURE_HSTS_INCLUDE_SUBDOMAINS = _env_bool(
    "DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS",
    not DEBUG,
)
SECURE_HSTS_PRELOAD = _env_bool("DJANGO_SECURE_HSTS_PRELOAD", not DEBUG)

# CSRF and CORS
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
```

---

## 7. Celery Configuration (Already Good - Verify)

Your Celery setup is production-ready. **Verify these settings:**

```python
# Already in your settings.py

CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", _redis_database_url(0))
CELERY_RESULT_BACKEND = os.getenv(
    "CELERY_RESULT_BACKEND",
    _redis_database_url(2),
)

# Should be False in production (enable async tasks)
CELERY_TASK_ALWAYS_EAGER = (
    os.getenv("CELERY_TASK_ALWAYS_EAGER", "").lower() in {"1", "true", "yes"}
    or IS_RUNNING_TESTS
)

CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE
```

---

## 8. Redis Configuration (Verify)

Your Redis config is excellent. **Keep this as-is:**

```python
# Already in your settings.py - VERIFY it matches

REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/1")

# For production with authentication
# REDIS_URL=redis://:password@redis:6379/1

CACHES = {
    "default": {
        "BACKEND": (
            "django.core.cache.backends.locmem.LocMemCache"
            if IS_RUNNING_TESTS
            else "django.core.cache.backends.redis.RedisCache"
        ),
        "LOCATION": (
            "ticketflow-test-cache"
            if IS_RUNNING_TESTS
            else REDIS_URL
        ),
        "OPTIONS": {} if IS_RUNNING_TESTS else {
            "socket_connect_timeout": float(
                os.getenv("REDIS_CACHE_CONNECT_TIMEOUT", "0.2")
            ),
            "socket_timeout": float(os.getenv("REDIS_CACHE_TIMEOUT", "0.2")),
            "max_connections": int(os.getenv("REDIS_CACHE_MAX_CONNECTIONS", "100")),
        },
    },
}
```

---

## 9. Create logs directory

The logging configuration expects a `logs/` directory. Create it:

```bash
# In your project root
mkdir -p logs

# Add to .gitignore
echo "logs/" >> .gitignore
```

---

## 10. Update requirements.txt

Add these packages for production:

```bash
# Production packages
gunicorn==21.2.0              # Already in your requirements
whitenoise==6.6.0             # Static files serving
psycopg[binary]==3.3.6        # PostgreSQL adapter (already there)

# Optional but recommended
python-json-logger==2.0.7     # JSON logging
sentry-sdk==1.40.1            # Error tracking (optional)
django-cors-headers==4.3.1    # CORS headers (if needed)
```

---

## 11. Environment Variable Validation

Add this to `config/settings.py` to ensure all required vars are set:

```python
# Production environment validation
if not DEBUG:
    required_env_vars = [
        "SECRET_KEY",
        "DJANGO_ALLOWED_HOSTS",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
        "DB_HOST",
        "REDIS_PASSWORD",
    ]
    
    missing_vars = [var for var in required_env_vars if not os.getenv(var)]
    if missing_vars:
        raise RuntimeError(
            f"Missing required environment variables: {', '.join(missing_vars)}"
        )
```

---

## 12. Production Settings Checklist

```bash
# Before deploying, verify:

✅ DEBUG = False
✅ SECRET_KEY is set and unique
✅ ALLOWED_HOSTS includes your domain
✅ CSRF_TRUSTED_ORIGINS is configured
✅ SECURE_SSL_REDIRECT = True
✅ SECURE_HSTS_SECONDS = 31536000
✅ Database credentials are strong
✅ REDIS_PASSWORD is set
✅ Email backend is configured
✅ WhiteNoise is installed and configured
✅ Static files will be collected
✅ Logs directory exists
✅ All environment variables in .env.production match .env.production.example
```

---

## Summary of Changes

| Setting | Current | Production Value | Why |
|---------|---------|------------------|-----|
| DEBUG | Env-based | False | Security |
| MIDDLEWARE | Current | Add WhiteNoise | Static files |
| STATIC_ROOT | None | staticfiles/ | Collect statics |
| CONN_MAX_AGE | None | 600 | Connection pooling |
| SECURE_SSL_REDIRECT | Env-based | True | Enforce HTTPS |
| CSRF_TRUSTED_ORIGINS | Env-based | Your domains | CSRF protection |
| EMAIL_BACKEND | Env-based | SMTP | Real emails |
| SECURE_PROXY_SSL_HEADER | Optional | Set for Caddy | Trust proxy headers |
| LOGGING | None | Add config | Monitor errors |

---

## Quick Setup Script

```bash
# Copy and run this to quickly set up production settings

# 1. Create logs directory
mkdir -p logs

# 2. Add to requirements.txt
echo "whitenoise==6.6.0" >> requirements.txt
echo "python-json-logger==2.0.7" >> requirements.txt  # optional

# 3. Create .env.production from example
cp .env.production.example .env.production

# 4. Edit .env.production with your actual values
# nano .env.production  # or use your editor

# 5. Update Django settings (see code above)

# 6. Collect static files (before first deploy)
# docker-compose -f docker-compose.production.yml run web python manage.py collectstatic --noinput

# 7. Run migrations
# docker-compose -f docker-compose.production.yml run web python manage.py migrate

# 8. Start containers
# docker-compose -f docker-compose.production.yml up -d
```

---

## Production Deployment Validation

After deploying, run these commands to verify:

```bash
# Check Django health
curl https://keshavchauhan.in/health/

# Check static files are served
curl -I https://keshavchauhan.in/static/admin/css/base.css

# Check API is working
curl https://keshavchauhan.in/api/

# Check HTTPS is enforced
curl -I http://keshavchauhan.in/  # Should redirect to https

# Check security headers
curl -I https://keshavchauhan.in/ | grep -i "strict-transport"
```

---

## Troubleshooting

### Static files returning 404
- Run: `python manage.py collectstatic --noinput`
- Verify STATIC_ROOT is correct
- Check WhiteNoise middleware is first in MIDDLEWARE list

### CSRF errors
- Verify DJANGO_ALLOWED_HOSTS includes your domain
- Verify CSRF_TRUSTED_ORIGINS is configured
- Check Caddy headers are correct

### Database connection errors
- Verify DB_HOST is 'db' (Docker service name)
- Check DB credentials are correct
- Verify network is correctly configured in docker-compose

### Email not sending
- Verify EMAIL_BACKEND is configured
- Check EMAIL_HOST credentials are correct
- Verify EMAIL_PORT (usually 587 for TLS)
- Test: `python manage.py shell` → `from django.core.mail import send_mail` → `send_mail(...)`

---

This configuration is production-ready for Oracle Cloud Always Free tier and standard deployments!

