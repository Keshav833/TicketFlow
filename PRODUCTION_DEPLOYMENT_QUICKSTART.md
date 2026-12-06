# TicketFlow Production Deployment - Quick Start
## 30-Minute Checklist for Oracle Cloud Ubuntu VPS

---

## Pre-Deployment (5 minutes)

### On Your Local Machine
```bash
# 1. Generate SECRET_KEY
python3 -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# 2. Generate secure passwords
openssl rand -base64 32  # For DB and Redis

# 3. Have ready:
# - Your domain: keshavchauhan.in
# - Your server IP from Oracle Cloud console
# - Razorpay credentials (if using payments)
# - Email service credentials
```

### On Your Server (SSH into it)
```bash
# SSH command:
ssh ubuntu@your_instance_public_ip

# Check you're on Ubuntu 22.04
lsb_release -a

# Check architecture (should be aarch64 or x86_64)
uname -m
```

---

## Phase 1: System Setup (5 minutes)

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Docker & dependencies
sudo apt install -y \
    curl git htop ufw fail2ban \
    build-essential libssl-dev libffi-dev

# Configure firewall
sudo ufw enable
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 443/udp

# Install Docker (auto-detects ARM64/AMD64)
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
rm get-docker.sh

# Add docker group
sudo usermod -aG docker ubuntu

# Apply group changes
newgrp docker

# Verify Docker works
docker --version
docker run hello-world
```

---

## Phase 2: Clone & Configure (5 minutes)

```bash
# Clone repository
mkdir -p ~/projects && cd ~/projects
git clone https://github.com/yourusername/TicketFlow.git
cd TicketFlow

# Create directories
mkdir -p logs backups staticfiles media

# Copy and edit environment file
cp .env.production.example .env.production

# Edit with your values using nano or vim
nano .env.production
```

### Critical Values to Add to .env.production:
```env
SECRET_KEY=<your_generated_secret_key>
DJANGO_ALLOWED_HOSTS=keshavchauhan.in,www.keshavchauhan.in
CSRF_TRUSTED_ORIGINS=https://keshavchauhan.in,https://www.keshavchauhan.in
DB_PASSWORD=<32_char_random_password>
REDIS_PASSWORD=<32_char_random_password>
RAZORPAY_KEY_ID=<your_key>
RAZORPAY_KEY_SECRET=<your_secret>
RAZORPAY_WEBHOOK_SECRET=<your_webhook_secret>
EMAIL_HOST=smtp.gmail.com
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=<your_app_password>
CADDY_EMAIL=your-email@keshavchauhan.in
```

---

## Phase 3: Build & Deploy (10 minutes)

```bash
# Build Docker image (takes 3-5 min on ARM64)
docker compose -f docker-compose.production.yml build --no-cache

# Start all services
docker compose -f docker-compose.production.yml up -d

# Wait for services to stabilize
sleep 30

# Check all containers are running and healthy
docker compose -f docker-compose.production.yml ps

# Should show 6 services: db, redis, web, celery_worker, celery_beat, caddy
```

---

## Phase 4: Database Setup (3 minutes)

```bash
# Run migrations
docker compose -f docker-compose.production.yml exec -T web python manage.py migrate

# Create admin user (interactive)
docker compose -f docker-compose.production.yml exec web python manage.py createsuperuser

# When prompted:
# Username: admin
# Email: your-email@keshavchauhan.in
# Password: <strong_password>

# Collect static files
docker compose -f docker-compose.production.yml exec -T web python manage.py collectstatic --noinput
```

---

## Phase 5: DNS Setup (5 minutes)

### In Your Domain Registrar (Namecheap, GoDaddy, etc.)

Add these DNS records:

```
Type: A
Name: @ (or leave blank)
Value: <your_server_public_ip>
TTL: 3600

Type: CNAME
Name: www
Value: keshavchauhan.in
TTL: 3600
```

### Wait for DNS propagation (5-30 minutes)

```bash
# Test DNS resolution
nslookup keshavchauhan.in

# Keep retrying until it shows your server IP
# When ready:
curl -I https://keshavchauhan.in/
# Should eventually return 200 or redirect
```

---

## Phase 6: Verification (2 minutes)

```bash
# Check HTTPS is working
curl -I https://keshavchauhan.in/

# Check API
curl -s https://keshavchauhan.in/api/ | python -m json.tool | head

# Check static files
curl -I https://keshavchauhan.in/static/admin/css/base.css

# View logs for errors
docker compose -f docker-compose.production.yml logs --tail=100

# All should be working now!
```

---

## Success! 🎉

Your app is live at:
- **Main URL:** https://keshavchauhan.in
- **Admin Panel:** https://keshavchauhan.in/admin (login with superuser)
- **API:** https://keshavchauhan.in/api/

---

## Useful Daily Commands

```bash
# View logs
docker compose -f docker-compose.production.yml logs -f

# Restart a service
docker compose -f docker-compose.production.yml restart web

# View container status
docker compose -f docker-compose.production.yml ps

# Stop all services
docker compose -f docker-compose.production.yml down

# Start all services
docker compose -f docker-compose.production.yml up -d

# Run Django command
docker compose -f docker-compose.production.yml exec web python manage.py <command>

# Database backup
docker compose -f docker-compose.production.yml exec -T db pg_dump -U ticketflow_user ticketflow_prod > backup.sql

# Monitor resource usage
docker compose -f docker-compose.production.yml stats
```

---

## Common Issues & Fixes

### "Connection refused" on HTTPS
- Wait 5-10 minutes for DNS propagation
- Check: `nslookup keshavchauhan.in` returns your server IP
- Check firewall: `sudo ufw status`

### Static files returning 404
```bash
docker compose -f docker-compose.production.yml exec -T web python manage.py collectstatic --noinput
```

### Database migration errors
```bash
docker compose -f docker-compose.production.yml logs db
# Check database credentials in .env.production
```

### Services won't start
```bash
# Check logs
docker compose -f docker-compose.production.yml logs

# Restart
docker compose -f docker-compose.production.yml restart

# If still failing, check disk space
df -h
```

---

## Next Steps (Optional)

1. **Set up automated backups:**
```bash
sudo tee /usr/local/bin/backup-db.sh > /dev/null << 'EOF'
#!/bin/bash
docker compose -f ~/projects/TicketFlow/docker-compose.production.yml \
  exec -T db pg_dump -U ticketflow_user ticketflow_prod | gzip > ~/backups/backup_$(date +%Y%m%d).sql.gz
EOF

chmod +x /usr/local/bin/backup-db.sh

# Add to crontab (runs daily at 2 AM)
crontab -e
# Add line: 0 2 * * * /usr/local/bin/backup-db.sh
```

2. **Monitor with htop:**
```bash
htop
# Shows real-time server resource usage
```

3. **Enable automatic security updates:**
```bash
sudo apt install unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades
```

---

## Detailed Guides

For more details, see:
- `UBUNTU_DEPLOYMENT_GUIDE.md` - Full 90-minute step-by-step guide
- `DJANGO_PRODUCTION_SETTINGS.md` - Django configuration details
- `docker-compose.production.yml` - Service configuration
- `Dockerfile.production` - Image build configuration
- `Caddyfile` - HTTPS/SSL configuration

---

## Support Commands

```bash
# Access Django shell
docker compose -f docker-compose.production.yml exec web python manage.py shell

# Access database
docker compose -f docker-compose.production.yml exec db psql -U ticketflow_user -d ticketflow_prod

# View Caddy status
docker compose -f docker-compose.production.yml logs caddy

# Check SSL certificate
echo | openssl s_client -connect keshavchauhan.in:443 2>/dev/null | openssl x509 -noout -dates

# Monitor Celery tasks
docker compose -f docker-compose.production.yml exec celery_worker celery -A config inspect active
```

---

**Deployment Time:** ~30 minutes (plus 5-30 min for DNS propagation)

**Result:** Production-ready Django app with HTTPS, automatic SSL renewal, database backups, async tasks, and load-balanced architecture!

**Enjoy your production deployment! 🚀**

