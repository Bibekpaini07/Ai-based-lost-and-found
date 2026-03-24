-- ============================================================
-- MIGRATION: Fix Status Structure and Add Notification Types
-- ============================================================
-- This migration fixes the core status bug where verification
-- status was mixed with item status, preventing AI matching.
-- ============================================================

USE lost_found_db;

-- ============================================================
-- STEP 1: Simplify items table status field
-- ============================================================

-- First, check current status values to understand what needs migration
-- SELECT DISTINCT status FROM items;

-- Add new status field with simple values
ALTER TABLE items 
ADD COLUMN status_new ENUM('open', 'matched', 'closed') DEFAULT 'open' AFTER status;

-- Add verification_status field
ALTER TABLE items 
ADD COLUMN verification_status ENUM('pending', 'verified', 'rejected') DEFAULT 'pending' AFTER status_new;

-- ============================================================
-- STEP 2: Data Migration - Convert old status values
-- ============================================================

-- All items should start as 'open' for new matching to work
UPDATE items 
SET status_new = 'open', verification_status = 'pending'
WHERE status IN ('reported', 'pending_physical', 'open');

-- Items that were verified should keep verified status but be open for re-matching
UPDATE items 
SET status_new = 'open', verification_status = 'verified'
WHERE status IN ('physically_verified', 'verified');

-- Items that were matched
UPDATE items 
SET status_new = 'matched', verification_status = 'pending'
WHERE status = 'matched';

-- Items that were resolved/closed
UPDATE items 
SET status_new = 'closed', verification_status = 'verified'
WHERE status IN ('resolved', 'closed');

-- ============================================================
-- STEP 3: Drop old status columns and rename new ones
-- ============================================================

-- Remove old status column
ALTER TABLE items DROP COLUMN status;

-- Rename the new columns to production names
ALTER TABLE items 
CHANGE COLUMN status_new status ENUM('open', 'matched', 'closed') DEFAULT 'open';

-- Verify verification_status exists (already added above)
-- ALTER TABLE items already has verification_status from STEP 1

-- ============================================================
-- STEP 4: Clean up unnecessary columns
-- ============================================================

-- Remove columns that are now handled by verification_status
ALTER TABLE items DROP COLUMN IF EXISTS physically_verified;
ALTER TABLE items DROP COLUMN IF EXISTS verification_type;

-- ============================================================
-- STEP 5: Update notifications table with type field
-- ============================================================

ALTER TABLE notifications 
ADD COLUMN IF NOT EXISTS type ENUM(
    'lost_post', 
    'found_post', 
    'match_found', 
    'admin_notification'
) DEFAULT 'admin_notification' AFTER message;

-- ============================================================
-- STEP 6: Create indexes for better performance
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_items_status ON items(status);
CREATE INDEX IF NOT EXISTS idx_items_verification_status ON items(verification_status);
CREATE INDEX IF NOT EXISTS idx_items_type ON items(type);
CREATE INDEX IF NOT EXISTS idx_items_user_id ON items(user_id);
CREATE INDEX IF NOT EXISTS idx_matches_lost_item_id ON matches(lost_item_id);
CREATE INDEX IF NOT EXISTS idx_matches_found_item_id ON matches(found_item_id);
CREATE INDEX IF NOT EXISTS idx_notifications_user_id ON notifications(user_id);
CREATE INDEX IF NOT EXISTS idx_notifications_type ON notifications(type);

-- ============================================================
-- STEP 7: Verify the schema
-- ============================================================

-- Check items table structure
DESCRIBE items;

-- Count items by status
SELECT status, verification_status, COUNT(*) as count FROM items GROUP BY status, verification_status;

-- Verify notifications
DESCRIBE notifications;

-- ============================================================
-- Migration Complete
-- ============================================================
-- Now items will be created with:
-- status = 'open' (for matching to work)
-- verification_status = 'pending' (tracks physical verification)
-- ============================================================
