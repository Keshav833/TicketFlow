# TicketFlow Heroku Deployment - Complete Step-by-Step Guide

## Overview
This guide will deploy TicketFlow to Heroku in **30-45 minutes**, giving you a live URL like:
```
https://ticketflow-keshav.herokuapp.com
```

## Prerequisites Checklist

- [ ] Git installed and configured
- [ ] Heroku account created (https://www.heroku.com)
- [ ] Heroku CLI installed
- [ ] Credit card added to Heroku account (for paid add-ons)
- [ ] GitHub account (optional, for easier deployments)
- [ ] TicketFlow project ready

---

## Step 1: Install Heroku CLI

### Windows (PowerShell as Administrator)

```powershell
# Using Chocolatey
choco install heroku-cli

# Or download from: https://devcenter.heroku.com/articles/heroku-cli

# Verify installation
heroku --version
# Output: heroku/7.x.x

# If not in PATH, add it manually
```

### macOS

```bash
# Using Homebrew
brew tap heroku/brew && brew install heroku

# Or download from Heroku website

# Verify
heroku --version
```

### Linux (Ubuntu)

```bash
# Using snap
sudo snap install heroku --classic

# Or via apt
curl https://cli-assets.heroku.com/install.sh | sh

# Verify
heroku --version
```

---

## Step 2: Login to Heroku

```bash
# From PowerShell / Terminal
heroku login

# Browser will open automatically
# Login with your Heroku credentials
# You'll see: "Logged in as your-email@example.com"

# Verify login
heroku auth:whoami
# Output: your-email@example.com
```

---

## Step 3: Create Heroku App

```bash
# Navigate to project directory
cd d:\Github_Repos\TicketFlow  # Windows
cd ~/projects/TicketFlow       # macOS/Linux

# Create Heroku app
heroku create ticketflow-keshav

# Output:
# Creating app... done, ⬢ ticketflow-keshav
# https://ticketflow-keshav.herokuapp.com/ | https://git.heroku.com/ticketflow-keshav.git

# Your live URL: https://ticketflow-keshav.herokuapp.com/

# Add Heroku remote
git remote add heroku https://git.heroku.com/ticketflow-keshav.git

# Verify remote
git remote -v
# Should show:
# heroku   https://git.heroku.com/ticketflow-keshav.git (fetch)
# heroku   https://git.heroku.com/ticketflow-keshav.git (push)
```

**Note:** Replace `ticketflow-keshav` with your preferred app name (must be unique across Heroku)

---

## Step 4: Create Procfile

```bash
# Create Procfile in project root
# Windows (PowerShell)
@'
web: python manage.py migrate --noinput && gunicorn config.wsgi:application --log-file - --log-level info
worker: celery -A config worker -l info
beat: celery -A config beat -l info
'@ | Out-File -Encoding UTF8 Procfile

# macOS/Linux
cat > Procfile << 'EOF'
web: python manage.py migrate --noinput && gunicorn config.wsgi:application --log-file - --log-level info
worker: celery -A config worker -l info
beat: celery -A config beat -l info
EOF

# Verify file created
cat Procfile
```

---

## Step 5: Create .env.production File

```bash
# Create production environment file
cat > .env.production << 'EOF'
# Django
SECRET_KEY=your-secret-key-will-be-set-below
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=ticketflow-keshav.herokuapp.com

# Production security
DJANGO_SECURE_SSL_REDIRECT=1
SESSION_COOKIE_SECURE=1
CSRF_COOKIE_SECURE=1
SECURE_HSTS_SECONDS=31536000

# Razorpay (Test Mode)
RAZORPAY_KEY_ID=rzp_test_your_key_id
RAZORPAY_KEY_SECRET=your_razorpay_secret
RAZORPAY_WEBHOOK_SECRET=your_webhook_secret

# Email (Console backend for now)
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
DEFAULT_FROM_EMAIL=noreply@ticketflow.com

# Optional: SendGrid for real emails
# SENDGRID_API_KEY=your_sendgrid_api_key
# EMAIL_BACKEND=sendgrid_backend.SendgridBackend
EOF
```

---

## Step 6: Generate SECRET_KEY

```bash
# Generate a secure random key
python

# In Python shell:
from django.core.management.utils import get_random_secret_key
print(get_random_secret_key())

# Copy the output (looks like: )a!0$ov#@-6w2_q9i*8kf6!q@&p#@&*q9i*8kf6!q@&p#)
# Exit Python
exit()
```

---

## Step 7: Set Heroku Config Variables (Environment Variables)

```bash
# Set SECRET_KEY (paste the key you generated)
heroku config:set SECRET_KEY='your-secret-key-here' --app ticketflow-keshav

# Set Django debug to false
heroku config:set DJANGO_DEBUG=0 --app ticketflow-keshav

# Set allowed hosts
heroku config:set DJANGO_ALLOWED_HOSTS='ticketflow-keshav.herokuapp.com' --app ticketflow-keshav

# Set Razorpay credentials (use test keys for now)
heroku config:set RAZORPAY_KEY_ID='rzp_test_your_key_id' --app ticketflow-keshav
heroku config:set RAZORPAY_KEY_SECRET='your_razorpay_secret' --app ticketflow-keshav

# Set security headers
heroku config:set DJANGO_SECURE_SSL_REDIRECT=1 --app ticketflow-keshav
heroku config:set SESSION_COOKIE_SECURE=1 --app ticketflow-keshav
heroku config:set CSRF_COOKIE_SECURE=1 --app ticketflow-keshav

# Verify all config vars
heroku config --app ticketflow-keshav

# Output should show all variables set
```

---

## Step 8: Add Heroku Add-ons (PostgreSQL & Redis)

### Add PostgreSQL Database

```bash
# Add PostgreSQL (Hobby plan - free)
heroku addons:create heroku-postgresql:hobby-dev --app ticketflow-keshav

# Output:
# Creating heroku-postgresql:hobby-dev on ticketflow-keshav... done
# Database has been created and will be available in 3 minutes.
# DATABASE_URL added to config vars.

# This automatically sets DATABASE_URL in Heroku config
# Verify
heroku config --app ticketflow-keshav | grep DATABASE_URL
```

### Add Redis (Cache & Message Broker)

```bash
# Add Redis (Premium-0 plan - paid, but necessary for Celery)
# For free alternative, use redistogo but it's being deprecated
# We'll use the premium plan or Memcachier

# Option A: Use Heroku Redis (Recommended)
heroku addons:create heroku-redis:premium-0 --app ticketflow-keshav

# Output:
# Creating heroku-redis:premium-0 on ticketflow-keshav... done
# REDIS_URL added to config vars.

# Verify
heroku config --app ticketflow-keshav | grep REDIS_URL

# Option B: Use Memcachier (Free alternative)
# heroku addons:create memcachier:dev --app ticketflow-keshav
```

**Cost Note:** 
- PostgreSQL Hobby Dev: Free ($0)
- Redis Premium-0: $15/month (or use cheaper tier)
- Total starting cost: ~$15/month

If you want to stay free, skip Redis and use in-memory cache for development.

---

## Step 9: Prepare Code for Deployment

### Update requirements.txt (Add Gunicorn)

```bash
# Check if gunicorn is in requirements.txt
grep gunicorn requirements.txt

# If not, add it
echo "gunicorn==21.2.0" >> requirements.txt

# Verify
cat requirements.txt | tail -5
```

### Update settings.py for Heroku

The settings.py should already handle environment variables, but verify:

```python
# In config/settings.py, check for:

# 1. SECRET_KEY from environment
SECRET_KEY = os.getenv("SECRET_KEY")

# 2. ALLOWED_HOSTS from environment
ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

# 3. Database from DATABASE_URL (automatically set by Heroku PostgreSQL addon)
# This should already be in place

# 4. Redis URL from environment
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/1")

# If anything is missing, it's already in the current settings.py
```

---

## Step 10: Commit and Deploy

```bash
# Navigate to project root
cd d:\Github_Repos\TicketFlow

# Stage all changes
git add .

# Commit
git commit -m "Prepare for Heroku deployment: Add Procfile, update requirements"

# Push to Heroku (this triggers build and deployment)
git push heroku main

# If you're on a different branch:
git push heroku event-sessions:main
# Or to push current branch to main:
git push heroku HEAD:main

# This will take 2-5 minutes
# You'll see output like:
# Counting objects: 100% (500/500)
# Compressing objects: 100% (200/200)
# Writing objects: 100% (300/300)
# ...
# -----> Building on the Heroku-20 stack
# -----> Using buildpack: heroku/python
# -----> Python app detected
# -----> Installing python requirements
# -----> Collecting Django==6.1.2
# ...
# remote: -----> Build succeeded!
# remote: -----> Releasing
# remote: -----> Release output:
# remote:        Running `python manage.py collectstatic --noinput`
# ...
# remote: -----> Deployment complete!
```

**If deployment fails**, check logs:
```bash
heroku logs --tail --app ticketflow-keshav
```

---

## Step 11: Run Migrations

```bash
# Run database migrations
heroku run python manage.py migrate --app ticketflow-keshav

# Output:
# Running `python manage.py migrate` attached to terminal of ticketflow-keshav
# Operations to perform:
#   Apply all migrations: accounts, events, bookings, etc.
# Running migrations:
#   Applying accounts.0001_initial... OK
#   Applying events.0001_initial... OK
#   ...
# All done!
```

---

## Step 12: Create Superuser (Admin)

```bash
# Create admin user
heroku run python manage.py createsuperuser --app ticketflow-keshav

# Follow prompts:
# Username: admin
# Email: your-email@example.com
# Password: (enter strong password)
# Password (again): (confirm)

# Output:
# Superuser created successfully.
```

---

## Step 13: Seed Test Data (Optional)

```bash
# Load test data
heroku run python manage.py seed_benchmark_data --app ticketflow-keshav

# Output:
# Running `python manage.py seed_benchmark_data` attached to terminal of ticketflow-keshav
# Successfully seeded 200 events...
```

---

## Step 14: Access Your Application

### Open Application

```bash
# Open in browser
heroku open --app ticketflow-keshav

# Or manually visit:
# https://ticketflow-keshav.herokuapp.com/
```

### Key URLs

| URL | Purpose |
|-----|---------|
| `https://ticketflow-keshav.herokuapp.com/` | Home page |
| `https://ticketflow-keshav.herokuapp.com/api/` | API root |
| `https://ticketflow-keshav.herokuapp.com/api/docs/` | Swagger API Docs (Interactive) |
| `https://ticketflow-keshav.herokuapp.com/api/redoc/` | ReDoc API Docs |
| `https://ticketflow-keshav.herokuapp.com/admin/` | Admin panel |

### Test API

```bash
# Test API endpoint
curl https://ticketflow-keshav.herokuapp.com/api/events/

# Should return JSON with events

# Test with authentication (if needed)
curl -H "Authorization: Bearer YOUR_TOKEN" \
     https://ticketflow-keshav.herokuapp.com/api/bookings/
```

---

## Step 15: Verify Deployment

```bash
# Check app status
heroku ps --app ticketflow-keshav

# Output:
# Free dyno hours quota remaining this month: 550h 0m (99%)
# web.1       up 2021/06/01 10:30:45 +0000 (~ 2m ago)
# worker.1    up 2021/06/01 10:30:50 +0000 (~ 2m ago)
# beat.1      up 2021/06/01 10:30:55 +0000 (~ 2m ago)

# View app info
heroku apps:info --app ticketflow-keshav

# View logs
heroku logs --tail --app ticketflow-keshav
```

---

## Step 16: Setup Custom Domain (Optional)

```bash
# If you own a domain, add it to Heroku:
heroku domains:add ticketflow.yourdomain.com --app ticketflow-keshav

# Update DNS records:
# CNAME: ticketflow.yourdomain.com -> ticketflow-keshav.herokuapp.com

# Verify domain
heroku domains --app ticketflow-keshav
```

---

## Sharing Your Project with Others

### Share the URL

```
Live Application: https://ticketflow-keshav.herokuapp.com/

Admin Panel:      https://ticketflow-keshav.herokuapp.com/admin/
Username:         admin
Password:         [Your password]

API Docs:         https://ticketflow-keshav.herokuapp.com/api/docs/
ReDoc Docs:       https://ticketflow-keshav.herokuapp.com/api/redoc/
```

### Share GitHub Repository

```bash
# Make sure your repo is on GitHub
git remote -v

# If not, add GitHub remote
git remote add origin https://github.com/yourusername/TicketFlow.git

# Push to GitHub
git push origin event-sessions  # or your branch

# Share link: https://github.com/yourusername/TicketFlow
```

---

## Common Issues & Solutions

### Issue 1: "No web processes are running"

```bash
# Check process status
heroku ps --app ticketflow-keshav

# Scale web dyno (run more than 1 instance)
heroku ps:scale web=1 --app ticketflow-keshav

# Check logs
heroku logs --tail --app ticketflow-keshav
```

### Issue 2: "Application error" on visit

```bash
# Check logs for errors
heroku logs --tail --app ticketflow-keshav

# Common causes:
# 1. Missing SECRET_KEY
# 2. Database migrations not run
# 3. Missing dependencies in requirements.txt

# Fix and redeploy
git push heroku main
```

### Issue 3: Database errors

```bash
# Check database connection
heroku config --app ticketflow-keshav | grep DATABASE_URL

# Run migrations again
heroku run python manage.py migrate --app ticketflow-keshav

# Check database status
heroku addons --app ticketflow-keshav
```

### Issue 4: Celery tasks not running

```bash
# Check if worker dyno is running
heroku ps --app ticketflow-keshav

# Scale worker if needed
heroku ps:scale worker=1 --app ticketflow-keshav

# Check worker logs
heroku logs -p worker --tail --app ticketflow-keshav
```

### Issue 5: Static files not loading

```bash
# Collect static files
heroku run python manage.py collectstatic --noinput --app ticketflow-keshav

# Verify CSS/JS loads
# In browser, right-click -> Inspect -> Network tab
# Check if .css and .js files load (should be 200 OK, not 404)
```

---

## Maintenance Commands

```bash
# View real-time logs
heroku logs --tail --app ticketflow-keshav

# View specific process logs
heroku logs -p web --tail --app ticketflow-keshav
heroku logs -p worker --tail --app ticketflow-keshav

# Access Django shell
heroku run python manage.py shell --app ticketflow-keshav

# Run any manage.py command
heroku run python manage.py <command> --app ticketflow-keshav

# Scale dyno processes (if using paid plans)
heroku ps:scale web=2 worker=1 beat=1 --app ticketflow-keshav

# View config variables
heroku config --app ticketflow-keshav

# Update config variable
heroku config:set RAZORPAY_KEY_ID='new_key' --app ticketflow-keshav

# Restart app
heroku restart --app ticketflow-keshav

# Destroy app (WARNING: Deletes everything)
# heroku apps:destroy --app ticketflow-keshav
```

---

## Cost Summary

### Free Tier
- PostgreSQL Hobby Dev: **FREE**
- Hobby dyno (web): **FREE** (550 hours/month)
- Total: **FREE**

### With Essential Add-ons
- PostgreSQL Hobby Dev: **FREE**
- Redis Premium-0: **$15/month**
- Hobby dyno (web): **FREE** (550 hours/month)
- Standard dyno (worker): **$50/month** (optional, for Celery)
- **Total (minimum): ~$15/month**

### For Production (Recommended)
- PostgreSQL Standard: **$50-200/month**
- Redis Premium: **$15-50/month**
- Professional dynos: **$50+/month each**
- **Total: $200-500/month minimum**

---

## Next Steps

1. ✅ **Deploy to Heroku** (this guide)
2. 📝 **Test all endpoints** using Swagger docs
3. 🔑 **Setup Razorpay** test credentials
4. 📧 **Configure email** (SendGrid)
5. 🎨 **Deploy frontend** (React app to Vercel or Netlify)
6. 🔐 **Enable SSL certificate** (automatically done by Heroku)
7. 📊 **Setup monitoring** (New Relic or similar)
8. 💰 **Configure payment webhook** to point to your Heroku app

---

## Share Project Details

**To share with others, provide:**

```markdown
## TicketFlow - Live Application

**Project Name:** TicketFlow: Event Ticket Booking & Payment Service

**Live URL:** https://ticketflow-keshav.herokuapp.com/

**Features:**
- Event booking with concurrent user support
- Seat hold mechanism (10-minute auto-expiry)
- Razorpay payment integration
- Ticket generation with QR codes
- Background job processing with Celery
- Rate limiting and JWT authentication
- Redis caching for performance

**Access Points:**
- **API Documentation:** https://ticketflow-keshav.herokuapp.com/api/docs/
- **Admin Panel:** https://ticketflow-keshav.herokuapp.com/admin/
  - Username: admin
  - Password: [contact for access]

**GitHub Repository:** https://github.com/yourusername/TicketFlow

**Tech Stack:**
- Django 6.1.2
- PostgreSQL
- Redis
- Celery
- Razorpay
- Deployed on Heroku

**Author:** Keshav Chauhan
**Institution:** Lovely Professional University
```

---

## Troubleshooting Guide

If anything goes wrong, run these commands:

```bash
# 1. Check app status
heroku ps --app ticketflow-keshav

# 2. View recent logs
heroku logs --tail -n 50 --app ticketflow-keshav

# 3. Check config
heroku config --app ticketflow-keshav

# 4. Test database connection
heroku run python manage.py dbshell --app ticketflow-keshav
# Then type: \q to exit

# 5. Check Redis connection
heroku run python manage.py shell --app ticketflow-keshav
# >>> import redis
# >>> r = redis.from_url('your-redis-url')
# >>> r.ping()
# True

# 6. Restart app
heroku restart --app ticketflow-keshav

# 7. Clear cache
heroku run python manage.py shell --app ticketflow-keshav
# >>> from django.core.cache import cache
# >>> cache.clear()
# >>> exit()

# 8. View more logs (for specific issue)
heroku logs --tail --app ticketflow-keshav
```

---

**Congratulations! Your TicketFlow application is now live on Heroku! 🚀**

**Share the link:** `https://ticketflow-keshav.herokuapp.com/`

