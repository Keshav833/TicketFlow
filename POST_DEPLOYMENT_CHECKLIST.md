# Post-Deployment Verification Checklist

After your TicketFlow deployment is complete on Render, use this checklist to verify everything is working.

## ✅ Deployment Status (Render Dashboard)

- [ ] Service shows "Live" status (green)
- [ ] Latest deployment shows "Deployed successfully"
- [ ] No error messages in Service Info section
- [ ] Build completed with 0 errors
- [ ] Container is running (not restarting)

## ✅ Docker Build Verification (Build Logs)

Look for these lines in Render build logs:

- [ ] `Building Docker image...`
- [ ] `Step 1/X : FROM python:3.11-slim`
- [ ] `Successfully installed Django-6.1.2 celery...` (all packages)
- [ ] `Copying project files`
- [ ] `exporting to image`
- [ ] `pushing layers`
- [ ] `Build complete` ✅

## ✅ Application Startup (Runtime Logs)

Look for these lines in Render runtime logs:

- [ ] `Starting TicketFlow...`
- [ ] `Running database migrations...` (if DATABASE_URL set)
- [ ] `Collecting static files...`
- [ ] `Starting Celery worker...`
- [ ] `worker online` (Celery confirmation)
- [ ] `Starting Gunicorn...`
- [ ] `Listening on 0.0.0.0:PORT` or similar

## 🧪 Basic Connectivity Tests

### Test 1: API Response
```bash
curl https://your-app.onrender.com/api/

# Should return JSON (not 500 error)
# Expected: 200 OK or other valid response
```

- [ ] API responds (HTTP 200+, not 500)

### Test 2: Static Files
```bash
curl https://your-app.onrender.com/static/admin/css/base.css

# Should return CSS file (not 404)
```

- [ ] Static files serve correctly (HTTP 200)
- [ ] CSS file is not empty
- [ ] HTML files load with correct styling

### Test 3: Homepage
```bash
curl -v https://your-app.onrender.com/

# Should return HTML (not 500 error)
```

- [ ] Homepage loads (HTTP 200)
- [ ] HTML content is present (not error page)
- [ ] No internal server errors (500)

## 🗄️ Database Verification

### Test 1: Migrations Applied
In Django shell:
```bash
python manage.py showmigrations

# In Render logs, search for:
# "Running database migrations..."
# "X migrations applied"
```

- [ ] Migrations show as applied `[X]`
- [ ] No pending migrations `[ ]`
- [ ] No migration errors in logs

### Test 2: Database Connection
```bash
# From local machine, test Neon connection:
psql DATABASE_URL

# Should show PostgreSQL prompt
# If fails, check DATABASE_URL in Render environment
```

- [ ] Neon PostgreSQL responds
- [ ] Connection successful (psql prompt)
- [ ] No SSL certificate errors

## 🔴 Redis/Celery Verification

### Test 1: Celery Worker Running
In Render logs, look for:
```
Starting Celery worker...
worker online
```

- [ ] Celery worker started successfully
- [ ] "worker online" message appears
- [ ] No connection errors to Redis

### Test 2: Redis Connection
```bash
# From local machine, test Upstash connection:
redis-cli -u REDIS_URL ping

# Should respond: PONG
```

- [ ] Upstash Redis responds
- [ ] Connection successful (PONG)
- [ ] No SSL certificate errors
- [ ] Auth token accepted

### Test 3: Celery Task
Check if Beat tasks are scheduled:
```bash
# In Render logs, search for:
# "scheduled" or "task" or Celery Beat entries
```

- [ ] Beat scheduler running (if -B flag used)
- [ ] Tasks scheduled (should see beat/scheduled messages)
- [ ] No task errors in logs

## ⚙️ Environment Variables Verification

In Render dashboard, verify these are set:

- [ ] `SECRET_KEY` - set and non-empty
- [ ] `DATABASE_URL` - set, starts with postgresql://
- [ ] `REDIS_URL` - set, starts with rediss://
- [ ] `DJANGO_DEBUG` - set to `false`
- [ ] `DJANGO_ALLOWED_HOSTS` - includes your domain

Check in Render logs (should NOT see these errors):
- [ ] No "SECRET_KEY is missing" error
- [ ] No "DATABASE_URL not set" error (unless intentional)
- [ ] No "REDIS_URL not set" error

## 🔐 Security Headers Verification

```bash
curl -I https://your-app.onrender.com/

# Should include these headers:
```

- [ ] `Content-Type` present
- [ ] `Strict-Transport-Security` present (HSTS)
- [ ] `X-Frame-Options: DENY`
- [ ] `X-Content-Type-Options: nosniff`
- [ ] `Referrer-Policy: same-origin`

## 📊 Performance Checks

### Test 1: Response Time
```bash
time curl https://your-app.onrender.com/

# Should complete in <5 seconds
```

- [ ] Homepage response time < 5 seconds
- [ ] API response time < 2 seconds
- [ ] Static files served quickly

### Test 2: Gunicorn Workers
In Render logs, look for Gunicorn startup message:
```
Listening on 0.0.0.0:PORT with 2 workers
```

- [ ] Gunicorn shows 2 workers (or your configured number)
- [ ] All workers are healthy
- [ ] No worker crashes in logs

## 🚨 Error Monitoring

Search Render logs for these keywords - should NOT find them:

- [ ] No "Traceback" (Python errors)
- [ ] No "500 Internal Server Error"
- [ ] No "ConnectionRefused" (database/Redis)
- [ ] No "ImportError"
- [ ] No "ModuleNotFoundError"
- [ ] No "OperationalError: connection is bad"

## ✨ Feature-Specific Tests

### If you have authentication:
- [ ] Login page loads
- [ ] Login works with valid credentials
- [ ] JWT tokens are issued
- [ ] Protected endpoints require authentication

### If you have file uploads:
- [ ] Upload endpoint responds
- [ ] Files are saved to media directory
- [ ] Files can be retrieved

### If you have scheduled tasks:
- [ ] Check Render logs for Celery Beat output
- [ ] Look for task execution logs
- [ ] Verify tasks ran at expected times

### If you have email:
- [ ] Check email logs in application
- [ ] No SMTP connection errors in Render logs

## 🔄 Redeploy Test

To test that redeployment works:

1. Make a small change to the code
2. Push to main branch
3. Watch Render automatically rebuild and deploy
4. Verify app still works after redeploy

- [ ] Automatic deployment triggered
- [ ] Build completed successfully
- [ ] App still online after redeploy
- [ ] No data loss

## 📝 Application-Specific Checks

Add any specific checks for TicketFlow features:

- [ ] Events list loads
- [ ] Booking creation works
- [ ] Payment processing (if configured)
- [ ] Email notifications sent
- [ ] QR codes generate correctly
- [ ] Ticket checking works

(Add your own checks here based on TicketFlow features)

## 🎯 Final Verification Summary

### Must Pass (Critical)
- [ ] Service is "Live" in Render
- [ ] No 500 errors in logs
- [ ] Homepage accessible
- [ ] Database migrations applied
- [ ] Celery worker running
- [ ] Static files loading

### Should Pass (Important)
- [ ] API endpoints responding
- [ ] Environment variables set
- [ ] Security headers present
- [ ] Response times acceptable
- [ ] No error traceback in logs

### Nice to Have (Optional)
- [ ] All feature tests pass
- [ ] Performance within expectations
- [ ] Monitoring/alerting configured
- [ ] Backup strategy tested

## 📞 If Something Fails

1. **Check Render logs first** - they're usually very informative
2. **Look for error messages** - search for "Error" or "Exception"
3. **Verify environment variables** - make sure all 3 URLs are set
4. **Test connections locally** - psql and redis-cli
5. **Check database credentials** - wrong password? wrong database?
6. **Verify file permissions** - does app user have read/write to media?

## ✅ Success Criteria

Your deployment is successful when:

✅ Service shows "Live"
✅ Build logs show no errors
✅ Runtime logs show no errors
✅ Homepage loads
✅ Database accessible
✅ Celery worker online
✅ Static files serve correctly
✅ No internal server errors

## 🎉 You're Done!

If all checks pass, congratulations! 🚀 Your TicketFlow is now running in production on Render with:

- PostgreSQL database on Neon
- Redis cache on Upstash
- Celery workers with Beat scheduler
- Gunicorn web server
- WhiteNoise static file serving
- Automatic deployments on git push

**Happy ticketing!** 🎫
