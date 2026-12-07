
#!/usr/bin/env bash

set -o errexit

echo "Starting TicketFlow..."

# Check database configuration
echo "Checking database configuration..."

if [ -z "$DATABASE_URL" ]; then
    echo "ERROR: DATABASE_URL is missing!"
    exit 1
fi

echo "DATABASE_URL is configured."


# Database migration diagnostics
echo "=================================="
echo "CHECKING DATABASE MIGRATIONS"
echo "=================================="

echo "Step 1: Current bookings migration status"
python manage.py showmigrations bookings --verbosity 2

echo "Step 2: Checking pending migrations"
python manage.py migrate --plan

echo "Step 3: Applying migrations"
python manage.py migrate --noinput --verbosity 2

echo "Step 4: Verifying migrations after application"
python manage.py showmigrations bookings --verbosity 2

echo "=================================="
echo "DATABASE MIGRATION CHECK COMPLETED"
echo "=================================="


# Collect static files
echo "Collecting static files..."
python manage.py collectstatic --noinput

# Start Celery worker in the background
echo "Starting Celery worker..."
celery -A config worker \
  --loglevel=info \
  --concurrency=1 \
  --without-gossip \
  --without-mingle \
  -B &

CELERY_PID=$!

# Start Gunicorn in the foreground
echo "Starting Gunicorn..."
exec gunicorn config.wsgi:application \
  --bind 0.0.0.0:${PORT:-8000} \
  --workers 2 \
  --worker-class sync \
  --max-requests 1000 \
  --max-requests-jitter 100 \
  --timeout 60 \
  --access-logfile - \
  --error-logfile -
