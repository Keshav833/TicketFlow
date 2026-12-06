# 🚀 TicketFlow Heroku Deployment - Quick Reference Card

## Print This or Keep Open While Deploying

---

## Command Reference

### Setup
```bash
# Install Heroku CLI
heroku --version

# Login
heroku login

# Create app (replace "keshav" with your name)
heroku create ticketflow-keshav

# Add git remote
git remote add heroku https://git.heroku.com/ticketflow-keshav.git
```

### Configuration
```bash
# Generate SECRET_KEY
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# Set SECRET_KEY (paste the key above)
heroku config:set SECRET_KEY='your-key-here' --app ticketflow-keshav

# Set Django Debug OFF
heroku config:set DJANGO_DEBUG=0 --app ticketflow-keshav

# Set Allowed Hosts
heroku config:set DJANGO_ALLOWED_HOSTS='ticketflow-keshav.herokuapp.com' --app ticketflow-keshav

# View all config
heroku config --app ticketflow-keshav
```

### Database & Cache
```bash
# Add PostgreSQL (FREE)
heroku addons:create heroku-postgresql:hobby-dev --app ticketflow-keshav

# Add Redis ($15/month)
heroku addons:create heroku-redis:premium-0 --app ticketflow-keshav

# OR Add Memcachier (FREE)
heroku addons:create memcachier:dev --app ticketflow-keshav

# View add-ons
heroku addons --app ticketflow-keshav
```

### Deployment
```bash
# Commit code
git add .
git commit -m "Prepare for Heroku deployment"

# Deploy
git push heroku main

# If on different branch
git push heroku event-sessions:main

# Or current branch to main
git push heroku HEAD:main
```

### Database Setup
```bash
# Run migrations
heroku run python manage.py migrate --app ticketflow-keshav

# Create admin user
heroku run python manage.py createsuperuser --app ticketflow-keshav

# Seed test data
heroku run python manage.py seed_benchmark_data --app ticketflow-keshav

# Collect static files
heroku run python manage.py collectstatic --noinput --app ticketflow-keshav
```

### Launch & Access
```bash
# Open app in browser
heroku open --app ticketflow-keshav

# View logs
heroku logs --tail --app ticketflow-keshav

# View specific process logs
heroku logs -p web --tail --app ticketflow-keshav

# Restart app
heroku restart --app ticketflow-keshav

# Check status
heroku ps --app ticketflow-keshav
```

### Payment Setup (Optional)
```bash
# Get keys from https://dashboard.razorpay.com/

heroku config:set RAZORPAY_KEY_ID='rzp_test_xxx' --app ticketflow-keshav
heroku config:set RAZORPAY_KEY_SECRET='xxx' --app ticketflow-keshav
heroku config:set RAZORPAY_WEBHOOK_SECRET='xxx' --app ticketflow-keshav
```

---

## URLs to Remember

| URL | Purpose | Test |
|-----|---------|------|
| `https://ticketflow-keshav.herokuapp.com/` | Main app | Should load |
| `https://ticketflow-keshav.herokuapp.com/admin/` | Admin panel | Login works? |
| `https://ticketflow-keshav.herokuapp.com/api/docs/` | API docs | Swagger shows? |
| `https://ticketflow-keshav.herokuapp.com/api/redoc/` | Alternative docs | ReDoc shows? |
| `https://ticketflow-keshav.herokuapp.com/api/events/` | Test API | Returns JSON? |

---

## Checklist

```
PHASE 1: Setup
[ ] Heroku CLI installed
[ ] Logged in to Heroku
[ ] Project directory ready

PHASE 2: Code Preparation
[ ] Procfile exists (already created)
[ ] Gunicorn in requirements.txt
[ ] Code committed to git

PHASE 3: Create App
[ ] App created on Heroku
[ ] Git remote added
[ ] Remote verified with git remote -v

PHASE 4: Configuration
[ ] SECRET_KEY generated and set
[ ] DJANGO_DEBUG=0
[ ] DJANGO_ALLOWED_HOSTS set
[ ] PostgreSQL database added
[ ] Redis/Memcachier added
[ ] All config verified with heroku config

PHASE 5: Deploy
[ ] Code pushed with git push heroku
[ ] Deployment shows "Build succeeded!"
[ ] Migrations run successfully
[ ] Admin user created
[ ] Static files collected

PHASE 6: Verify
[ ] Admin panel loads
[ ] Admin login works
[ ] API Swagger docs load
[ ] API endpoint returns data
[ ] Logs show no errors

SHARE
[ ] Screenshot saved
[ ] URL ready to share
[ ] GitHub link ready
[ ] Mentor notified
```

---

## Troubleshooting Quick Fixes

| Problem | Quick Fix |
|---------|-----------|
| App not loading | `heroku logs --tail` |
| Admin won't login | `heroku run python manage.py createsuperuser` |
| Database error | `heroku run python manage.py migrate` |
| Missing SECRET_KEY | `heroku config:set SECRET_KEY='your-key'` |
| Need to restart | `heroku restart` |
| Check all config | `heroku config` |
| View process status | `heroku ps` |
| Get real-time logs | `heroku logs --tail` |

---

## Important Notes

⚠️ **Don't forget:**
- Replace `ticketflow-keshav` with your actual app name
- Keep SECRET_KEY secret!
- Database takes a few minutes to initialize
- First deployment takes 2-3 minutes
- Free dyno sleeps after 30 mins of inactivity

💡 **Pro tips:**
- Keep a terminal open with `heroku logs --tail` while deploying
- Use same app name everywhere
- Save your URLs for sharing
- Test API with Swagger at `/api/docs/`

🎯 **Success looks like:**
- ✅ App loads at your URL
- ✅ Admin login works
- ✅ Swagger shows endpoints
- ✅ No ERROR in logs

---

## Share Template

```markdown
Hey! Check out my TicketFlow project:

🌐 Live URL: https://ticketflow-keshav.herokuapp.com/
📚 API Docs: https://ticketflow-keshav.herokuapp.com/api/docs/
👨‍💼 Admin: https://ticketflow-keshav.herokuapp.com/admin/

It's a Django event ticketing system with:
✅ Booking system
✅ Payment processing
✅ Ticket generation
✅ Admin dashboard

Deployed on Heroku | Built for LPU B.Tech Project
```

---

## Phone Number Paste Guide

**If copy-pasting from phone:**

```
1. heroku create ticketflow-keshav

2. heroku config:set SECRET_KEY='your-key'

3. heroku config:set DJANGO_DEBUG=0

4. heroku addons:create heroku-postgresql:hobby-dev

5. git push heroku main

6. heroku run python manage.py migrate

7. heroku run python manage.py createsuperuser

8. heroku open
```

---

## Common Mistakes to Avoid

❌ Don't: Use `&&` in PowerShell (use `;` instead)
✅ Do: Use semicolon: `command1; command2`

❌ Don't: Share SECRET_KEY publicly
✅ Do: Keep it private, stored only in Heroku config

❌ Don't: Use app name with capitals
✅ Do: Use lowercase: ticketflow-keshav

❌ Don't: Forget to run migrations
✅ Do: `heroku run python manage.py migrate`

❌ Don't: Push to main branch if on different branch
✅ Do: `git push heroku HEAD:main`

❌ Don't: Set DEBUG=1 in production
✅ Do: Keep DEBUG=0 always

---

## Status Indicators

```
🟢 All Good:        App loads, admin works, no errors
🟡 Minor Issues:    Some features don't work, check logs
🔴 Major Issues:    App crashes, check logs immediately

Command to check:   heroku logs --tail --app ticketflow-keshav
```

---

## Cost Calculator

| Item | Cost | Notes |
|------|------|-------|
| PostgreSQL | FREE ✅ | Hobby Dev tier |
| Heroku Dyno | FREE ✅ | 550 hours/month |
| Memcachier | FREE ✅ | Limited cache |
| Redis | $15/mo ⚠️ | Optional, for Celery |
| **Total** | **FREE** or **$15** | Your choice |

---

## After Deployment: Next Steps

1. ✅ Share URL with mentor
2. 📧 Setup Razorpay credentials
3. 🎨 Deploy frontend to Vercel
4. 🔐 Setup custom domain
5. 📊 Add monitoring tools
6. 📱 Test on mobile
7. 🎓 Document for portfolio

---

## Emergency Commands

```bash
# Something broke, restart app
heroku restart --app ticketflow-keshav

# Need to see what's wrong
heroku logs --tail -n 50 --app ticketflow-keshav

# Need to run Django command
heroku run python manage.py COMMAND --app ticketflow-keshav

# Need to clear cache
heroku run python manage.py shell --app ticketflow-keshav
# >>> from django.core.cache import cache; cache.clear()

# Need to restart without code push
heroku restart --app ticketflow-keshav
```

---

## All Done? Post This! 📲

```
Just deployed TicketFlow to Heroku! 🚀

✅ Django REST API
✅ Event booking system
✅ Payment integration (Razorpay)
✅ Ticket generation
✅ Admin dashboard

Live: [your-url]
Repo: [your-github]

#Django #Heroku #WebDevelopment #LPU
```

---

**Print this page and keep it handy while deploying!**

**Last Updated:** January 2024
**Status:** Ready to Deploy ✅

