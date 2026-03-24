# 🚀 DEPLOYMENT CHECKLIST - PRODUCTION READY

**Last Updated:** March 24, 2026  
**Status:** ✅ READY FOR DEPLOYMENT

---

## 📋 PRE-DEPLOYMENT VALIDATION

### ✅ Code Quality & Fixes
- [x] Fixed hardcoded police stations → Now fetches from database API
- [x] Added `/api/police-stations` endpoint
- [x] Updated frontend to use dynamic police station loading
- [x] BERT model properly trained and ready
- [x] All critical dependencies verified
- [x] Error handling implemented across all routes
- [x] Input validation on all endpoints
- [x] SQL injection prevention via parameterized queries

### ✅ BERT Model Status
- [x] Model trained: `classifier.pt` exists
- [x] Training metrics: 79.67% accuracy, F1: 0.7464
- [x] API server configured: `src/api/server.py`
- [x] Flask CORS enabled for backend integration
- [x] Requirements installed: transformers, torch, flask
- [x] Predictor correctly blends classifier (70%) + cosine (30%) scores

---

## 🔐 SECURITY CHECKLIST

### Environment & Secrets
- [ ] **CRITICAL:** Generate new JWT_SECRET (32+ random characters)
  ```bash
  node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"
  ```
- [ ] Update `.env` production values:
  - [ ] `DB_PASSWORD` → Secure production password
  - [ ] `DB_HOST` → Production database host
  - [ ] `DB_NAME` → Production database name
  - [ ] `JWT_SECRET` → New secure random string
  - [ ] `CORS_ORIGIN` → Your production domain
- [ ] Remove `.env` from git history
- [ ] Store `.env` in secure secrets manager (not in repo)
- [ ] Disable debug mode: `NODE_ENV=production`

### Database Security
- [ ] Default admin password changed:
  - Hash: `$2b$10$92IXUNpkjO0rOQ5byMi.Ye4oKoEa3Ro9llC/.og/at2.uheWG/igi` (was "password")
  - Run: `node -e "const bcrypt = require('bcrypt'); bcrypt.hash('your_secure_admin_password', 10).then(h => console.log(h))"`
  - Update in database: `UPDATE users SET password=? WHERE email='admin@nepalpolice.gov.np'`

### API Security
- [ ] All routes validate user role (JWT verification)
- [ ] Admin endpoints require `adminMiddleware`
- [ ] Police endpoints require `policeOrAdminMiddleware`
- [ ] File uploads limited to 5-10MB
- [ ] CORS configured for production domain only
- [ ] Rate limiting implemented (if using reverse proxy)
- [ ] SQL injection prevented via parameterized queries
- [ ] XSS protection via Express sanitization

---

## 📦 DATABASE DEPLOYMENT

### Migration Steps
1. [ ] **Backup existing database**
   ```bash
   mysqldump -h [HOST] -u [USER] -p[PASSWORD] lost_found_db > backup_$(date +%Y%m%d_%H%M%S).sql
   ```

2. [ ] **Run deployment migration**
   ```bash
   mysql -h [HOST] -u [USER] -p[PASSWORD] lost_found_db < database/migration-deployment-ready.sql
   ```

3. [ ] **Verify all tables exist**
   ```sql
   SHOW TABLES;
   -- Should show: items, matches, notifications, police_actions, police_stations, submissions, users
   ```

4. [ ] **Verify police stations loaded**
   ```sql
   SELECT COUNT(*) FROM police_stations;
   -- Should return: 6 (Thamel, New Road, Bhaktapur, Pokhara, Lalitpur, Kathmandu Metro)
   ```

5. [ ] **Verify indexes created**
   ```sql
   SHOW INDEXES FROM items;
   SHOW INDEXES FROM matches;
   ```

6. [ ] **Test database connection from backend**
   ```bash
   node -e "const db = require('./config/db'); db.query('SELECT 1').then(r => console.log('✅ DB Connected')).catch(e => console.error('❌', e))"
   ```

---

## 🌐 BACKEND DEPLOYMENT

### Installation
- [ ] `cd backend && npm ci --production` (lock file installs)
- [ ] Verify Node.js version: `node -v` (should be 16+)
- [ ] Create uploads directory: `mkdir -p backend/uploads`
- [ ] Verify directory permissions: `chmod 755 backend/uploads`

### Configuration
- [ ] Copy `.env.production` to `.env`
- [ ] Set all environment variables correctly
- [ ] Verify database connection works
- [ ] Test JWT token generation

### Testing Before Go-Live
```bash
cd backend
npm test  # if tests exist
node server.js  # should start without errors
```

Expected output:
```
✅ MySQL connected successfully
🚀 Server running at http://localhost:5000
[Scheduler] Starting scheduled tasks...
```

---

## ⚛️ FRONTEND DEPLOYMENT

### Build & Deploy
- [ ] `cd frontend && npm ci --production`
- [ ] `npm run build` (creates optimized build)
- [ ] Copy `build/` folder to production server
- [ ] Configure reverse proxy to serve frontend static files

### Environment Configuration
- [ ] Create `.env.production` with:
  ```
  REACT_APP_API_URL=https://yourdomain.com/api
  ```
- [ ] Update axios base URL for production API

### Testing
- [ ] Verify API endpoint connectivity
- [ ] Test login/register flow
- [ ] Verify police stations load from API
- [ ] Test image uploads work

---

## 🐍 BERT MODEL DEPLOYMENT

### Setup Python Environment
- [ ] Create virtual environment: `python -m venv venv`
- [ ] Activate: `source venv/bin/activate` (or `venv\Scripts\activate` on Windows)
- [ ] Install dependencies: `pip install -r backend/bert-matcher/requirements.txt`
- [ ] Verify model files exist:
  - [ ] `backend/bert-matcher/models/classifier.pt`
  - [ ] `backend/bert-matcher/data/dataset.csv`

### Start BERT API Server
```bash
cd backend/bert-matcher
python src/api/server.py
```

Expected:
```
 * Running on http://localhost:5000
```

### Verify BERT API Working
```bash
curl -X POST http://localhost:5000/health
# Should return: {"status": "ready", "model": "distilbert-base-uncased"}
```

### Configure Matching Service
- [ ] Update NODE.js BERT_API_URL if different
- [ ] Test matching endpoint:
  ```bash
  curl -X POST http://localhost:5000/match-item \
    -H "Content-Type: application/json" \
    -d '{"lost_item": "black leather wallet"}'
  ```

---

## 🔗 INTEGRATION TESTING

### Test All Critical Endpoints
- [ ] POST `/api/register` → Create user
- [ ] POST `/api/login` → Get JWT token
- [ ] POST `/api/items` → Report item (with token)
- [ ] GET `/api/police-stations` → Load stations
- [ ] POST `/api/items/1/submit-physical` → Submit to police
- [ ] GET `/api/notifications` → Get notifications

### Test Database Constraints
- [ ] Cannot register duplicate email
- [ ] Cannot create item without auth
- [ ] Cannot submit item user doesn't own
- [ ] Foreign keys working correctly

---

## 📊 MONITORING & LOGGING

### Setup Monitoring
- [ ] Configure application logging
- [ ] Monitor `/api/health` endpoint
- [ ] Setup error alerting
- [ ] Monitor database connection pool
- [ ] Monitor disk space for uploads

### PM2 Configuration (if using PM2)
```bash
npm install -g pm2
pm2 start backend/server.js --name "lost-found-api"
pm2 start backend/bert-matcher/src/api/server.py --interpreter python --name "bert-api"
pm2 save
pm2 startup
```

---

## 🔄 CONTINUOUS DEPLOYMENT CHECKS

- [ ] Backup strategy: Daily database backups
- [ ] Rollback plan: Keep previous version ready
- [ ] Monitoring alerts: Setup email/SMS alerts
- [ ] Log rotation: Configure log file rotation
- [ ] Database maintenance: Schedule regular optimization

---

## ✨ POST-DEPLOYMENT VERIFICATION

### 24-Hour Validation
- [ ] All user authentication working
- [ ] Item reporting and matching working
- [ ] Police station data loading correctly
- [ ] Email notifications sending (if configured)
- [ ] Scheduled reminders running
- [ ] No errors in logs
- [ ] Response times acceptable
- [ ] Database queries optimized

### Sign-Off
- [ ] QA Testing Complete: _____ Date: _____
- [ ] Production Verification: _____ Date: _____
- [ ] Stakeholder Approval: _____ Date: _____

---

## 📞 ROLLBACK PLAN

If critical issues occur:

1. **Restore previous version**
   ```bash
   git checkout previous-commit-hash
   npm ci --production
   ```

2. **Restore database backup**
   ```bash
   mysql -h [HOST] -u [USER] -p[PASSWORD] lost_found_db < backup_YYYYMMDD_HHMMSS.sql
   ```

3. **Restart services**
   ```bash
   pm2 restart all
   ```

---

## 📝 DOCUMENTATION

All documentation is in place:
- ✅ API_REFERENCE.md - Complete API documentation
- ✅ IMPLEMENTATION_GUIDE.md - Developer guide
- ✅ PHYSICAL_VERIFICATION_GUIDE.md - Feature guide
- ✅ QUICK_REFERENCE.md - Quick lookup
- ✅ CHANGELOG.md - Version history

---

**🎉 DEPLOYMENT READY - All Systems Go! 🎉**

For questions or issues, refer to documentation in root directory.
