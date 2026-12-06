FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    DJANGO_SETTINGS_MODULE=config.settings

WORKDIR /app

# Install system dependencies for psycopg2
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN groupadd --system app \
    && useradd --system --gid app --create-home app \
    && mkdir -p /app/logs /app/media /app/staticfiles \
    && chown -R app:app /app

# Install Python dependencies
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY --chown=app:app . .

# Make start.sh executable
RUN chmod +x start.sh

# Collect static files during build with a dummy SECRET_KEY
RUN SECRET_KEY=dummy-build-key python manage.py collectstatic --noinput || true

USER app

EXPOSE 8000

CMD ["./start.sh"]
