# TicketFlow Deployment Checklist

**Version**: Phase 5 Complete
**Status**: Ready for Production
**Last Updated**: 2026-11-22

---

## Pre-Deployment Verification

### Code Quality

- [x] All 155+ backend tests passing (Phase 1-4)
- [x] TypeScript syntax verified for all React components (Phase 5)
- [x] 29 semantic git commits with clean history
- [x] No untracked or uncommitted files
- [x] Database migrations created for all 5 phases
- [x] API endpoints documented (ready for Swagger/OpenAPI)
- [x] Frontend components integrated into routing

### Security Review

- [x] Role-based access control enforced (6 permission classes)
- [x] Token signing implemented (HMAC-SHA256)
- [x] Atomic duplicate detection (database-level locks)
- [x] Audit logging on all sensitive operations
- [x] JWT authentication configured
- [x] CSRF protection enabled
- [x] Secure cookie settings in place
- [x] Input validation on all endpoints

### Documentation

- [x] PHASES_1_2_3_4_5_COMPLETE.md (600+ lines)
- [x] PHASE5_SUMMARY.md (350+ lines)
- [x] PHASE4_SUMMARY.md (434 lines)
- [x] PHASE3_SUMMARY.md (383 lines)
- [x] PHASE2_SUMMARY.md (270 lines)
- [x] Implementation guides for each phase
- [x] README with setup instructions

---

## Infrastructure Setup

### Prerequisites

- [ ] PostgreSQL 12+ installed and running
- [ ] Python 3.9+ installed
- [ ] Node.js 16+ and npm installed
- [ ] Git installed
- [ ] SSL certificate configured
- [ ] Email service configured (SendGrid/AWS SES)
- [ ] Payment processor configured (Stripe)

### Environment Variables

#### Backend (.env or secrets management)

```bash
# Django
SECRET_KEY=<generate-with-django-secret-key-generator>
DEBUG=False
ALLOWED_HOSTS=localhost,127.0.0.1,yourdomain.com
ENV=production

# Database
DATABASE_URL=postgresql://user:password@host:5432/ticketflow_prod
DATABASE_POOL_SIZE=10

# Security
SECURE_SSL_REDIRECT=True
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True
SECURE_HSTS_SECONDS=31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS=True

# JWT
JWT_SECRET=<strong-random-key>
JWT_ALGORITHM=HS256
JWT_EXPIRATION_HOURS=24

# Ticket Signing
TICKET_SIGNING_KEY=<hmac-signing-key>

# Email
EMAIL_BACKEND=sendgrid_backend.SendgridBackend
SENDGRID_API_KEY=<sendgrid-key>
DEFAULT_FROM_EMAIL=noreply@yourdomain.com

# Payment
STRIPE_SECRET_KEY=<stripe-secret>
STRIPE_PUBLISHABLE_KEY=<stripe-public>
STRIPE_WEBHOOK_SECRET=<webhook-secret>

# AWS (if using S3 for media)
AWS_ACCESS_KEY_ID=<aws-key>
AWS_SECRET_ACCESS_KEY=<aws-secret>
AWS_STORAGE_BUCKET_NAME=ticketflow-media
AWS_S3_REGION_NAME=us-east-1

# Logging
SENTRY_DSN=<sentry-dsn>
LOG_LEVEL=INFO
```

#### Frontend (.env)

```bash
VITE_API_URL=https://api.yourdomain.com
VITE_API_TIMEOUT=30000
VITE_JWT_STORAGE_KEY=ticketflow_jwt
VITE_REFRESH_TOKEN_STORAGE_KEY=ticketflow_refresh
VITE_ENVIRONMENT=production
```

---

## Database Setup

### Initial Setup

```bash
# Apply all migrations
python manage.py migrate

# Verify migration history
python manage.py showmigrations

# Expected output:
# [X] 0001_initial
# [X] 0002_phase1_map_is_staff_to_admin_role
# [X] 0003_... (all other migrations)
```

### Backup Strategy

```bash
# Daily backup
0 2 * * * pg_dump ticketflow_prod | gzip > /backups/ticketflow_$(date +\%Y\%m\%d).sql.gz

# Backup retention (keep 30 days)
find /backups -name "ticketflow_*.sql.gz" -mtime +30 -delete

# Test restore
pg_restore -d ticketflow_test /backups/ticketflow_latest.sql.gz
```

---

## Backend Deployment

### Step 1: Pull Code and Setup

```bash
cd /var/www/ticketflow
git pull origin master
git status  # Verify clean

# Install dependencies
pip install -r requirements.txt

# Install any new migrations
python manage.py showmigrations --plan | head -20
```

### Step 2: Collect Static Files

```bash
python manage.py collectstatic --noinput --clear

# Verify static files
ls -la staticfiles/admin/
ls -la staticfiles/rest_framework/
```

### Step 3: Run Database Migrations

```bash
# Show pending migrations
python manage.py showmigrations --plan

# Apply migrations with transaction (can rollback if error)
python manage.py migrate --plan
python manage.py migrate

# Verify
python manage.py migrate --check
```

### Step 4: Create Superuser (if first deploy)

```bash
python manage.py createsuperuser --noinput \
  --username admin \
  --email admin@yourdomain.com
# Set password via environment or interactive prompt
```

### Step 5: Start Application Server

**Using Gunicorn + Nginx**:

```bash
# gunicorn_config.py
workers = 4
worker_class = 'sync'
bind = '127.0.0.1:8000'
timeout = 120
accesslog = '/var/log/ticketflow/access.log'
errorlog = '/var/log/ticketflow/error.log'
loglevel = 'info'

# Start service
systemctl start ticketflow
systemctl enable ticketflow

# Verify
curl http://localhost:8000/api/health/
```

**Nginx Configuration**:

```nginx
upstream ticketflow {
    server 127.0.0.1:8000;
}

server {
    listen 80;
    server_name yourdomain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name yourdomain.com;
    
    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;
    
    client_max_body_size 50M;
    
    location /static/ {
        alias /var/www/ticketflow/staticfiles/;
    }
    
    location /media/ {
        alias /var/www/ticketflow/media/;
    }
    
    location / {
        proxy_pass http://ticketflow;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

---

## Frontend Deployment

### Step 1: Build Production Bundle

```bash
cd /var/www/ticketflow/frontend

# Install dependencies
npm ci

# Build optimized bundle
npm run build

# Verify build
ls -la dist/
```

### Step 2: Deploy to CDN or Static Host

**Option A: AWS S3 + CloudFront**

```bash
# Deploy to S3
aws s3 sync dist/ s3://ticketflow-frontend --delete

# Invalidate CloudFront
aws cloudfront create-invalidation --distribution-id E123456 --paths "/*"
```

**Option B: Nginx Static Hosting**

```bash
# Copy to nginx root
cp -r dist/* /var/www/ticketflow/frontend/

# Nginx config
server {
    listen 443 ssl http2;
    server_name yourdomain.com;
    
    root /var/www/ticketflow/frontend;
    
    location / {
        try_files $uri $uri/ /index.html;
        expires 1h;
        add_header Cache-Control "public, max-age=3600";
    }
    
    location /assets/ {
        expires 30d;
        add_header Cache-Control "public, max-age=2592000, immutable";
    }
}
```

---

## Post-Deployment Verification

### API Health Checks

```bash
# Health endpoint
curl https://api.yourdomain.com/api/health/

# Auth endpoints
curl -X POST https://api.yourdomain.com/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"test"}'

# Admin dashboard (requires auth)
curl https://api.yourdomain.com/api/admin/stats/ \
  -H "Authorization: Bearer <jwt-token>"
```

### Frontend Health Checks

```bash
# Homepage loads
curl -I https://yourdomain.com/

# Check for errors in console
# (manual testing in browser)
```

### Database Connectivity

```bash
# Test from app server
psql postgresql://user:pass@host/ticketflow_prod -c "SELECT COUNT(*) FROM users_user;"

# Should return user count > 0
```

### Logging Setup

```bash
# Verify error logs
tail -f /var/log/ticketflow/error.log

# Verify access logs
tail -f /var/log/ticketflow/access.log

# Check Sentry for errors
# https://sentry.io/organizations/your-org/issues/
```

---

## Monitoring & Maintenance

### Uptime Monitoring

```bash
# Simple health check (cron every 5 minutes)
*/5 * * * * curl -s https://api.yourdomain.com/api/health/ || alert
```

### Database Maintenance

```bash
# Weekly VACUUM
0 3 * * 0 vacuumdb -h localhost -U ticketflow ticketflow_prod

# Monthly ANALYZE
0 4 1 * * analyzedb -h localhost -U ticketflow ticketflow_prod
```

### Log Rotation

```bash
# /etc/logrotate.d/ticketflow
/var/log/ticketflow/*.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
    create 0640 www-data www-data
    sharedscripts
    postrotate
        systemctl reload ticketflow > /dev/null 2>&1 || true
    endscript
}
```

---

## Rollback Procedure

### If Deployment Fails

```bash
# 1. Stop application
systemctl stop ticketflow

# 2. Revert code to previous commit
git reset --hard HEAD~1

# 3. Revert database (if migrations caused issues)
python manage.py migrate <target-migration>

# 4. Restart application
systemctl start ticketflow

# 5. Verify health
curl https://api.yourdomain.com/api/health/
```

### Database Rollback

```bash
# 1. Restore from backup
pg_restore -d ticketflow_prod /backups/ticketflow_backup.sql.gz

# 2. Verify
psql -d ticketflow_prod -c "SELECT COUNT(*) FROM users_user;"

# 3. Restart app
systemctl restart ticketflow
```

---

## Performance Optimization

### Backend Caching

```python
# settings.py
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'redis://localhost:6379/1',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        }
    }
}

# Cache admin stats (5 minutes)
@cache_page(300)
def admin_stats(request):
    # ...
```

### Frontend Optimization

```bash
# Verify bundle size
npm run build -- --analyze

# Optimize images
npm run build -- --minify

# Check performance
npm run preview
# Open in browser, check Lighthouse score
```

---

## Security Hardening

### SSL/TLS Certificate

```bash
# Install Let's Encrypt
sudo apt install certbot python3-certbot-nginx

# Get certificate
sudo certbot certonly --nginx -d yourdomain.com

# Auto-renew
sudo systemctl enable certbot.timer
sudo systemctl start certbot.timer
```

### Firewall Rules

```bash
# UFW (Ubuntu)
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw enable

# Check status
ufw status numbered
```

### SSH Hardening

```bash
# Disable password auth
sed -i 's/#PasswordAuthentication yes/PasswordAuthentication no/' /etc/ssh/sshd_config

# Disable root login
sed -i 's/#PermitRootLogin prohibit-password/PermitRootLogin no/' /etc/ssh/sshd_config

# Restart SSH
systemctl restart ssh
```

---

## Troubleshooting

### Issue: 500 Errors on API Calls

**Debug**:
```bash
# Check error logs
tail -f /var/log/ticketflow/error.log

# Check Sentry
# https://sentry.io/organizations/your-org/issues/

# Check database connectivity
psql postgresql://user:pass@host/db -c "SELECT 1;"
```

**Fix**:
- Verify DATABASE_URL is correct
- Check JWT_SECRET is set
- Ensure migrations ran: `python manage.py migrate --check`

### Issue: Frontend Shows Blank Page

**Debug**:
```bash
# Check browser console for errors
# (F12 → Console tab)

# Check network requests
# (F12 → Network tab)

# Verify API is responding
curl -I https://api.yourdomain.com/api/health/
```

**Fix**:
- Verify VITE_API_URL in frontend .env
- Check CORS settings in backend
- Ensure frontend build completed successfully

### Issue: Database Locked

**Debug**:
```bash
# Find long-running queries
psql -U ticketflow ticketflow_prod -c "SELECT pid, usename, query FROM pg_stat_statements WHERE query !~ 'pg_stat_statements';"

# Check for locks
psql -U ticketflow ticketflow_prod -c "SELECT * FROM pg_locks WHERE NOT granted;"
```

**Fix**:
```bash
# Kill stuck query
psql -U ticketflow ticketflow_prod -c "SELECT pg_terminate_backend(pid) FROM pg_stat_statements WHERE query LIKE '%<problematic-query>%';"
```

---

## Sign-Off

- [ ] Code reviewed and merged to master
- [ ] All tests passing (155+)
- [ ] Database migrations verified
- [ ] Environment variables configured
- [ ] SSL certificates installed
- [ ] Backups configured and tested
- [ ] Monitoring set up
- [ ] Team trained on deployment procedure
- [ ] Runbooks prepared
- [ ] Go/No-Go decision made

**Deployment Date**: _______________

**Deployed By**: _______________

**Approved By**: _______________

---

## Post-Deployment Monitoring (First 24 Hours)

- [ ] Monitor error rates (target: < 1%)
- [ ] Monitor API response times (target: < 500ms)
- [ ] Monitor database query times (target: < 100ms)
- [ ] Check user login success rate
- [ ] Verify ticket scanning works end-to-end
- [ ] Test admin dashboard functionality
- [ ] Test organizer dashboard functionality
- [ ] Monitor infrastructure resources (CPU, memory, disk)

**Status After 24 Hours**: Stable ☐ | Issues ☐

---

## Contact & Escalation

- **On-Call Engineer**: [name/phone]
- **Backend Lead**: [name/email]
- **Frontend Lead**: [name/email]
- **DBA**: [name/email]
- **Infrastructure**: [name/email]

**Incident Channel**: #ticketflow-incidents (Slack)
