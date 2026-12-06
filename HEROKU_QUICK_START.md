# TicketFlow Heroku Deployment - QUICK START (5 Steps)

## In 10 Minutes, Get Your App Live 🚀

### Pre-flight Checklist

```bash
# 1. ✅ Install Heroku CLI
heroku --version  # Should show version number

# 2. ✅ Login to Heroku
heroku login

# 3. ✅ Verify Git
git --version
cd d:\Github_Repos\TicketFlow
git status  # Should show clean or with changes

# 4. ✅ Project is ready
ls -la requirements.txt Procfile  # Procfile will be created
```

---

## 5-Step Quick Deployment

### STEP 1: Create Procfile (1 minute)

```bash
cd d:\Github_Repos\TicketFlow

# Windows PowerShell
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

# Verify
cat Procfile
```

### STEP 2: Add Gunicorn to requirements.txt (1 minute)

```bash
# Check if gunicorn exists
grep gunicorn requirements.txt

# If not found, add it
echo "gunicorn==21.2.0" >> requirements.txt

# Verify
tail requirements.txt
```

### STEP 3: Create Heroku App (2 minutes)

```bash
# Create app (replace "keshav" with your name/choice)
heroku create ticketflow-keshav

# Note the URLs shown:
# https://ticketflow-keshav.herokuapp.com/
# https://git.heroku.com/ticketflow-keshav.git

# Add Heroku remote to Git
git remote add heroku https://git.heroku.com/ticketflow-keshav.git

# Verify
git remote -v
```

### STEP 4: Configure Environment & Add-ons (3 minutes)

```bash
# Generate SECRET_KEY
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# Copy the output and use below:
heroku config:set SECRET_KEY='paste-your-key-here' --app ticketflow-keshav
heroku config:set DJANGO_DEBUG=0 --app ticketflow-keshav
heroku config:set DJANGO_ALLOWED_HOSTS='ticketflow-keshav.herokuapp.com' --app ticketflow-keshav

# Add PostgreSQL (FREE)
heroku addons:create heroku-postgresql:hobby-dev --app ticketflow-keshav

# Add Redis (PAID: $15/month but needed for Celery)
# Skip this if you want to stay free - email/background jobs won't work
# heroku addons:create heroku-redis:premium-0 --app ticketflow-keshav

# OR use Memcachier if you want to stay free:
heroku addons:create memcachier:dev --app ticketflow-keshav

# Verify all configs
heroku config --app ticketflow-keshav
```

### STEP 5: Deploy & Run (3 minutes)

```bash
# Commit changes
git add .
git commit -m "Add Procfile and gunicorn for Heroku deployment"

# Deploy (this takes 2-3 minutes)
git push heroku main

# If on different branch, push current branch to main:
git push heroku HEAD:main

# Wait for deployment to complete...

# Run migrations
heroku run python manage.py migrate --app ticketflow-keshav

# Create admin user
heroku run python manage.py createsuperuser --app ticketflow-keshav

# Open app
heroku open --app ticketflow-keshav
```

---

## ✅ You're Done! Your App is Live

**Your Live URLs:**

```
Main App:    https://ticketflow-keshav.herokuapp.com/
API Docs:    https://ticketflow-keshav.herokuapp.com/api/docs/
Admin:       https://ticketflow-keshav.herokuapp.com/admin/
```

**Share this with others!**

---

## Troubleshooting (If Something Breaks)

```bash
# View logs
heroku logs --tail --app ticketflow-keshav

# Common fix: Restart app
heroku restart --app ticketflow-keshav

# Check status
heroku ps --app ticketflow-keshav

# Need help? Check full guide:
# See: HEROKU_DEPLOYMENT_STEP_BY_STEP.md
```

---

## Important Notes

⚠️ **Free Tier Limitations:**
- Dyno sleeps after 30 mins of inactivity
- PostgreSQL: Hobby Dev (free) is fine
- Redis: Use free Memcachier OR pay $15/month for Heroku Redis
- Background jobs won't work without Redis/Memcachier

**Cost:**
- **FREE**: Just PostgreSQL Hobby Dev
- **$15/month minimum**: With Redis for Celery workers
- **$50+/month**: For production (more resources needed)

---

## Next: Setup Razorpay Test Credentials

```bash
# Get your test keys from https://dashboard.razorpay.com/

heroku config:set RAZORPAY_KEY_ID='rzp_test_xxx' --app ticketflow-keshav
heroku config:set RAZORPAY_KEY_SECRET='xxx' --app ticketflow-keshav
heroku config:set RAZORPAY_WEBHOOK_SECRET='xxx' --app ticketflow-keshav
```

---

**Questions? See:** `HEROKU_DEPLOYMENT_STEP_BY_STEP.md`

