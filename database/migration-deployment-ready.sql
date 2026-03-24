-- ============================================================
-- DEPLOYMENT MIGRATION SCRIPT
-- Run this script to prepare the database for production
-- ============================================================

-- 1. Create/Verify main schema
USE lost_found_db;

-- 2. Add password reset fields to users table
ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_token VARCHAR(500) NULL;
ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_token_expiry DATETIME NULL;

-- 3. Create index for faster token lookups
CREATE INDEX IF NOT EXISTS idx_reset_token ON users(reset_token);

-- 4. Add type field to notifications if not exists
ALTER TABLE notifications ADD COLUMN IF NOT EXISTS type ENUM('match', 'reminder', 'police_suggestion', 'police_action', 'system') DEFAULT 'system';

-- 5. Ensure police_stations table exists with correct structure
CREATE TABLE IF NOT EXISTS police_stations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    address TEXT NOT NULL,
    contact VARCHAR(100) DEFAULT NULL,
    district VARCHAR(100) DEFAULT NULL,
    latitude DECIMAL(10, 8) DEFAULT NULL,
    longitude DECIMAL(11, 8) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 6. Insert/Update police station data (if not already exists)
INSERT IGNORE INTO police_stations (name, address, contact, district) VALUES
('Thamel Police Station', 'Thamel, Kathmandu', '+977-1-4212345', 'Kathmandu'),
('New Road Police Station', 'New Road, Kathmandu', '+977-1-4223456', 'Kathmandu'),
('Bhaktapur Police Station', 'Bhaktapur Durbar Square', '+977-1-6612345', 'Bhaktapur'),
('Pokhara Police Station', 'Pokhara Lakeside', '+977-61-462345', 'Kaski'),
('Lalitpur Police Station', 'Patan Durbar Square', '+977-1-5523456', 'Lalitpur'),
('Kathmandu Metropolitan Police', 'Kathmandu Metropolitan Area', '+977-1-4200000', 'Kathmandu');

-- 7. Add indexes for performance optimization
CREATE INDEX IF NOT EXISTS idx_items_user_id ON items(user_id);
CREATE INDEX IF NOT EXISTS idx_items_type ON items(type);
CREATE INDEX IF NOT EXISTS idx_items_status ON items(status);
CREATE INDEX IF NOT EXISTS idx_items_created_at ON items(created_at);
CREATE INDEX IF NOT EXISTS idx_matches_lost_item ON matches(lost_item_id);
CREATE INDEX IF NOT EXISTS idx_matches_found_item ON matches(found_item_id);
CREATE INDEX IF NOT EXISTS idx_matches_created_at ON matches(created_at);
CREATE INDEX IF NOT EXISTS idx_notifications_user_id ON notifications(user_id);
CREATE INDEX IF NOT EXISTS idx_submissions_item_id ON submissions(item_id);

-- 8. Verify all critical tables exist
SHOW TABLES;

-- 9. Verify schema for key tables
DESCRIBE users;
DESCRIBE items;
DESCRIBE matches;
DESCRIBE notifications;
DESCRIBE police_stations;
DESCRIBE submissions;

-- ============================================================
-- MIGRATION COMPLETE
-- All tables are ready for production deployment
-- ============================================================
