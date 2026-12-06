# 🚀 START HERE - TicketFlow Heroku Deployment

## Your Goal: Get a Live URL to Share

```
https://ticketflow-keshav.herokuapp.com
👆 This is what you'll get!
```

---

## ⏱️ Time Required: 30-45 minutes

---

# 🔧 PHASE 1: Setup (5 minutes)

## 1️⃣ Install Heroku CLI

### On Windows (PowerShell as Admin)

```powershell
# Check if Chocolatey is installed
choco --version

# If not: Install Chocolatey first
# Run as Administrator:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
irm https://community.chocolatey.org/install.ps1 | iex

# Then install Heroku
choco install heroku-cli

# Restart PowerShell and verify
heroku --version
```

### On macOS

```bash
brew tap heroku/brew && brew install heroku
heroku --version
```

### On Linux

```bash
sudo snap install heroku --classic
heroku --version
```

## 2️⃣ Create Heroku Account (If Not Done)

1. Go to https://www.heroku.com
2. Click "Sign up"
3. Create account with email
4. Add credit card (for paid add-ons like Redis)
5. Verify email

## 3️⃣ Login to Heroku

```bash
heroku login

# Browser opens automatically
# Login with your credentials
# Terminal shows: "Logged in as your-email@example.com"
```

✅ **Phase 1 Complete!**

---

# 📦 PHASE 2: Prepare Code (5 minutes)

## 4️⃣ Verify You Have Procfile

```bash
cd d:\Github_Repos\TicketFlow

# Check if Procfile exists
dir Procfile  # Windows
ls -la Procfile  # macOS/Linux

# If it shows "Procfile" - ✅ You're good!
# If not found, run:
# (Procfile was already created for you)
```

## 5️⃣ Verify requirements.txt Has Gunicorn

```bash
# Check
grep gunicorn requirements.txt

# If found, skip to Step 6
# If NOT found (error), add it:
echo "gunicorn==21.2.0" >> requirements.txt

# Verify added
tail -5 requirements.txt
```

## 6️⃣ Commit Code to Git

```bash
# Check status
git status

# Add all files
git add .

# Commit
git commit -m "Prepare for Heroku deployment: Add Procfile, gunicorn, and configuration"

# Verify commit
git log --oneline -1
```

✅ **Phase 2 Complete!**

---

# 🌍 PHASE 3: Create Heroku App (5 minutes)

## 7️⃣ Create Your Heroku App

```bash
# Choose your app name (must be unique)
# Examples: ticketflow-keshav, ticketflow-123, my-ticketflow
# Replace "ticketflow-keshav" with your choice

heroku create ticketflow-keshav

# Output shows:
# Creating app... done, ⬢ ticketflow-keshav
# https://ticketflow-keshav.herokuapp.com/ | https://git.heroku.com/ticketflow-keshav.git

# 📌 SAVE THIS URL - You'll share it!
```

## 8️⃣ Setup Git Remote for Heroku

```bash
# Add Heroku remote
git remote add heroku https://git.heroku.com/ticketflow-keshav.git

# Verify
git remote -v

# Output should show:
# origin    https://github.com/yourusername/TicketFlow.git (fetch)
# origin    https://github.com/yourusername/TicketFlow.git (push)
# heroku    https://git.heroku.com/ticketflow-keshav.git (fetch)
# heroku    https://git.heroku.com/ticketflow-keshav.git (push)
```

✅ **Phase 3 Complete!**

---

# 🔑 PHASE 4: Configure Environment (10 minutes)

## 9️⃣ Generate SECRET_KEY

```bash
# Generate a secure random key
python

# In Python shell, type:
from django.core.management.utils import get_random_secret_key
key = get_random_secret_key()
print(key)

# Copy the output (long random string)
# Output looks like: )a!0$ov#@-6w2_q9i*8kf6!q@&p#@&*q9i*8kf6!q

# Exit Python
exit()
```

## 🔟 Set Environment Variables on Heroku

**Replace `ticketflow-keshav` with YOUR app name in all commands below:**

```bash
# 1. Set SECRET_KEY (paste the key you just generated)
heroku config:set SECRET_KEY='paste-your-long-secret-key-here' --app ticketflow-keshav

# 2. Disable debug mode (IMPORTANT!)
heroku config:set DJANGO_DEBUG=0 --app ticketflow-keshav

# 3. Set allowed hosts
heroku config:set DJANGO_ALLOWED_HOSTS='ticketflow-keshav.herokuapp.com' --app ticketflow-keshav

# 4. Enable SSL/security
heroku config:set DJANGO_SECURE_SSL_REDIRECT=1 --app ticketflow-keshav
heroku config:set SESSION_COOKIE_SECURE=1 --app ticketflow-keshav
heroku config:set CSRF_COOKIE_SECURE=1 --app ticketflow-keshav

# 5. Verify all settings
heroku config --app ticketflow-keshav

# Output should show all variables
```

## 1️⃣1️⃣ Add Database (PostgreSQL - FREE)

```bash
# Add PostgreSQL database
heroku addons:create heroku-postgresql:hobby-dev --app ticketflow-keshav

# Output:
# Creating heroku-postgresql:hobby-dev on ticketflow-keshav... done
# Database has been created and will be available in 3 minutes.
# DATABASE_URL added to config vars.

# This automatically sets DATABASE_URL ✅

# Verify
heroku config --app ticketflow-keshav | grep DATABASE_URL
```

## 1️⃣2️⃣ Add Cache/Message Broker (Choose One)

### Option A: Heroku Redis (PAID: $15/month) - Recommended

```bash
heroku addons:create heroku-redis:premium-0 --app ticketflow-keshav

# REDIS_URL is automatically set
```

### Option B: Memcachier (FREE - Alternative)

```bash
heroku addons:create memcachier:dev --app ticketflow-keshav

# This is free but limited
```

### ⚠️ Note on Background Jobs

- **Without Redis:** Background jobs (email, PDF generation) won't work
- **With Redis:** Everything works perfectly
- **Recommendation:** Start free with Memcachier, upgrade to Redis later

✅ **Phase 4 Complete!**

---

# 🚀 PHASE 5: Deploy to Heroku (5 minutes)

## 1️⃣3️⃣ Deploy Application

```bash
# Make sure you're in project directory
cd d:\Github_Repos\TicketFlow

# Deploy to Heroku (this takes 2-3 minutes)
git push heroku main

# If you're on a different branch:
git push heroku event-sessions:main

# Or to push any current branch:
git push heroku HEAD:main

# WAIT for deployment to complete - you'll see:
# remote: -----> Build succeeded!
# remote: -----> Releasing
# ...
# remote: -----> Deployment complete!
```

**If you see errors:** Check logs with:
```bash
heroku logs --tail --app ticketflow-keshav
```

## 1️⃣4️⃣ Run Database Migrations

```bash
# Apply migrations
heroku run python manage.py migrate --app ticketflow-keshav

# Output:
# Operations to perform:
#   Apply all migrations: accounts, events, bookings, core, ...
# Running migrations:
#   Applying accounts.0001_initial... OK
#   ...
# All migrations applied successfully.
```

## 1️⃣5️⃣ Create Admin User

```bash
# Create admin account
heroku run python manage.py createsuperuser --app ticketflow-keshav

# Follow prompts:
# Username: admin
# Email: your-email@example.com
# Password: (create strong password)
# Password (again): (confirm)

# Output: Superuser created successfully.
```

## 1️⃣6️⃣ Collect Static Files (Optional - Usually Auto)

```bash
heroku run python manage.py collectstatic --noinput --app ticketflow-keshav
```

✅ **Phase 5 Complete! Your App is Live!**

---

# 🎉 PHASE 6: Access Your App (1 minute)

## 1️⃣7️⃣ Open Your Application

```bash
# Option 1: Command line
heroku open --app ticketflow-keshav

# Option 2: Manually visit
# https://ticketflow-keshav.herokuapp.com/
```

## Your App URLs

| URL | Use |
|-----|-----|
| `https://ticketflow-keshav.herokuapp.com/` | Home page |
| `https://ticketflow-keshav.herokuapp.com/api/` | API root |
| `https://ticketflow-keshav.herokuapp.com/api/docs/` | **📚 Swagger Docs (Interactive!)** |
| `https://ticketflow-keshav.herokuapp.com/admin/` | **🔑 Admin Panel** |

## Test Admin Login

1. Go to: `https://ticketflow-keshav.herokuapp.com/admin/`
2. Login with:
   - Username: `admin`
   - Password: (the one you set)
3. You should see Django admin dashboard ✅

## Test API

1. Go to: `https://ticketflow-keshav.herokuapp.com/api/docs/`
2. You should see interactive Swagger documentation
3. Try clicking "Try it out" on any endpoint ✅

✅ **Phase 6 Complete!**

---

# 🎓 Ready to Share!

## Share Your Project

**Send this to your mentor/classmates:**

```markdown
## TicketFlow - Live Application

**Live URL:** https://ticketflow-keshav.herokuapp.com/

**Admin Panel:** https://ticketflow-keshav.herokuapp.com/admin/
- Username: admin
- Password: [your password]

**API Documentation:** https://ticketflow-keshav.herokuapp.com/api/docs/

**GitHub:** https://github.com/yourusername/TicketFlow

**Tech Stack:**
- Django 6.1.2
- PostgreSQL
- Celery (background jobs)
- Razorpay (payments)
- JWT Authentication

**Features:**
✅ Event management
✅ Booking with seat holds
✅ Concurrent booking protection
✅ Payment processing
✅ Ticket generation with QR codes
✅ Email notifications
✅ Rate limiting
✅ Admin dashboard

**Author:** Keshav Chauhan
**Institution:** Lovely Professional University
```

---

# ⚙️ Optional: Setup Razorpay Credentials

To enable payments:

```bash
# Get your test keys from https://dashboard.razorpay.com/

heroku config:set RAZORPAY_KEY_ID='rzp_test_xxx' --app ticketflow-keshav
heroku config:set RAZORPAY_KEY_SECRET='your_secret' --app ticketflow-keshav
heroku config:set RAZORPAY_WEBHOOK_SECRET='your_webhook_secret' --app ticketflow-keshav

# Verify
heroku config --app ticketflow-keshav | grep RAZORPAY
```

---

# 🆘 Troubleshooting

### App Shows "Application Error"

```bash
# Check logs
heroku logs --tail --app ticketflow-keshav

# Common causes:
# 1. Missing SECRET_KEY - Set it again
# 2. Database not ready - Wait 5 minutes and try again
# 3. Missing migrations - Run: heroku run python manage.py migrate --app ticketflow-keshav
```

### Logs Show "Connection refused" for Redis

```bash
# Redis might not be set up
# If you used Memcachier, it's fine - background jobs may be limited
# To add Heroku Redis:
heroku addons:create heroku-redis:premium-0 --app ticketflow-keshav
heroku restart --app ticketflow-keshav
```

### Restart Your App

```bash
heroku restart --app ticketflow-keshav
```

### View More Detailed Logs

```bash
# Last 100 lines
heroku logs --tail -n 100 --app ticketflow-keshav

# Only errors
heroku logs --tail --app ticketflow-keshav | grep ERROR

# Specific process
heroku logs -p web --tail --app ticketflow-keshav
```

---

# 📊 Cost Breakdown

| Service | Cost | Notes |
|---------|------|-------|
| PostgreSQL Hobby Dev | FREE ✅ | Perfect for learning |
| Heroku Dyno (web) | FREE ✅ | 550 hours/month |
| Memcachier (free) | FREE ✅ | Limited cache |
| **OR** Heroku Redis | $15/month | Better for production |
| **Total Minimum** | **FREE** or **$15/month** | |

---

# ✨ What's Next?

1. ✅ Share your URL with others
2. 📱 Deploy frontend (React app to Vercel)
3. 🔐 Setup custom domain
4. 💳 Enable Razorpay for payments
5. 📧 Setup email (SendGrid)
6. 📊 Add monitoring (New Relic)

---

## 🎯 Checklist - Confirm Deployment Success

- [ ] Heroku CLI installed and login successful
- [ ] Procfile created in project root
- [ ] Gunicorn added to requirements.txt
- [ ] Code committed to Git
- [ ] Heroku app created (note the URL)
- [ ] Environment variables set (SECRET_KEY, DJANGO_DEBUG, ALLOWED_HOSTS)
- [ ] PostgreSQL database added
- [ ] Redis/Memcachier added
- [ ] Code deployed to Heroku (`git push heroku`)
- [ ] Migrations applied (`heroku run migrate`)
- [ ] Admin user created
- [ ] Admin panel accessible and working
- [ ] API Swagger docs accessible
- [ ] ✅ Ready to share!

---

# 🚀 You're Done!

**Your live URL:**
```
https://ticketflow-keshav.herokuapp.com
```

**Share this with your mentor and classmates!**

**Questions?** See the detailed guide: `HEROKU_DEPLOYMENT_STEP_BY_STEP.md`

