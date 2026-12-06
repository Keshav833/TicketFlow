web: python manage.py migrate --noinput && gunicorn config.wsgi:application --log-file - --log-level info
worker: celery -A config worker -l info
beat: celery -A config beat -l info
