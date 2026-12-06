#!/usr/bin/env bash
set -o errexit

echo "Starting TicketFlow..."

# Run database migrations if DATABASE_URL is set
if [ -n "$DATABASE_URL" ]; then
  echo "Running database migrations..."
  python manage.py migrate --noinput
else
  echo "Warning: DATABASE_URL not set, skipping migrations"
fi

# Collect static files
echo "Collecting static files..."
python manage.py collectstatic --noinput

# Start Celery worker in the background with low memory settings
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
