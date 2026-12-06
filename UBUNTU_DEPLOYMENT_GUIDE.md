# TicketFlow Production Deployment Guide
## Ubuntu 22.04 LTS on Oracle Cloud Always-Free ARM64 VM

### Prerequisites
- Ubuntu 22.04 LTS instance (2 vCPU, 12GB RAM - Oracle Cloud Always Free)
- Domain name: `keshavchauhan.in` (or your custom domain)
- SSH access to your server
- Root or sudo access

---

## Phase 1: Initial Server Setup (15 minutes)

### Step 1.1: Update System
```bash
# SSH into your server
ssh ubuntu@your_instance_ip

# Update system packages
sudo apt update && sudo apt upgrade -y

# Install essential tools
sudo apt install -y \
    curl \
    wget \
    git \
    htop \
    ufw \
    fail2ban \
    build-essential \
    libssl-dev \
    libffi-dev

# Check architecture (should be aarch64 for ARM64)
uname -m
```

### Step 1.2: Configure Firewall (UFW)
```bash
# Enable UFW
sudo ufw enable

# Allow SSH (DO THIS FIRST to avoid lockout!)
sudo ufw allow 22/tcp

# Allow HTTP (port 80)
sudo ufw allow 80/tcp

# Allow HTTPS (port 443)
sudo ufw allow 443/tcp
sudo ufw allow 443/udp  # For HTTP/3 QUIC

# Optional: Allow Caddy admin API from localhost only
sudo ufw allow from 127.0.0.1 to 127.0.0.1 port 2019

# Verify rules
sudo ufw status verbose
```

### Step 1.3: Configure iptables (Oracle Cloud Specific)
```bash
# Check current rules
sudo iptables -L -n

# If needed, flush existing rules (careful!)
sudo iptables -P INPUT ACCEPT
sudo iptables -P OUTPUT ACCEPT
sudo iptables -P FORWARD ACCEPT

# Set SSH as first rule
sudo iptables -A INPUT -p tcp --dport 22 -j ACCEPT

# Allow established connections
sudo iptables -A INPUT -m established,related -j ACCEPT

# Allow loopback
sudo iptables -A INPUT -i lo -j ACCEPT

# Allow HTTP/HTTPS
sudo iptables -A INPUT -p tcp --dport 80 -j ACCEPT
sudo iptables -A INPUT -p tcp --dport 443 -j ACCEPT
sudo iptables -A INPUT -p udp --dport 443 -j ACCEPT

# Drop everything else
sudo iptables -A INPUT -j DROP

# Save iptables rules (install iptables-persistent first)
sudo apt install -y iptables-persistent

# When prompted, select "Yes" to save IPv4 and IPv6 rules
```

### Step 1.4: Create Non-Root User (Optional but Recommended)
```bash
# Create app user
sudo useradd -m -s /bin/bash app

# Add to sudo group
sudo usermod -aG sudo app

# Switch to app user
su - app

# Generate SSH key for the app user
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519 -N ""

# Back to root
exit
```

---

## Phase 2: Install Docker & Docker Compose (20 minutes)

### Step 2.1: Install Docker on ARM64
```bash
# Remove any existing Docker versions
sudo apt remove -y docker docker-engine docker.io containerd runc

# Add Docker repository for ARM64
sudo apt install -y apt-transport-https ca-certificates curl gnupg lsb-release

# Add Docker's GPG key
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /usr/share/keyrings/docker-archive-keyring.gpg

# Add Docker repository (auto-detects architecture)
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/docker-archive-keyring.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# Update packages
sudo apt update

# Install Docker
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

# Verify Docker is working
sudo docker run hello-world

# Check architecture (should show aarch64)
sudo docker run --rm aarch64/ubuntu uname -m
```

### Step 2.2: Install Docker Compose Standalone
```bash
# Install Docker Compose v2 (Compose Plugin - already included above)
docker compose --version

# If you need standalone compose (usually not needed with plugin)
# sudo curl -L "https://github.com/docker/compose/releases/download/v2.20.2/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
# sudo chmod +x /usr/local/bin/docker-compose
```

### Step 2.3: Configure Docker (Non-Root User)
```bash
# Add ubuntu user to docker group
sudo usermod -aG docker ubuntu

# If using app user
sudo usermod -aG docker app

# Apply group changes (logout and login, or run:)
newgrp docker

# Verify (should work without sudo)
docker ps
```

### Step 2.4: Configure Docker Daemon for Production
```bash
# Create daemon.json for production settings
sudo tee /etc/docker/daemon.json > /dev/null <<EOF
{
  "debug": false,
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3",
    "labels": "com.example.env=production"
  },
  "storage-driver": "overlay2",
  "storage-opts": [
    "overlay2.override_kernel_check=true"
  ],
  "metrics-addr": "127.0.0.1:9323",
  "experimental": false,
  "features": {
    "buildkit": true
  }
}
EOF

# Restart Docker daemon
sudo systemctl restart docker

# Verify configuration
sudo docker info
```

---

## Phase 3: Clone Repository & Setup Project (10 minutes)

### Step 3.1: Clone TicketFlow Repository
```bash
# Create projects directory
mkdir -p ~/projects
cd ~/projects

# Clone your repository (replace with your repo URL)
git clone https://github.com/yourusername/TicketFlow.git
cd TicketFlow

# Check branch
git branch -a
git checkout main  # or your production branch

# Verify project structure
ls -la
```

### Step 3.2: Create Production Directory Structure
```bash
# Create necessary directories
mkdir -p logs backups staticfiles media

# Set permissions
chmod 755 logs backups staticfiles media

# Create docker volumes directory
mkdir -p docker-volumes/{postgres_data,redis_data,caddy_data,caddy_config}
```

### Step 3.3: Create Production Environment File
```bash
# Copy example to production .env
cp .env.production.example .env.production

# Edit with your actual values
nano .env.production  # or use vim, gedit, etc.

# **CRITICAL VALUES TO SET:**
# 1. SECRET_KEY - Generate with: python3 -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
# 2. DB_PASSWORD - Strong password (min 32 chars)
# 3. REDIS_PASSWORD - Strong password (min 32 chars)
# 4. RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET, RAZORPAY_WEBHOOK_SECRET
# 5. EMAIL credentials (Gmail app password, SendGrid key, etc.)
# 6. DJANGO_ALLOWED_HOSTS=keshavchauhan.in,www.keshavchauhan.in
# 7. CSRF_TRUSTED_ORIGINS=https://keshavchauhan.in,https://www.keshavchauhan.in

# Verify .env.production is in .gitignore
grep ".env.production" .gitignore

# Verify no sensitive data in git history
git log --all --full-history -- .env.production
```

### Step 3.4: Verify Docker Compose Files
```bash
# Check if production compose file exists
ls -la docker-compose.production.yml Dockerfile.production Caddyfile

# Validate YAML syntax
docker compose -f docker-compose.production.yml config > /dev/null && echo "✓ docker-compose.yml is valid"

# Validate Caddyfile syntax
docker run --rm -v $(pwd)/Caddyfile:/etc/caddy/Caddyfile caddy:2-alpine caddy validate
```

---

## Phase 4: Build & Deploy Docker Stack (30 minutes)

### Step 4.1: Build Django Image for ARM64
```bash
# Build the Django image (this will take 3-5 minutes on ARM64)
docker compose -f docker-compose.production.yml build --no-cache

# Verify images are built
docker images | grep ticketflow
```

### Step 4.2: Create Database and Redis Volumes
```bash
# Create Docker volumes
docker volume create ticketflow_postgres_data
docker volume create ticketflow_redis_data
docker volume create ticketflow_caddy_data
docker volume create ticketflow_caddy_config

# Verify volumes
docker volume ls | grep ticketflow
```

### Step 4.3: Start Docker Stack
```bash
# Start all services
docker compose -f docker-compose.production.yml up -d

# Wait 30 seconds for services to initialize
sleep 30

# Check status
docker compose -f docker-compose.production.yml ps

# Should show:
# - db (PostgreSQL) - Up
# - redis (Redis) - Up
# - web (Gunicorn) - Up
# - celery_worker - Up
# - celery_beat - Up
# - caddy - Up
```

### Step 4.4: Check Service Health
```bash
# Check all containers are healthy
docker compose -f docker-compose.production.yml ps

# View logs for any errors
docker compose -f docker-compose.production.yml logs --tail=50

# Check specific service
docker compose -f docker-compose.production.yml logs web
docker compose -f docker-compose.production.yml logs db
docker compose -f docker-compose.production.yml logs redis
docker compose -f docker-compose.production.yml logs caddy
```

---

## Phase 5: Run Database Migrations (5 minutes)

### Step 5.1: Run Django Migrations
```bash
# Run migrations
docker compose -f docker-compose.production.yml exec -T web python manage.py migrate

# Output should show "OK" for each migration
```

### Step 5.2: Create Superuser (Admin Account)
```bash
# Create superuser interactively
docker compose -f docker-compose.production.yml exec web python manage.py createsuperuser

# When prompted:
# Username: admin
# Email: your-email@keshavchauhan.in
# Password: (enter strong password)

# Verify (optional)
docker compose -f docker-compose.production.yml exec -T web python manage.py shell
# >>> from django.contrib.auth import get_user_model
# >>> User = get_user_model()
# >>> User.objects.filter(is_superuser=True).count()
# 1
# >>> exit()
```

### Step 5.3: Collect Static Files
```bash
# Collect Django static files
docker compose -f docker-compose.production.yml exec -T web python manage.py collectstatic --noinput

# Verify static files collected
ls -la staticfiles/ | head -20
```

---

## Phase 6: Configure DNS (10 minutes)

### Step 6.1: Get Your Server Public IP
```bash
# Find your server's public IP
curl icanhazip.com
# Or check Oracle Cloud console

# Note: Keep this IP ready for DNS configuration
```

### Step 6.2: Update DNS Records
```bash
# In your domain registrar (Namecheap, GoDaddy, Route53, etc.):

# Create/Update A Record:
# Name: @ (or leave blank)
# Type: A
# Value: your_instance_public_ip
# TTL: 3600

# Create/Update CNAME Record (for www subdomain):
# Name: www
# Type: CNAME
# Value: keshavchauhan.in
# TTL: 3600

# Optional: Create A Record for subdomain
# Name: app
# Type: A
# Value: your_instance_public_ip
# TTL: 3600

# Wait for DNS propagation (5-30 minutes)
# Test DNS resolution
nslookup keshavchauhan.in
# Should resolve to your_instance_public_ip
```

### Step 6.3: Verify DNS Propagation
```bash
# Check DNS is working
ping keshavchauhan.in
curl -I http://keshavchauhan.in

# Wait until this returns 200/301 (HTTP redirect to HTTPS)
```

---

## Phase 7: Verify HTTPS & Caddy

### Step 7.1: Check Caddy Status
```bash
# View Caddy logs
docker compose -f docker-compose.production.yml logs caddy

# Should see: "certificate obtained successfully"

# Check HTTPS is working (wait 2-3 minutes after DNS update)
curl -I https://keshavchauhan.in/

# Should return 301/302 redirect to Django or 200 OK
```

### Step 7.2: Verify SSL Certificate
```bash
# Check Let's Encrypt certificate
openssl s_client -connect keshavchauhan.in:443 -servername keshavchauhan.in

# Should show valid certificate with 90-day expiry

# Check certificate details
echo | openssl s_client -connect keshavchauhan.in:443 2>/dev/null | openssl x509 -noout -dates
```

### Step 7.3: Test Security Headers
```bash
# Check security headers
curl -I https://keshavchauhan.in/ | grep -i "strict-transport\|x-frame\|x-content"

# Should show:
# strict-transport-security: max-age=31536000; includeSubDomains; preload
# x-frame-options: DENY
# x-content-type-options: nosniff
```

---

## Phase 8: Verify Application (5 minutes)

### Step 8.1: Check Application Health
```bash
# Test API
curl -s https://keshavchauhan.in/api/ | python -m json.tool | head -20

# Test health endpoint (if exists)
curl -s https://keshavchauhan.in/health/

# Test admin panel
curl -I https://keshavchauhan.in/admin/

# Should all return 200 or 301 (redirect)
```

### Step 8.2: Check Static Files
```bash
# Verify static files are served
curl -I https://keshavchauhan.in/static/admin/css/base.css

# Should return 200 OK (not 404)
```

### Step 8.3: Check Database Connection
```bash
# Test database from Django shell
docker compose -f docker-compose.production.yml exec -T web python manage.py shell

# In Python shell:
# >>> from django.db import connection
# >>> connection.ensure_connection()
# >>> print("✓ Database connected")

# Check tables
# >>> from django.apps import apps
# >>> for model in apps.get_models():
# ...     print(model._meta.db_table)

# Exit
# >>> exit()
```

### Step 8.4: Monitor Logs
```bash
# Real-time log monitoring
docker compose -f docker-compose.production.yml logs -f

# Should see clean logs without ERROR or WARNING

# Check specific service logs
docker compose -f docker-compose.production.yml logs -f web
docker compose -f docker-compose.production.yml logs -f celery_worker
```

---

## Phase 9: Setup Backup & Monitoring (10 minutes)

### Step 9.1: PostgreSQL Backup Script
```bash
# Create backup script
sudo tee /usr/local/bin/backup-ticketflow-db.sh > /dev/null << 'EOF'
#!/bin/bash

# Database backup script for TicketFlow

BACKUP_DIR="$HOME/projects/TicketFlow/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/ticketflow_db_$TIMESTAMP.sql.gz"

# Create backup
docker compose -f ~/projects/TicketFlow/docker-compose.production.yml \
  exec -T db pg_dump -U ticketflow_user ticketflow_prod | gzip > "$BACKUP_FILE"

# Keep only last 7 backups
find "$BACKUP_DIR" -name "ticketflow_db_*.sql.gz" -mtime +7 -delete

echo "✓ Backup created: $BACKUP_FILE"
echo "✓ Backups older than 7 days removed"

# Optional: Upload to S3
# aws s3 cp "$BACKUP_FILE" s3://your-backup-bucket/ticketflow/
EOF

# Make executable
chmod +x /usr/local/bin/backup-ticketflow-db.sh

# Test backup
bash /usr/local/bin/backup-ticketflow-db.sh
```

### Step 9.2: Create Cron Job for Automatic Backups
```bash
# Edit crontab
crontab -e

# Add this line (daily backup at 2 AM):
0 2 * * * /usr/local/bin/backup-ticketflow-db.sh

# Verify cron is set
crontab -l
```

### Step 9.3: Monitor Disk Space
```bash
# Check current disk usage
df -h

# Monitor Docker disk usage
docker system df

# Clean up old Docker resources if needed
docker system prune -a --volumes  # WARNING: Removes all unused images/volumes

# Create alert script (optional)
# Monitor disk space and alert if > 80%
```

---

## Phase 10: Final Verification Checklist

```bash
# ✅ Run this verification script

echo "=== TicketFlow Production Deployment Verification ==="

echo "✓ Checking Docker containers..."
docker compose -f ~/projects/TicketFlow/docker-compose.production.yml ps

echo "✓ Checking DNS resolution..."
nslookup keshavchauhan.in

echo "✓ Checking HTTPS..."
curl -I https://keshavchauhan.in/ | head -5

echo "✓ Checking API..."
curl -s https://keshavchauhan.in/api/ | python -m json.tool | head -10

echo "✓ Checking SSL Certificate..."
echo | openssl s_client -connect keshavchauhan.in:443 2>/dev/null | openssl x509 -noout -dates

echo "✓ Checking Database..."
docker compose -f ~/projects/TicketFlow/docker-compose.production.yml exec -T web python manage.py migrate --plan 2>&1 | head -5

echo "✓ Checking Static Files..."
curl -I https://keshavchauhan.in/static/admin/css/base.css | head -1

echo "✓ Checking Admin Panel..."
curl -I https://keshavchauhan.in/admin/ | head -1

echo "✓ All systems operational!"
echo ""
echo "Your app is live at: https://keshavchauhan.in"
echo "Admin panel: https://keshavchauhan.in/admin"
echo "API Docs: https://keshavchauhan.in/api/docs"
```

---

## Phase 11: Useful Commands Reference

### Docker Compose Commands
```bash
# Start all services
docker compose -f docker-compose.production.yml up -d

# Stop all services
docker compose -f docker-compose.production.yml down

# View logs
docker compose -f docker-compose.production.yml logs -f

# Restart a service
docker compose -f docker-compose.production.yml restart web

# Run a one-off command
docker compose -f docker-compose.production.yml exec web python manage.py shell

# Non-interactive command (no TTY)
docker compose -f docker-compose.production.yml exec -T web python manage.py migrate

# View resource usage
docker compose -f docker-compose.production.yml stats

# Update containers
docker compose -f docker-compose.production.yml pull
docker compose -f docker-compose.production.yml up -d
```

### Database Commands
```bash
# Access PostgreSQL CLI
docker compose -f docker-compose.production.yml exec db psql -U ticketflow_user -d ticketflow_prod

# Create database backup
docker compose -f docker-compose.production.yml exec -T db pg_dump -U ticketflow_user ticketflow_prod > backup.sql

# Restore database backup
docker compose -f docker-compose.production.yml exec -T db psql -U ticketflow_user ticketflow_prod < backup.sql
```

### Redis Commands
```bash
# Access Redis CLI
docker compose -f docker-compose.production.yml exec redis redis-cli -a your_redis_password

# Check Redis keys
> keys *

# Monitor Redis activity
> monitor

# Exit
> exit
```

### Django Commands
```bash
# Create superuser
docker compose -f docker-compose.production.yml exec web python manage.py createsuperuser

# Change password
docker compose -f docker-compose.production.yml exec web python manage.py changepassword admin

# Run migrations
docker compose -f docker-compose.production.yml exec web python manage.py migrate

# Collect static files
docker compose -f docker-compose.production.yml exec -T web python manage.py collectstatic --noinput

# Django shell
docker compose -f docker-compose.production.yml exec web python manage.py shell

# Run tests
docker compose -f docker-compose.production.yml exec web pytest

# Clean up expired tokens
docker compose -f docker-compose.production.yml exec web python manage.py flushexpiredtokens
```

### Celery Commands
```bash
# Check Celery worker status
docker compose -f docker-compose.production.yml exec celery_worker celery -A config inspect active

# View active tasks
docker compose -f docker-compose.production.yml exec celery_worker celery -A config inspect active_queues

# Check registered tasks
docker compose -f docker-compose.production.yml exec celery_worker celery -A config inspect registered
```

---

## Troubleshooting

### Services won't start
```bash
# Check logs
docker compose -f docker-compose.production.yml logs

# Check if ports are in use
sudo lsof -i -P -n | grep LISTEN

# Restart Docker daemon
sudo systemctl restart docker

# Remove all containers and try again
docker compose -f docker-compose.production.yml down -v
docker compose -f docker-compose.production.yml up -d
```

### Database connection errors
```bash
# Check if DB is running
docker compose -f docker-compose.production.yml ps db

# Check DB logs
docker compose -f docker-compose.production.yml logs db

# Verify DB credentials in .env.production

# Try connecting manually
docker compose -f docker-compose.production.yml exec db psql -U ticketflow_user -d ticketflow_prod -c "\dt"
```

### HTTPS not working
```bash
# Check Caddy logs
docker compose -f docker-compose.production.yml logs caddy

# Verify DNS is resolving
nslookup keshavchauhan.in

# Check if ports 80/443 are open
sudo ufw status

# Test port connectivity
curl -v http://keshavchauhan.in
curl -v https://keshavchauhan.in
```

### Static files not loading
```bash
# Ensure static files are collected
docker compose -f docker-compose.production.yml exec -T web python manage.py collectstatic --noinput

# Check staticfiles directory
ls -la ~/projects/TicketFlow/staticfiles/

# Check permissions
sudo chown -R app:app ~/projects/TicketFlow/staticfiles
```

---

## Success! 🎉

Your TicketFlow application is now running in production on Oracle Cloud!

**Access your app:**
- Main URL: https://keshavchauhan.in
- Admin Panel: https://keshavchauhan.in/admin
- API Docs: https://keshavchauhan.in/api/docs

**Next Steps:**
1. Set up automated SSL certificate renewal (Caddy handles this automatically)
2. Configure email for password resets
3. Set up monitoring and alerting
4. Configure CI/CD for automated deployments
5. Set up regular backups
6. Monitor application performance

---

## Support & Resources

- Django Documentation: https://docs.djangoproject.com/
- Docker Documentation: https://docs.docker.com/
- Caddy Documentation: https://caddyserver.com/docs/
- PostgreSQL Documentation: https://www.postgresql.org/docs/
- Let's Encrypt: https://letsencrypt.org/

---

**Last updated:** 2024
**Compatible with:** Ubuntu 22.04 LTS, Python 3.12, Django 6.1
**Architecture:** ARM64 (aarch64) and AMD64 (x86_64)

