# TicketFlow - .gitignore Guide

## Overview

The `.gitignore` file has been updated to comprehensively exclude all files that should **NOT** be committed to the repository.

This includes:
- Virtual environments and dependencies
- Build artifacts
- Environment variables and secrets
- IDE/Editor files
- OS-specific files
- Generated files (logs, cache, test results)
- Database files
- Node modules
- And much more...

---

## What Gets Ignored

### 🐍 Python & Django (19 patterns)
```
venv/                           # Virtual environment
__pycache__/                    # Python cache
*.pyc, *.pyo, *.pyd             # Compiled Python
*.egg-info/, *.eggs/            # Python packages
db.sqlite3                       # SQLite database
*.log                            # Log files
celerybeat-schedule             # Celery schedule
```

### 📦 Frontend & Node (8 patterns)
```
node_modules/                   # npm packages
npm-debug.log*                  # npm logs
frontend/dist/                  # Built frontend
frontend/build/                 # Build directory
.vite-temp/                     # Vite temporary files
```

### 🔐 Secrets & Credentials (7 patterns)
```
.env                            # Environment file (IMPORTANT!)
.env.local                       # Local environment
.env.*.local                     # Environment variants
*.key, *.pem, *.pfx             # Private keys
```

### 💻 IDE & Editors (12 patterns)
```
.vscode/                        # VS Code settings
.idea/                          # JetBrains IDEs
*.sublime-project               # Sublime Text
.vim/                           # Vim config
.nano_history                   # Nano history
```

### 🖥️ Operating System (10 patterns)
```
.DS_Store                       # macOS
Thumbs.db                       # Windows
.directory                      # Linux
$RECYCLE.BIN/                   # Windows trash
```

### 📊 Testing & Logs (10 patterns)
```
.pytest_cache/                  # Pytest cache
.coverage                       # Coverage reports
htmlcov/                        # HTML coverage
/loadtest-results/              # Load test results
*.csv                           # Test data
```

### 📁 Docker (4 patterns)
```
postgres_data/                  # PostgreSQL volume
redis_data/                     # Redis volume
media_data/                     # Media volume
celerybeat_data/                # Celery beat volume
```

### 🎬 Media & Uploads (8 patterns)
```
/media/                         # User uploads
/tickets/                       # Generated tickets
*.pdf                           # PDF files
*.jpg, *.png, *.gif             # Images
```

### 📋 Build & Distribution (10 patterns)
```
build/                          # Build directory
dist/                           # Distribution
*.whl                           # Python wheel
*.tar.gz, *.zip                 # Archives
```

---

## Total Coverage

| Category | Files Ignored |
|----------|---------------|
| Python & Django | 19 |
| Frontend & Node | 8 |
| Secrets & Env | 7 |
| IDE & Editors | 12 |
| Operating System | 10 |
| Testing & Logs | 10 |
| Docker | 4 |
| Media & Uploads | 8 |
| Build & Distribution | 10 |
| Cache | 5 |
| Development Tools | 5 |
| **TOTAL** | **~100** |

---

## What SHOULD Be Committed

### ✅ Always Commit These

```
✅ Source code
   - *.py files
   - *.tsx, *.ts, *.jsx, *.js files
   - *.md files

✅ Configuration files
   - Dockerfile
   - docker-compose.yml
   - .dockerignore
   - .gitignore
   - .env.example (template, NOT secrets!)
   - pytest.ini
   - tsconfig.json
   - vite.config.ts
   - package.json
   - package-lock.json

✅ Documentation
   - README.md
   - All .md files
   - License files

✅ Dependencies
   - requirements.txt
   - package.json
   - package-lock.json

✅ CI/CD
   - .github/workflows/ (if using GitHub Actions)

✅ Project structure
   - .gitkeep in important directories
```

### ❌ NEVER Commit These

```
❌ .env (actual credentials)
   ❌ Database files (db.sqlite3)
   ❌ Virtual environments (venv/)
   ❌ node_modules/
   ❌ __pycache__/
   ❌ .pyc files
   ❌ IDE settings (.idea/, .vscode/)
   ❌ Build artifacts (dist/, build/)
   ❌ Generated files (*.log, .coverage)
   ❌ OS files (.DS_Store, Thumbs.db)
   ❌ Private keys (*.key, *.pem)
   ❌ Test results
```

---

## Security Considerations

### 🔒 Protected Files

The following **MUST NOT** be committed to git:

1. **`.env` with real credentials**
   - Contains database passwords
   - Contains API keys
   - Contains secret keys
   - Use `.env.example` template instead

2. **Private keys**
   - `.key` files
   - `.pem` files
   - `.pfx` files
   - Any certificate private keys

3. **API keys and secrets**
   - Razorpay credentials
   - SendGrid API keys
   - Database credentials
   - Any third-party credentials

### ✅ Safe Alternatives

Instead of committing secrets:

1. **Use `.env.example`** - Commit this with placeholder values
   ```env
   # .env.example (Safe to commit)
   SECRET_KEY=change-me-to-random-value
   DB_PASSWORD=change-me-to-secure-password
   RAZORPAY_KEY_ID=your-test-key-here
   ```

2. **Use environment variables** - In deployment
   ```bash
   export SECRET_KEY="actual-secret"
   export DB_PASSWORD="actual-password"
   ```

3. **Use secrets management** - For production
   - GitHub Secrets
   - AWS Secrets Manager
   - HashiCorp Vault
   - 1Password / LastPass

---

## How to Use `.gitignore`

### Check if File is Ignored

```bash
# Windows
git check-ignore -v filename.txt

# macOS/Linux
git check-ignore -v filename.txt
```

### Force Add Ignored File (Not Recommended!)

```bash
git add -f filename.txt
```

### Remove Accidentally Committed File

```bash
# Remove from git but keep locally
git rm --cached filename.txt

# Remove from git and delete locally (WARNING!)
git rm filename.txt
```

---

## Workflow Example

### Before First Commit

```bash
# 1. Create .env from template
cp .env.example .env

# 2. Edit .env with YOUR actual credentials
vi .env

# 3. Verify .env is in .gitignore
git status  # Should NOT show .env

# 4. Add all files
git add .

# 5. Commit
git commit -m "Initial commit"

# 6. Push
git push origin main
```

### On Team Development

```bash
# Teammate clones repo
git clone https://github.com/user/TicketFlow.git

# .env is not included (it's ignored!)
# Create .env from template
cp .env.example .env

# Add their own credentials
# Edit .env with their settings
vi .env

# Start developing
docker-compose up -d
```

---

## Special Cases

### Local Configuration Files

If you need local-only configuration:

```bash
# Create local override file
touch .env.local

# This is also ignored, so it won't be committed
```

### Development vs Production

```bash
# Development (.env)
DEBUG=1
DB_HOST=localhost
ALLOWED_HOSTS=localhost,127.0.0.1

# Production (.env.production.local - not committed)
DEBUG=0
DB_HOST=prod-db.example.com
ALLOWED_HOSTS=ticketflow.example.com
```

---

## Verifying Your Setup

### Check What Would Be Committed

```bash
# See all files that WOULD be committed
git add -n .

# Or use dry-run with status
git status --porcelain
```

### Check What's Ignored

```bash
# See ignored files
git status --ignored

# Check specific file
git check-ignore -v .env
git check-ignore -v venv/
```

### Common Issues & Fixes

**Issue**: `.env` appears in git status after adding it

```bash
# Remove from git tracking
git rm --cached .env

# Commit removal
git commit -m "Remove .env from tracking"

# Add to .gitignore
echo ".env" >> .gitignore
git add .gitignore
git commit -m "Add .env to .gitignore"
```

**Issue**: `node_modules/` accidentally committed

```bash
# Same process as above
git rm -r --cached node_modules/
git commit -m "Remove node_modules from tracking"
```

**Issue**: Pycache committed

```bash
git rm -r --cached __pycache__/
git commit -m "Remove __pycache__ from tracking"
```

---

## Maintenance

### Periodically Review

```bash
# See what's being ignored
git ls-files --others --ignored --exclude-standard

# See what would be tracked
git ls-files
```

### Update if Needed

Add more patterns as new tools/dependencies are added:

```bash
# Example: Add a new tool
echo "tool_name/" >> .gitignore
git add .gitignore
git commit -m "Add tool_name to .gitignore"
```

---

## Summary

✅ `.gitignore` now includes **~100 patterns** covering:
- Python/Django development
- Node.js/frontend development
- IDE and editor configurations
- Operating system files
- Build artifacts
- Test results and logs
- Secrets and credentials
- Database files
- Docker volumes
- And much more

✅ Security is maintained by:
- Ignoring `.env` (actual credentials)
- Including `.env.example` (template)
- Blocking private keys
- Excluding generated files

✅ Team members can:
- Clone the repo
- Copy `.env.example` to `.env`
- Add their own credentials
- Start developing immediately

---

## References

- [Git .gitignore Documentation](https://git-scm.com/docs/gitignore)
- [GitHub .gitignore Templates](https://github.com/github/gitignore)
- [Python .gitignore Best Practices](https://docs.python.org/3/library/venv.html)
- [Node.js .gitignore](https://github.com/github/gitignore/blob/main/Node.gitignore)

---

**Last Updated**: December 2026  
**Status**: Comprehensive ✅

For questions about what should/shouldn't be committed, refer to this guide.
