# TicketFlow - Complete End-to-End Deployment Guide

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Local Development Setup](#local-development-setup)
3. [Database Setup](#database-setup)
4. [Backend Deployment](#backend-deployment)
5. [Frontend Deployment](#frontend-deployment)
6. [Docker Deployment](#docker-deployment)
7. [Production Deployment](#production-deployment)
8. [Configuration & Environment](#configuration--environment)
9. [Monitoring & Maintenance](#monitoring--maintenance)
10. [Troubleshooting](#troubleshooting)
11. [Scaling Strategies](#scaling-strategies)

---

# Prerequisites

## System Requirements

### For Local Development

| Component | Specification |
|-----------|---------------|
| **OS** | Windows 10/11, macOS, or Linux (Ubuntu 20.04+) |
| **CPU** | 2+ cores minimum, 4+ cores recommended |
| **RAM** | 8 GB minimum, 16 GB recommended |
| **Disk** | 50 GB SSD for development environment |
| **Internet** | Stable 5+ Mbps connection |

### For Production

| Component | Specification |
|-----------|---------------|
| **OS** | Ubuntu 22.04 LTS or similar |
| **CPU** | 4+ vCPU for app server, 8+ for database |
| **RAM** | 8+ GB for app, 16+ GB for database |
| **Disk** | 100+ GB SSD for database, 50+ GB for app |
| **Network** | 10+ Mbps dedicated connection |

## Required Software (Local Development)

### Windows Users

```powershell
# Install Chocolatey (if not installed)
# Run PowerShell as Administrator:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
irm https://community.chocolatey.org/install.ps1 | iex

# Install requirements
choco install python git docker-desktop postgresql redis
```

### macOS Users

```bash
# Install Homebrew (if not installed)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install requirements
brew install python git docker postgresql redis
```

### Linux Users (Ubuntu)

```bash
# Update package list
sudo apt update

# Install requirements
sudo apt install -y python3 python3-pip python3-venv git \
                   docker.io docker-compose postgresql-client redis-tools

# Start Docker service
sudo systemctl start docker
sudo systemctl enable docker

# Add user to docker group (optional, for non-sudo use)
sudo usermod -aG docker $USER
newgrp docker
```

## Verify Installations

```bash
# Check Python
python --version  # Should be 3.11+

# Check Git
git --version

# Check Docker
docker --version
docker compose version

# Check Docker Desktop is running (Windows/macOS)
docker ps  # Should list containers without error
```

---

# Local Development Setup

## Step 1: Clone the Repository

```bash
# Navigate to your projects directory
cd D:\Github_Repos  # Windows
cd ~/projects       # macOS/Linux

# Clone the repository
git clone https://github.com/yourusername/TicketFlow.git
cd TicketFlow

# Check branch
git branch  # Should show main/master as default
git log --oneline -5  # View recent commits
```

## Step 2: Create Python Virtual Environment

### Windows (PowerShell)

```powershell
# Create virtual environment
python -m venv venv

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Verify activation (should show (venv) prefix)
# If you get execution policy error, run:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
# Then try activation again
```

### macOS/Linux (Bash)

```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Verify activation (should show (venv) prefix)
```

## Step 3: Install Python Dependencies

```bash
# Upgrade pip
pip install --upgrade pip setuptools wheel

# Install required packages
pip install -r requirements.txt

# Verify installation
pip list | grep -i django  # Should show Django 6.1.2
pip list | grep -i celery  # Should show Celery 5.5.3
```

## Step 4: Create Environment Configuration

```bash
# Copy the example environment file
cp .env.example .env  # macOS/Linux
copy .env.example .env  # Windows (PowerShell)

# Edit .env with your local configuration
# Use your favorite editor: VSCode, Sublime, Vim, etc.
nano .env  # Linux/macOS
code .env  # VSCode
```

### Configure .env for Local Development

```bash
# Django Settings
SECRET_KEY=your-long-random-secret-key-here-min-50-chars
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,*.local
THROTTLE_ENABLED=1

# PostgreSQL - Local
DB_NAME=ticketflow_dev
DB_USER=ticketflow
DB_PASSWORD=your-secure-local-password
DB_HOST=127.0.0.1
DB_PORT=5432

# Redis - Local
REDIS_URL=redis://127.0.0.1:6379
CELERY_BROKER_URL=redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND=redis://127.0.0.1:6379/1

# Razorpay - Test Mode Credentials
RAZORPAY_KEY_ID=your_razorpay_test_key_id
RAZORPAY_KEY_SECRET=your_razorpay_test_secret
RAZORPAY_WEBHOOK_SECRET=your_webhook_secret

# Email - Console Backend (for development)
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
DEFAULT_FROM_EMAIL=noreply@ticketflow.local

# Optional: SendGrid for Production
# SENDGRID_API_KEY=your_sendgrid_api_key
# EMAIL_BACKEND=sendgrid_backend.SendgridBackend
```

### Generate SECRET_KEY

```python
# Run Python in terminal
python

# In Python shell
from django.core.management.utils import get_random_secret_key
secret_key = get_random_secret_key()
print(secret_key)
# Copy the output and paste into .env

exit()
```

---

# Database Setup

## Option 1: Local PostgreSQL (Windows/macOS/Linux)

### Windows (via PostgreSQL Installer)

```powershell
# 1. Download from https://www.postgresql.org/download/windows/
# 2. Run installer with these settings:
#    - Installation Directory: C:\Program Files\PostgreSQL\15
#    - Port: 5432
#    - Superuser Password: [Your secure password]
#    - Service: Yes (auto-start)

# 3. Verify installation
psql --version  # Should show postgres 15.x

# 4. Connect to PostgreSQL
psql -U postgres

# In PostgreSQL shell:
CREATE DATABASE ticketflow_dev;
CREATE USER ticketflow WITH PASSWORD 'your-secure-password';
GRANT ALL PRIVILEGES ON DATABASE ticketflow_dev TO ticketflow;
ALTER ROLE ticketflow SET client_encoding TO 'utf8';
ALTER ROLE ticketflow SET default_transaction_isolation TO 'read committed';
ALTER ROLE ticketflow SET default_transaction_deferrable TO on;
\q
```

### macOS (via Homebrew)

```bash
# Install PostgreSQL
brew install postgresql@15

# Start PostgreSQL service
brew services start postgresql@15

# Create database and user
createdb ticketflow_dev

psql ticketflow_dev

# In PostgreSQL shell (same commands as above)
CREATE USER ticketflow WITH PASSWORD 'your-secure-password';
GRANT ALL PRIVILEGES ON DATABASE ticketflow_dev TO ticketflow;
ALTER ROLE ticketflow SET client_encoding TO 'utf8';
ALTER ROLE ticketflow SET default_transaction_isolation TO 'read committed';
\q
```

### Linux (Ubuntu)

```bash
# Install PostgreSQL
sudo apt install -y postgresql postgresql-contrib

# Start PostgreSQL service
sudo systemctl start postgresql
sudo systemctl enable postgresql

# Create database and user
sudo -u postgres psql

# In PostgreSQL shell (same commands as above)
CREATE DATABASE ticketflow_dev;
CREATE USER ticketflow WITH PASSWORD 'your-secure-password';
GRANT ALL PRIVILEGES ON DATABASE ticketflow_dev TO ticketflow;
ALTER ROLE ticketflow SET client_encoding TO 'utf8';
ALTER ROLE ticketflow SET default_transaction_isolation TO 'read committed';
\q
```

### Verify Database Connection

```bash
# Test connection
psql -U ticketflow -d ticketflow_dev -h 127.0.0.1

# If successful, you should see:
# psql (15.x)
# Type "help" for help.
# ticketflow_dev=>

# Exit
\q
```

## Option 2: Docker PostgreSQL (Recommended for Development)

```bash
# Pull PostgreSQL image
docker pull postgres:15

# Run PostgreSQL container
docker run -d \
  --name ticketflow_db \
  -e POSTGRES_DB=ticketflow_dev \
  -e POSTGRES_USER=ticketflow \
  -e POSTGRES_PASSWORD=your-secure-password \
  -p 5432:5432 \
  -v postgres_data:/var/lib/postgresql/data \
  postgres:15

# Verify container is running
docker ps | grep ticketflow_db

# Test connection
psql -U ticketflow -d ticketflow_dev -h 127.0.0.1
```

## Setup Redis Locally

### Windows (via Docker - Recommended)

```powershell
# Pull Redis image
docker pull redis:7-alpine

# Run Redis container
docker run -d `
  --name ticketflow_redis `
  -p 6379:6379 `
  -v redis_data:/data `
  redis:7-alpine

# Verify container
docker ps | Select-String ticketflow_redis
```

### macOS (via Homebrew)

```bash
# Install Redis
brew install redis

# Start Redis service
brew services start redis

# Test connection
redis-cli ping  # Should return PONG
```

### Linux (Ubuntu)

```bash
# Install Redis
sudo apt install -y redis-server

# Start Redis service
sudo systemctl start redis-server
sudo systemctl enable redis-server

# Test connection
redis-cli ping  # Should return PONG
```

---

# Backend Deployment

## Step 1: Run Migrations

```bash
# Activate virtual environment (if not already)
source venv/bin/activate  # macOS/Linux
.\venv\Scripts\Activate.ps1  # Windows

# Run all migrations
python manage.py migrate

# Output should show:
# Operations to perform:
#   Apply all migrations: accounts, events, bookings, core, ...
# Running migrations:
#   Applying accounts.0001_initial... OK
#   ...
```

## Step 2: Create Superuser (Admin)

```bash
# Create superuser account
python manage.py createsuperuser

# Follow prompts:
# Username: admin
# Email: admin@example.com
# Password: (enter secure password)
# Password (again): (confirm password)
```

## Step 3: Seed Test Data

```bash
# Load benchmark data for testing
python manage.py seed_benchmark_data

# This creates:
# - 200 published events
# - 4 venues with 1,000 seats each
# - Ticket tiers and seating inventory
# Output: "Successfully seeded 200 events..."
```

## Step 4: Collect Static Files

```bash
# Collect static files (CSS, JS, images)
python manage.py collectstatic --noinput

# Output should show:
# "X static files copied to..."
```

## Step 5: Start Development Server

### Terminal 1: Django Development Server

```bash
# Activate virtual environment
source venv/bin/activate  # macOS/Linux
.\venv\Scripts\Activate.ps1  # Windows

# Start Django development server
python manage.py runserver 127.0.0.1:8000

# Output:
# Starting development server at http://127.0.0.1:8000/
# Quit the server with CONTROL-C.
```

### Terminal 2: Celery Worker

```bash
# In a new terminal, activate virtual environment
source venv/bin/activate  # macOS/Linux
.\venv\Scripts\Activate.ps1  # Windows

# Start Celery worker
celery -A config worker -l info

# Output:
# celery@hostname ready. Waiting for commands.
```

### Terminal 3: Celery Beat (Scheduler)

```bash
# In another new terminal, activate virtual environment
source venv/bin/activate  # macOS/Linux
.\venv\Scripts\Activate.ps1  # Windows

# Start Celery Beat scheduler
celery -A config beat -l info

# Output:
# celery beat v5.5.3 (...) is starting.
```

## Step 6: Access the Application

### Web Interface

```
API Root:          http://localhost:8000/api/
Swagger Docs:      http://localhost:8000/api/docs/
ReDoc Docs:        http://localhost:8000/api/redoc/
Admin Panel:       http://localhost:8000/admin/
```

### Test API Health

```bash
# In a new terminal
curl http://localhost:8000/api/health/

# Or using Python
python -c "
import requests
response = requests.get('http://localhost:8000/api/events/')
print(response.status_code, response.json()[:100])
"
```

---

# Frontend Deployment

## Step 1: Navigate to Frontend Directory

```bash
cd frontend

# Check if Node.js is installed
node --version  # Should be v18+
npm --version   # Should be v9+

# If not installed:
# Windows: choco install nodejs
# macOS: brew install node
# Linux: sudo apt install nodejs npm
```

## Step 2: Setup Frontend Environment

```bash
# Copy environment file
cp .env.example .env

# Edit .env configuration
code .env  # or use your editor

# Content of .env:
VITE_API_URL=http://localhost:8000
VITE_API_TIMEOUT=30000
```

## Step 3: Install Frontend Dependencies

```bash
# Install npm packages
npm install

# This creates node_modules/ and updates package-lock.json
# Should take 2-3 minutes
```

## Step 4: Run Frontend Development Server

```bash
# Start Vite development server
npm run dev

# Output:
# VITE v5.x.x  ready in xxx ms
# ➜  Local:   http://localhost:5173/
# ➜  press h to show help
```

## Step 5: Access Frontend

```
Frontend URL:  http://localhost:5173/
API Proxy:     http://localhost:5173/ (auto-proxies to :8000)
```

## Step 6: Build for Production

```bash
# Create production build
npm run build

# Output:
# ✓ 1234 modules transformed. xxx ms
# dist/index.html                   15.23 kB │ gzip:  5.02 kB
# dist/assets/index-abc123.js     150.45 kB │ gzip: 45.23 kB
# ✓ built in 15.23s

# View build output
ls -la dist/
```

---

# Docker Deployment

## Step 1: Verify Docker Installation

```bash
# Check Docker
docker --version
docker compose version
docker ps  # Should show no error

# If Docker Desktop not running:
# Windows/macOS: Start Docker Desktop application
# Linux: sudo systemctl start docker
```

## Step 2: Build and Start Containers

### Full Stack with Docker Compose

```bash
# From project root directory
cd D:\Github_Repos\TicketFlow  # Windows
cd ~/projects/TicketFlow       # macOS/Linux

# Build images
docker compose build

# Start all services
docker compose up -d

# Output:
# [+] Running 5/5
#  ✔ Container ticketflow-db-1      Started
#  ✔ Container ticketflow-redis-1   Started
#  ✔ Container ticketflow-web-1     Started
#  ✔ Container ticketflow-worker-1  Started
#  ✔ Container ticketflow-beat-1    Started
```

## Step 3: Verify Containers

```bash
# List running containers
docker compose ps

# Should show:
# NAME                COMMAND               STATUS
# ticketflow-db-1     "postgres ..."        Up
# ticketflow-redis-1  "redis-server ..."    Up
# ticketflow-web-1    "python manage.py..." Up
# ticketflow-worker-1 "celery worker ..."   Up
# ticketflow-beat-1   "celery beat ..."     Up
```

## Step 4: Run Migrations in Container

```bash
# Apply database migrations
docker compose exec web python manage.py migrate

# Create superuser
docker compose exec web python manage.py createsuperuser

# Seed data
docker compose exec web python manage.py seed_benchmark_data
```

## Step 5: View Logs

```bash
# View all logs
docker compose logs -f

# View specific service logs
docker compose logs -f web      # Django app
docker compose logs -f worker   # Celery worker
docker compose logs -f beat     # Celery Beat
docker compose logs -f db       # PostgreSQL
docker compose logs -f redis    # Redis

# Exit logs: Ctrl+C
```

## Step 6: Access Application

Same as local development:
- API: http://localhost:8000/api/
- Swagger: http://localhost:8000/api/docs/
- Admin: http://localhost:8000/admin/

## Step 7: Common Docker Commands

```bash
# Stop all containers
docker compose stop

# Start all containers
docker compose start

# Restart all containers
docker compose restart

# Remove containers (keeps volumes)
docker compose down

# Remove containers and volumes (WARNING: deletes data)
docker compose down -v

# View container resource usage
docker stats

# Execute command in container
docker compose exec web python manage.py shell

# View container logs (last 100 lines)
docker compose logs --tail 100 web

# Build specific service
docker compose build web

# Rebuild image (ignore cache)
docker compose build --no-cache web
```

---

# Production Deployment

## Overview

Production deployment involves:
1. Cloud provider (AWS, DigitalOcean, Heroku, etc.)
2. Reverse proxy (Nginx)
3. WSGI application server (Gunicorn)
4. SSL/TLS certificates (Let's Encrypt)
5. Monitoring and logging
6. Backups and disaster recovery

## Option 1: Heroku Deployment (Easiest)

### Step 1: Install Heroku CLI

```bash
# Windows
choco install heroku-cli

# macOS
brew install heroku

# Linux
curl https://cli.heroku.com/install.sh | sh

# Verify installation
heroku --version
```

### Step 2: Create Heroku App

```bash
# Login to Heroku
heroku login

# Create app
heroku create ticketflow-prod

# View app details
heroku apps:info ticketflow-prod
```

### Step 3: Configure Environment Variables

```bash
# Set environment variables on Heroku
heroku config:set DJANGO_DEBUG=0 --app ticketflow-prod
heroku config:set SECRET_KEY=your-production-secret-key
heroku config:set DJANGO_ALLOWED_HOSTS=ticketflow-prod.herokuapp.com
heroku config:set RAZORPAY_KEY_ID=your_razorpay_key
heroku config:set RAZORPAY_KEY_SECRET=your_razorpay_secret

# View all config vars
heroku config --app ticketflow-prod
```

### Step 4: Setup Database on Heroku

```bash
# Add PostgreSQL addon
heroku addons:create heroku-postgresql:standard-0 --app ticketflow-prod

# This automatically sets DATABASE_URL

# Add Redis addon
heroku addons:create heroku-redis:premium-0 --app ticketflow-prod
```

### Step 5: Deploy Application

```bash
# From project root
git push heroku main  # or master

# View deployment logs
heroku logs --tail --app ticketflow-prod

# Run migrations
heroku run python manage.py migrate --app ticketflow-prod

# Create superuser
heroku run python manage.py createsuperuser --app ticketflow-prod

# View app
heroku open --app ticketflow-prod
```

## Option 2: AWS Deployment (Using EC2 + RDS + ElastiCache)

### Step 1: Launch EC2 Instance

```bash
# AWS Console: https://console.aws.amazon.com/

# 1. Go to EC2 Dashboard
# 2. Click "Launch Instance"
# 3. Configure:
#    - AMI: Ubuntu 22.04 LTS (free tier eligible)
#    - Instance Type: t3.micro (free tier)
#    - Storage: 30 GB gp3
#    - Security Group: Allow SSH (22), HTTP (80), HTTPS (443), Custom TCP (8000)
#    - Key Pair: Create new or use existing
# 4. Launch and download .pem file
```

### Step 2: Connect to EC2 Instance

```bash
# Change permissions on key file
chmod 400 your-key.pem  # macOS/Linux

# SSH into instance
ssh -i your-key.pem ubuntu@your-ec2-ip

# Or using Windows:
# Download PuTTY: https://www.putty.org/
# Convert .pem to .ppk using PuTTYgen
# Connect via PuTTY with username "ubuntu"
```

### Step 3: Setup EC2 Instance

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install dependencies
sudo apt install -y python3-pip python3-venv postgresql-client redis-tools git nginx

# Install Docker (optional but recommended)
sudo apt install -y docker.io docker-compose
sudo usermod -aG docker $USER

# Clone repository
git clone https://github.com/yourusername/TicketFlow.git
cd TicketFlow

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install gunicorn (WSGI server)
pip install gunicorn
```

### Step 4: Setup RDS Database

```bash
# AWS Console: RDS Dashboard
# 1. Click "Create Database"
# 2. Configure:
#    - Engine: PostgreSQL 15
#    - Instance Class: db.t3.micro (free tier)
#    - Storage: 20 GB
#    - Availability: Single-AZ
#    - Security: Create new security group
#    - Database name: ticketflow_prod
#    - Username: ticketflow
#    - Password: [Strong password]
# 3. Create database
# 4. Wait 5-10 minutes for creation

# From EC2 instance, test connection:
psql -h your-rds-endpoint.amazonaws.com \
     -U ticketflow \
     -d ticketflow_prod
```

### Step 5: Setup ElastiCache Redis

```bash
# AWS Console: ElastiCache Dashboard
# 1. Click "Create Cluster"
# 2. Configure:
#    - Engine: Redis
#    - Node Type: cache.t3.micro
#    - Number of Nodes: 1
#    - Availability Zones: Single-AZ
# 3. Create
# 4. Note the endpoint

# From EC2, test connection:
redis-cli -h your-redis-endpoint.cache.amazonaws.com -p 6379
# Type: ping
# Should return: PONG
```

### Step 6: Configure Application for Production

```bash
# On EC2 instance, create .env.production
nano .env.production

# Configure for production:
SECRET_KEY=your-production-secret-key
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=your-domain.com,www.your-domain.com
DB_HOST=your-rds-endpoint.amazonaws.com
DB_NAME=ticketflow_prod
DB_USER=ticketflow
DB_PASSWORD=your-rds-password
REDIS_URL=redis://your-redis-endpoint.cache.amazonaws.com:6379
RAZORPAY_KEY_ID=your_razorpay_key
RAZORPAY_KEY_SECRET=your_razorpay_secret
DJANGO_SECURE_SSL_REDIRECT=1
SESSION_COOKIE_SECURE=1
CSRF_COOKIE_SECURE=1
```

### Step 7: Setup Nginx Reverse Proxy

```bash
# On EC2, create Nginx config
sudo nano /etc/nginx/sites-available/ticketflow

# Configure Nginx:
upstream ticketflow_app {
    server 127.0.0.1:8000;
}

server {
    listen 80;
    server_name your-domain.com www.your-domain.com;

    client_max_body_size 50M;

    location / {
        proxy_pass http://ticketflow_app;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /static/ {
        alias /home/ubuntu/TicketFlow/staticfiles/;
    }

    location /media/ {
        alias /home/ubuntu/TicketFlow/media/;
    }
}

# Enable site
sudo ln -s /etc/nginx/sites-available/ticketflow /etc/nginx/sites-enabled/

# Test Nginx config
sudo nginx -t

# Start Nginx
sudo systemctl start nginx
sudo systemctl enable nginx
```

### Step 8: Setup SSL/TLS Certificate (Let's Encrypt)

```bash
# Install Certbot
sudo apt install -y certbot python3-certbot-nginx

# Get SSL certificate
sudo certbot certonly --nginx -d your-domain.com -d www.your-domain.com

# Update Nginx config to use SSL
sudo nano /etc/nginx/sites-available/ticketflow

# Add after "listen 80;":
listen 443 ssl;
ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ciphers HIGH:!aNULL:!MD5;

# Redirect HTTP to HTTPS
server {
    listen 80;
    server_name your-domain.com www.your-domain.com;
    return 301 https://$host$request_uri;
}

# Test and restart Nginx
sudo nginx -t
sudo systemctl restart nginx

# Setup auto-renewal
sudo systemctl enable certbot.timer
sudo systemctl start certbot.timer
```

### Step 9: Setup Systemd Services

```bash
# Create Gunicorn service
sudo nano /etc/systemd/system/ticketflow.service

# Configure:
[Unit]
Description=TicketFlow Gunicorn Application Server
After=network.target

[Service]
Type=notify
User=ubuntu
WorkingDirectory=/home/ubuntu/TicketFlow
Environment="PATH=/home/ubuntu/TicketFlow/venv/bin"
Environment="DJANGO_SETTINGS_MODULE=config.settings"
ExecStart=/home/ubuntu/TicketFlow/venv/bin/gunicorn \
    --workers 4 \
    --worker-class sync \
    --bind 127.0.0.1:8000 \
    --timeout 300 \
    config.wsgi:application

[Install]
WantedBy=multi-user.target

# Create Celery worker service
sudo nano /etc/systemd/system/ticketflow-worker.service

[Unit]
Description=TicketFlow Celery Worker
After=network.target

[Service]
Type=forking
User=ubuntu
WorkingDirectory=/home/ubuntu/TicketFlow
Environment="PATH=/home/ubuntu/TicketFlow/venv/bin"
ExecStart=/home/ubuntu/TicketFlow/venv/bin/celery -A config worker -l info

[Install]
WantedBy=multi-user.target

# Enable and start services
sudo systemctl daemon-reload
sudo systemctl enable ticketflow ticketflow-worker
sudo systemctl start ticketflow ticketflow-worker

# Check status
sudo systemctl status ticketflow
sudo systemctl status ticketflow-worker
```

### Step 10: Run Migrations and Setup Database

```bash
# SSH into EC2 and run:
cd TicketFlow
source venv/bin/activate

# Set environment
export $(cat .env.production | xargs)

# Run migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Collect static files
python manage.py collectstatic --noinput

# Reload services
sudo systemctl restart ticketflow
```

### Step 11: Setup DNS

```bash
# 1. Go to your domain registrar (GoDaddy, Namecheap, etc.)
# 2. Create DNS A record:
#    - Name: @ (or your-domain.com)
#    - Type: A
#    - Value: your-ec2-elastic-ip
# 3. Wait for DNS propagation (up to 48 hours)

# Test DNS
ping your-domain.com  # Should resolve to EC2 IP
curl https://your-domain.com  # Should show website
```

## Option 3: DigitalOcean Deployment (Simple)

### Step 1: Create Droplet

```bash
# DigitalOcean Console: https://cloud.digitalocean.com/

# 1. Create Droplet:
#    - Image: Ubuntu 22.04
#    - Plan: Basic ($5/month)
#    - Size: 1 GB RAM, 1 vCPU, 25 GB SSD
#    - Region: Closest to users
# 2. Create SSH key (or add existing)
# 3. Create Droplet
```

### Step 2: Initial Setup

```bash
# SSH into droplet
ssh root@your-droplet-ip

# Create non-root user
adduser ubuntu
usermod -aG sudo ubuntu

# Generate SSH key on local machine (if not done)
ssh-keygen -t rsa -b 4096

# Add SSH key to droplet (from local machine)
# On local: cat ~/.ssh/id_rsa.pub | ssh root@your-ip 'cat >> /root/.ssh/authorized_keys'

# Or paste manually in DigitalOcean console
```

### Step 3-7: Same as AWS EC2 Steps 3-7

(Repeat the same setup: install dependencies, configure app, Nginx, SSL)

## Option 4: Docker on Production (Recommended for Scalability)

### Step 1: Prepare Docker Images

```bash
# From project root
# Update docker-compose.yml for production

# production-compose.yml
version: '3.8'

services:
  db:
    image: postgres:15
    environment:
      POSTGRES_DB: ticketflow_prod
      POSTGRES_USER: ticketflow
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    restart: always

  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data
    restart: always

  web:
    image: ticketflow:latest
    command: >
      sh -c "python manage.py migrate &&
             python manage.py collectstatic --noinput &&
             gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 4"
    environment:
      DJANGO_DEBUG: 0
      DB_HOST: db
      REDIS_URL: redis://redis:6379
    ports:
      - "8000:8000"
    depends_on:
      - db
      - redis
    restart: always

  worker:
    image: ticketflow:latest
    command: celery -A config worker -l info
    environment:
      DJANGO_DEBUG: 0
      DB_HOST: db
      REDIS_URL: redis://redis:6379
    depends_on:
      - db
      - redis
    restart: always

  beat:
    image: ticketflow:latest
    command: celery -A config beat -l info
    environment:
      DJANGO_DEBUG: 0
      DB_HOST: db
      REDIS_URL: redis://redis:6379
    depends_on:
      - db
      - redis
    restart: always

volumes:
  postgres_data:
  redis_data:
```

### Step 2: Build and Push Docker Images

```bash
# Build image
docker build -t ticketflow:latest .

# Tag for registry (e.g., Docker Hub)
docker tag ticketflow:latest yourusername/ticketflow:latest

# Push to registry
docker push yourusername/ticketflow:latest

# Or use AWS ECR, Google Container Registry, etc.
```

### Step 3: Deploy on Kubernetes (Optional for High Availability)

```bash
# Install kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"

# Create Kubernetes deployment manifest
kubectl apply -f - <<EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ticketflow
spec:
  replicas: 3
  selector:
    matchLabels:
      app: ticketflow
  template:
    metadata:
      labels:
        app: ticketflow
    spec:
      containers:
      - name: web
        image: yourusername/ticketflow:latest
        ports:
        - containerPort: 8000
        env:
        - name: DJANGO_DEBUG
          value: "0"
        - name: DB_HOST
          value: postgres-service
        - name: REDIS_URL
          value: redis://redis-service:6379
EOF
```

---

# Configuration & Environment

## Environment Variables Reference

### Essential Variables

```bash
# Django Core
SECRET_KEY=                          # Min 50 characters
DJANGO_DEBUG=0                       # 0 for production
DJANGO_ALLOWED_HOSTS=your-domain.com,www.your-domain.com

# Database
DB_NAME=ticketflow_prod
DB_USER=ticketflow
DB_PASSWORD=                         # Strong password
DB_HOST=localhost or RDS endpoint
DB_PORT=5432

# Redis
REDIS_URL=redis://localhost:6379/1
REDIS_CACHE_CONNECT_TIMEOUT=0.2
REDIS_CACHE_TIMEOUT=0.2
REDIS_CACHE_MAX_CONNECTIONS=100

# Celery
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1

# Payment Gateway (Razorpay)
RAZORPAY_KEY_ID=                    # Test or live key
RAZORPAY_KEY_SECRET=                # Webhook secret
RAZORPAY_WEBHOOK_SECRET=

# Email
EMAIL_BACKEND=sendgrid_backend.SendgridBackend
SENDGRID_API_KEY=
DEFAULT_FROM_EMAIL=noreply@ticketflow.com

# Security (Production Only)
DJANGO_SECURE_SSL_REDIRECT=1
SESSION_COOKIE_SECURE=1
CSRF_COOKIE_SECURE=1
SECURE_HSTS_SECONDS=31536000
DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS=1
DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain.com

# Throttling
THROTTLE_ENABLED=1
THROTTLE_LOGIN_RATE=5/minute
THROTTLE_RATE_REGISTER=10/minute
THROTTLE_EVENT_BROWSING_RATE=100/minute
THROTTLE_SEAT_AVAILABILITY_RATE=60/minute
THROTTLE_HOLD_CREATE_RATE=10/minute
THROTTLE_PAYMENT_ORDER_RATE=5/minute

# Optional: APM & Monitoring
NEW_RELIC_CONFIG_FILE=newrelic.ini
SENTRY_DSN=https://key@sentry.io/project
```

## Development vs Production Settings

| Setting | Development | Production |
|---------|-------------|-----------|
| **DJANGO_DEBUG** | 1 | 0 |
| **ALLOWED_HOSTS** | localhost, 127.0.0.1 | your-domain.com |
| **SSL Redirect** | 0 | 1 |
| **Email Backend** | Console | SendGrid/SMTP |
| **Cache TTL** | 60s | 300s |
| **Log Level** | DEBUG | INFO |
| **Worker Concurrency** | 2 | 4+ |
| **Database Connections** | 5 | 20+ |

---

# Monitoring & Maintenance

## Setup Monitoring

### Application Monitoring with New Relic (Optional)

```bash
# Install New Relic
pip install newrelic

# Create config file
newrelic-admin generate-config YOUR_LICENSE_KEY newrelic.ini

# Run app with monitoring
NEW_RELIC_CONFIG_FILE=newrelic.ini newrelic-admin run-program gunicorn config.wsgi:application
```

### Error Tracking with Sentry (Optional)

```bash
# Install Sentry SDK
pip install sentry-sdk

# Add to Django settings.py:
import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration

sentry_sdk.init(
    dsn="https://examplePublicKey@o0.ingest.sentry.io/0",
    integrations=[DjangoIntegration()],
    traces_sample_rate=0.1,
    send_default_pii=False
)
```

### Logs and Alerts

```bash
# View application logs
docker compose logs -f web

# Monitor container resources
docker stats

# Setup log aggregation (ELK Stack recommended)
# Elasticsearch -> Logstash -> Kibana
```

## Regular Maintenance Tasks

### Daily

```bash
# Check application health
curl https://your-domain.com/api/health/

# Monitor error logs
grep ERROR /var/log/ticketflow/error.log

# Monitor database
psql -d ticketflow_prod -c "SELECT count(*) FROM bookings;"
```

### Weekly

```bash
# Database vacuum and analyze
docker compose exec db psql -U ticketflow -d ticketflow_prod -c "VACUUM ANALYZE;"

# Check Redis memory
redis-cli INFO memory

# Review failed Celery tasks
docker compose exec web python manage.py shell
# >>> from django.core.cache import cache
# >>> cache.clear()
```

### Monthly

```bash
# Database reindex
docker compose exec db psql -U ticketflow -d ticketflow_prod -c "REINDEX DATABASE ticketflow_prod;"

# Check disk usage
df -h

# Update dependencies
pip install --upgrade -r requirements.txt

# Backup database
docker compose exec db pg_dump -U ticketflow ticketflow_prod > backup_$(date +%Y%m%d).sql
```

### Quarterly

```bash
# Full security audit
# - Review access logs
# - Check for unauthorized access
# - Update SSL certificates

# Performance optimization
# - Analyze slow queries
# - Review cache hit ratios
# - Optimize database indexes

# Disaster recovery test
# - Restore from backup
# - Verify all functionality
# - Document recovery time
```

## Database Backup & Restore

### Backup

```bash
# Local PostgreSQL
pg_dump -U ticketflow -d ticketflow_prod > backup_$(date +%Y%m%d_%H%M%S).sql

# Docker PostgreSQL
docker compose exec db pg_dump -U ticketflow ticketflow_prod > backup.sql

# To AWS S3
docker compose exec db pg_dump -U ticketflow ticketflow_prod | \
  aws s3 cp - s3://your-backup-bucket/ticketflow_$(date +%Y%m%d).sql
```

### Restore

```bash
# Local PostgreSQL
psql -U ticketflow -d ticketflow_prod < backup_20240115.sql

# Docker PostgreSQL
docker compose exec db psql -U ticketflow -d ticketflow_prod < backup.sql
```

---

# Troubleshooting

## Common Issues & Solutions

### Issue 1: "Connection refused" on localhost:5432

**Causes:** PostgreSQL not running, wrong host/port

**Solutions:**

```bash
# Check if PostgreSQL running
docker ps | grep postgres

# Check PostgreSQL logs
docker compose logs db

# Verify connection
psql -U ticketflow -d ticketflow_dev -h 127.0.0.1

# Check port is open
netstat -an | grep 5432  # Windows
lsof -i :5432           # macOS/Linux
```

### Issue 2: "Redis connection refused"

**Causes:** Redis not running, wrong port

**Solutions:**

```bash
# Check Redis running
docker ps | grep redis
redis-cli ping

# Restart Redis
docker compose restart redis

# Check Redis logs
docker compose logs redis
```

### Issue 3: Celery tasks not executing

**Causes:** Worker not running, broker connection issue

**Solutions:**

```bash
# Check worker status
docker compose logs worker

# Restart worker
docker compose restart worker

# Check Redis connection
redis-cli KEYS "*"

# View pending tasks
celery -A config inspect active_queues
```

### Issue 4: Database migrations failing

**Causes:** Invalid migration, database schema conflict

**Solutions:**

```bash
# Show migration status
python manage.py showmigrations

# Rollback migration
python manage.py migrate app_name 0001

# Create new migration
python manage.py makemigrations

# Apply migrations with verbose output
python manage.py migrate --verbosity 3
```

### Issue 5: "Permission denied" on uploads

**Causes:** File permissions, ownership issues

**Solutions:**

```bash
# Fix directory ownership
sudo chown -R ubuntu:ubuntu /home/ubuntu/TicketFlow/media

# Fix permissions
chmod -R 755 /home/ubuntu/TicketFlow/media

# For Docker
docker compose exec web chown -R app:app /app/media
```

### Issue 6: High memory usage

**Causes:** Memory leak in app, too many workers

**Solutions:**

```bash
# Check memory usage
docker stats
top  # Linux

# Reduce worker count in Gunicorn
# In systemd service or docker-compose:
# --workers 2  # Reduce from 4 to 2

# Monitor memory over time
docker stats --no-stream
```

### Issue 7: Slow API responses

**Causes:** N+1 queries, missing indexes, cache miss

**Solutions:**

```bash
# Enable query logging
DJANGO_DEBUG=1  # Short-term only!

# Check slow queries
docker compose exec db psql -U ticketflow -d ticketflow_prod -c \
  "SELECT * FROM pg_stat_statements ORDER BY mean_exec_time DESC LIMIT 10;"

# Add indexes
python manage.py migrate

# Check cache effectiveness
curl -v http://localhost:8000/api/events/ | grep X-Cache
```

### Issue 8: Webhook not processing

**Causes:** Signature mismatch, URL not accessible, duplicate handling

**Solutions:**

```bash
# Check webhook logs
docker compose logs web | grep webhook

# Verify signature key matches Razorpay dashboard
echo $RAZORPAY_WEBHOOK_SECRET

# Check if URL is publicly accessible
curl https://your-domain.com/api/webhooks/razorpay/

# Test webhook manually
python manage.py shell
# >>> from bookings.webhook_services import process_razorpay_webhook
# >>> process_razorpay_webhook(payload)
```

### Issue 9: SSL certificate expired

**Causes:** Certbot renewal failed, manual renewal needed

**Solutions:**

```bash
# Check certificate expiry
sudo openssl x509 -enddate -noout -in /etc/letsencrypt/live/your-domain.com/cert.pem

# Manual renewal
sudo certbot renew --dry-run

# Force renewal
sudo certbot renew --force-renewal

# Verify auto-renewal timer
sudo systemctl status certbot.timer
```

### Issue 10: "Port already in use"

**Causes:** Service already running on port, previous container not stopped

**Solutions:**

```bash
# Find process using port 8000
netstat -ano | findstr :8000  # Windows
lsof -i :8000                # macOS/Linux

# Kill process
taskkill /PID 1234 /F  # Windows
kill -9 1234            # macOS/Linux

# Or use different port
python manage.py runserver 127.0.0.1:8001
```

## Debug Mode Checklist

```bash
# 1. Enable verbose logging
export DJANGO_LOG_LEVEL=DEBUG

# 2. Check all connections
docker compose ps

# 3. View service logs
docker compose logs -f web worker beat db redis

# 4. Test database
docker compose exec db psql -U ticketflow -d ticketflow_prod -c "SELECT 1;"

# 5. Test Redis
redis-cli ping

# 6. Test Celery
celery -A config inspect active

# 7. Run tests
pytest -v

# 8. Check environment variables
docker compose exec web python manage.py shell -c "import os; print(os.getenv('SECRET_KEY')[:10])"
```

---

# Scaling Strategies

## Horizontal Scaling

### Add More Web Servers

```bash
# Docker Compose (increase replicas)
version: '3.8'
services:
  web:
    deploy:
      replicas: 3  # Instead of 1
```

### Add Load Balancer (Nginx)

```nginx
upstream ticketflow_backend {
    server web1:8000;
    server web2:8000;
    server web3:8000;
}

server {
    listen 80;
    location / {
        proxy_pass http://ticketflow_backend;
        proxy_set_header Host $host;
    }
}
```

## Vertical Scaling

### Increase Resources

```bash
# In docker-compose.yml
services:
  web:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 4G
```

## Database Scaling

### Read Replicas

```bash
# AWS RDS: Create read replica
# 1. AWS Console -> RDS -> Databases
# 2. Select database
# 3. Actions -> Create Read Replica
# 4. Configure new region/AZ
# 5. Update Django to route reads to replica
```

### Database Connection Pooling

```python
# In settings.py
DATABASES = {
    'default': {
        ...
        'CONN_MAX_AGE': 600,
        'OPTIONS': {
            'connect_timeout': 10,
        }
    }
}

# Or use PgBouncer for connection pooling
```

## Cache Scaling

### Redis Cluster

```bash
# AWS ElastiCache: Create Redis cluster
# 1. AWS Console -> ElastiCache
# 2. Create Cluster
# 3. Configuration: Cluster mode enabled
# 4. Nodes: 3+ nodes for high availability
# 5. Update REDIS_URL in settings
```

## Worker Scaling

### Increase Celery Workers

```bash
# In systemd service
# ExecStart=/path/to/celery -A config worker -l info -c 4

# Or in Kubernetes
replicas: 10  # More workers for more tasks
```

## Monitoring Scaled Infrastructure

```bash
# Monitor all instances
docker stats

# Monitor database connections
psql -c "SELECT count(*) FROM pg_stat_activity;"

# Monitor Celery queue
celery -A config inspect active_queues

# Monitor Nginx load balancer
# Check upstream server stats in Nginx access logs
```

---

## Post-Deployment Checklist

```bash
# ✓ Application Verification
[ ] Application loads at https://your-domain.com
[ ] Admin panel accessible at /admin/
[ ] API Swagger docs at /api/docs/
[ ] All endpoints responding with correct status codes

# ✓ Database Verification
[ ] Database migrations applied successfully
[ ] Admin user created
[ ] Sample data seeded (if needed)
[ ] Database backups scheduled

# ✓ Email Verification
[ ] Test email sent successfully
[ ] Emails appear in inbox (not spam)
[ ] Attachments working (PDF tickets)

# ✓ Payment Verification
[ ] Razorpay test keys configured
[ ] Test payment processed successfully
[ ] Webhook events receiving
[ ] Order IDs generated correctly

# ✓ Security Verification
[ ] SSL/TLS certificate valid
[ ] HTTPS redirect working
[ ] Security headers present
[ ] Rate limiting enabled

# ✓ Performance Verification
[ ] Response times acceptable (< 100ms p95)
[ ] Cache hit ratio good (> 80%)
[ ] No N+1 queries
[ ] Database indexes optimized

# ✓ Monitoring Verification
[ ] Logging configured and working
[ ] Error tracking (Sentry) functional
[ ] Health checks passing
[ ] Alerts configured

# ✓ Backup Verification
[ ] Database backup created
[ ] Backup restoration tested
[ ] Retention policy set
[ ] Off-site backups stored
```

---

## Deployment Scripts (Optional)

### Auto-Deploy Script (Bash)

```bash
#!/bin/bash
# deploy.sh - Automated deployment script

set -e  # Exit on error

echo "Starting deployment..."

# Pull latest code
git pull origin main

# Build Docker images
docker compose build

# Stop old containers
docker compose down

# Start new containers
docker compose up -d

# Run migrations
docker compose exec -T web python manage.py migrate

# Collect static files
docker compose exec -T web python manage.py collectstatic --noinput

# Create superuser (if doesn't exist)
docker compose exec -T web python manage.py shell << END
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@example.com', 'changeme')
    print("Admin user created")
END

echo "Deployment complete!"
echo "API: https://your-domain.com/api/"
echo "Admin: https://your-domain.com/admin/"
```

### Health Check Script (Python)

```python
#!/usr/bin/env python3
# healthcheck.py

import requests
import sys

checks = [
    ("API Root", "https://your-domain.com/api/"),
    ("Swagger Docs", "https://your-domain.com/api/docs/"),
    ("Admin Panel", "https://your-domain.com/admin/"),
]

all_pass = True
for name, url in checks:
    try:
        response = requests.get(url, timeout=5)
        status = "✓" if response.status_code < 400 else "✗"
        print(f"{status} {name}: {response.status_code}")
        if response.status_code >= 400:
            all_pass = False
    except Exception as e:
        print(f"✗ {name}: {e}")
        all_pass = False

sys.exit(0 if all_pass else 1)
```

---

**Deployment Guide Complete!**

Choose the deployment option that best fits your needs:
- **Heroku:** Easiest, great for small projects
- **AWS:** Most scalable, production-ready
- **DigitalOcean:** Good middle ground, affordable
- **Docker on own server:** Full control, flexible

Questions? See Troubleshooting section or contact your infrastructure team.

