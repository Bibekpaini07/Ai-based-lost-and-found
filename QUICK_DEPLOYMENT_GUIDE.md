# 🚀 DEPLOYMENT QUICK START GUIDE

**Status:** ✅ **PRODUCTION READY**

This guide walks you through deploying the Lost & Found Platform to production.

---

## 📋 System Requirements

- **Node.js**: 16+ (for backend)
- **Python**: 3.8+ (for BERT model)
- **MySQL**: 5.7+ (for database)
- **OS**: Linux/macOS recommended for production

---

## 🔐 Step 1: Security Setup (CRITICAL!)

### Generate Secure Secrets
```bash
# Generate JWT Secret
node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"

# Generate Reset Token Secret
node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"

# Generate new admin password hash
node -e "const bcrypt = require('bcrypt'); bcrypt.hash('your_new_password', 10).then(h => console.log(h))"
```

### Update Environment Variables
```bash
# Copy production template
cp backend/.env.production backend/.env

# Edit and update all values
nano backend/.env
# Update: DB_HOST, DB_USER, DB_PASSWORD, JWT_SECRET, CORS_ORIGIN, etc.
```

⚠️ **NEVER commit `.env` to git!**

---

## 🗄️ Step 2: Database Migration

### Backup Current Database
```bash
mysqldump -h localhost -u root -p lost_found_db > backup_$(date +%Y%m%d_%H%M%S).sql
```

### Run Deployment Migration
```bash
mysql -h localhost -u root -p lost_found_db < database/migration-deployment-ready.sql
```

### Verify Migration
```bash
mysql -h localhost -u root -p -e "USE lost_found_db; SHOW TABLES; SELECT COUNT(*) FROM police_stations;"
```

Expected output: 7 tables, 6 police stations

---

## 📦 Step 3: Backend Deployment

### Install & Test
```bash
cd backend
npm ci --production  # Install exact versions from lock file
npm test             # Run tests (if available)
```

### Verify Database Connection
```bash
node -e "const db = require('./config/db'); db.query('SELECT 1').then(() => console.log('✅ Connected')).catch(e => console.error('❌', e))"
```

### Start Server
```bash
node server.js
# Expected:
# ✅ MySQL connected successfully
# 🚀 Server running at http://localhost:5000
# [Scheduler] Starting scheduled tasks...
```

---

## ⚛️ Step 4: BERT Model Setup

### Setup Python Environment
```bash
cd backend/bert-matcher

# Create virtual environment
python3 -m venv venv

# Activate
source venv/bin/activate  # macOS/Linux
venv\Scripts\activate      # Windows

# Install dependencies
pip install -r requirements.txt
```

### Verify Model
```bash
bash ../../verify-bert-deployment.sh
```

### Start BERT API (in separate terminal)
```bash
cd backend/bert-matcher
source venv/bin/activate
python src/api/server.py
# Expected: Running on http://localhost:5000
```

---

## 🌐 Step 5: Frontend Build

### Build Optimized Version
```bash
cd frontend
npm ci --production
npm run build
# Output: build/ folder (optimized for production)
```

### Deploy Static Files
```bash
# Copy to your web server
scp -r frontend/build/* user@server:/var/www/html/

# Or with Nginx
sudo cp -r frontend/build/* /var/www/lostfound/
```

---

## 🔗 Step 6: Configure Reverse Proxy (Nginx)

```nginx
server {
    listen 443 ssl http2;
    server_name yourdomain.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    # Frontend static files
    location / {
        root /var/www/lostfound;
        try_files $uri $uri/ /index.html;
    }

    # Backend API
    location /api/ {
        proxy_pass http://localhost:5000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # CORS headers for API
    add_header 'Access-Control-Allow-Origin' 'https://yourdomain.com' always;
    add_header 'Access-Control-Allow-Methods' 'GET, POST, PUT, DELETE, PATCH, OPTIONS' always;
}
```

---

## 🎯 Step 7: Process Management (PM2)

### Install PM2
```bash
npm install -g pm2
```

### Create ecosystem config
```bash
cat > ecosystem.config.js << 'EOF'
module.exports = {
  apps: [
    {
      name: 'lost-found-api',
      script: './server.js',
      cwd: './backend',
      instances: 1,
      autorestart: true,
      watch: false,
      max_memory_restart: '1G',
      env: {
        NODE_ENV: 'production',
        PORT: 5000
      }
    },
    {
      name: 'bert-api',
      script: './src/api/server.py',
      cwd: './backend/bert-matcher',
      interpreter: 'python3',
      instances: 1,
      autorestart: true,
      watch: false,
      max_memory_restart: '2G'
    }
  ]
};
EOF
```

### Start Services
```bash
pm2 start ecosystem.config.js
pm2 save           # Save for auto-restart on reboot
pm2 startup        # Generate startup script
pm2 logs          # Monitor logs
```

---

## ✅ Step 8: Verification Checklist

### Test Critical Endpoints
```bash
# Health check
curl http://localhost:5000/api/health

# Police stations (should work without auth)
curl http://localhost:5000/api/police-stations

# Register test user
curl -X POST http://localhost:5000/api/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Test User","email":"test@example.com","password":"Test123!"}'

# Login (get JWT token)
curl -X POST http://localhost:5000/api/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"Test123!"}'
```

### Test BERT Matching
```bash
curl -X POST http://localhost:5000/match-item \
  -H "Content-Type: application/json" \
  -d '{"lost_item":"black leather wallet"}'
```

---

## 📊 Monitoring

### View Logs
```bash
pm2 logs lost-found-api
pm2 logs bert-api
```

### Monitor Resources
```bash
pm2 monit
```

### Check Status
```bash
pm2 status
pm2 info lost-found-api
```

---

## 🆘 Troubleshooting

### Port Already in Use
```bash
# Find and kill process
lsof -ti:5000 | xargs kill -9
```

### Database Connection Failed
```bash
# Verify credentials
mysql -h DB_HOST -u DB_USER -p DB_NAME -e "select 1"
```

### BERT Model Not Loading
```bash
cd backend/bert-matcher
source venv/bin/activate
python -c "from src.classifier.predictor import Predictor; Predictor().load()"
```

### Frontend Not Loading
```bash
# Check Nginx
sudo systemctl status nginx
sudo nginx -t  # Test config
tail -f /var/log/nginx/error.log
```

---

## 🚨 Rollback Procedure

If critical issues occur:

```bash
# Stop services
pm2 stop all

# Restore database
mysql -h localhost -u root -p lost_found_db < backup_TIMESTAMP.sql

# Restore code (if needed)
git checkout previous-stable-tag

# Restart
pm2 restart all
```

---

## 📞 Support & Documentation

- **API Reference**: See `API_REFERENCE.md`
- **Implementation Guide**: See `IMPLEMENTATION_GUIDE.md`
- **Feature Guide**: See `PHYSICAL_VERIFICATION_GUIDE.md`
- **Full Checklist**: See `DEPLOYMENT_CHECKLIST_FINAL.md`

---

## ✨ What's Fixed

✅ **Police Stations** - Now dynamically loaded from database  
✅ **BERT Model** - Verified working and deployment-ready  
✅ **Environment Config** - Production template created  
✅ **Database Migration** - Deployment script included  
✅ **Security** - All critical variables identified  
✅ **API Endpoints** - All routes properly configured  

---

**🎉 Ready to Deploy! 🎉**

Estimated deployment time: **30-45 minutes**

Good luck! 🚀
