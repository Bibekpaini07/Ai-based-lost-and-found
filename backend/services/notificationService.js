// services/notificationService.js
// ============================================================
// NOTIFICATION SERVICE
// Handles all notifications: item posts, matches, admin alerts
// ============================================================

const db = require('../config/db');
let nodemailer = null;
try {
    nodemailer = require('nodemailer');
} catch (e) {
    // Optional dependency - email notifications can be skipped
}
require('dotenv').config();

/**
 * Notification types and their meanings
 */
const NOTIFICATION_TYPES = {
    LOST_POST: 'lost_post',           // When a lost item is posted
    FOUND_POST: 'found_post',          // When a found item is posted
    MATCH_FOUND: 'match_found',        // When AI finds a match
    ADMIN_NOTIFICATION: 'admin_notification'  // For admin alerts
};

/**
 * Create a notification and optionally send email
 * 
 * @param {number} userId - User ID to notify
 * @param {string} message - Notification message
 * @param {string} type - Notification type (from NOTIFICATION_TYPES)
 * @param {object} metadata - Optional metadata (itemId, matchId, etc)
 * @returns {Promise<number>} Notification ID
 */
const createNotification = async (userId, message, type = 'admin_notification', metadata = {}) => {
    try {
        const [result] = await db.query(
            `INSERT INTO notifications (user_id, message, type, created_at) 
             VALUES (?, ?, ?, NOW())`,
            [userId, message, type]
        );

        const notificationId = result.insertId;

        // Try to send email if configured
        if (nodemailer && process.env.SMTP_HOST && process.env.SMTP_USER && process.env.SMTP_PASS) {
            await sendEmailNotification(userId, message, type).catch(err => {
                console.warn(`[NotificationService] Email send failed for user ${userId}:`, err.message);
            });
        }

        console.log(`[NotificationService] ✓ Notification created (ID: ${notificationId}, Type: ${type}, User: ${userId})`);
        return notificationId;
    } catch (err) {
        console.error('[NotificationService] Error creating notification:', err.message);
        throw err;
    }
};

/**
 * Send email notification (optional)
 * 
 * @param {number} userId 
 * @param {string} message 
 * @param {string} type 
 */
const sendEmailNotification = async (userId, message, type) => {
    try {
        const [[user]] = await db.query('SELECT email, name FROM users WHERE id = ?', [userId]);
        
        if (!user || !user.email) {
            console.log(`[NotificationService] No email found for user ${userId}`);
            return;
        }

        const transporter = nodemailer.createTransport({
            host: process.env.SMTP_HOST,
            port: process.env.SMTP_PORT || 587,
            secure: process.env.SMTP_SECURE === 'true',
            auth: {
                user: process.env.SMTP_USER,
                pass: process.env.SMTP_PASS
            }
        });

        // Email subject based on type
        const subjects = {
            lost_post: 'Your lost item has been reported',
            found_post: 'Your found item has been reported',
            match_found: '🎉 We found a potential match for your item!',
            admin_notification: 'Alert: Lost & Found Platform'
        };

        await transporter.sendMail({
            from: process.env.SMTP_FROM || process.env.SMTP_USER,
            to: user.email,
            subject: subjects[type] || 'Lost & Found Notification',
            text: message,
            html: `<p>${message}</p>`
        });

        console.log(`[NotificationService] Email sent to ${user.email}`);
    } catch (err) {
        console.error('[NotificationService] Email send error:', err.message);
        // Don't throw - email is optional
    }
};

/**
 * Notify all admin/police users
 * Used when a lost/found item is posted
 * 
 * @param {string} message 
 * @param {string} type 
 */
const notifyAdmins = async (message, type) => {
    try {
        const [admins] = await db.query(
            `SELECT id FROM users WHERE role IN ('admin', 'police')`
        );

        const notificationPromises = admins.map(admin =>
            createNotification(admin.id, message, type).catch(err => {
                console.error(`[NotificationService] Failed to notify admin ${admin.id}:`, err.message);
            })
        );

        await Promise.allSettled(notificationPromises);
        console.log(`[NotificationService] Notified ${admins.length} admins/police officers`);
    } catch (err) {
        console.error('[NotificationService] Error notifying admins:', err.message);
    }
};

/**
 * Check if a notification already exists (prevent duplicates)
 * 
 * @param {number} userId 
 * @param {string} type 
 * @param {string} messagePart - Part of message to search for
 * @returns {Promise<boolean>}
 */
const notificationExists = async (userId, type, messagePart) => {
    try {
        const [results] = await db.query(
            `SELECT id FROM notifications 
             WHERE user_id = ? AND type = ? AND message LIKE ? 
             AND created_at > DATE_SUB(NOW(), INTERVAL 1 HOUR)
             LIMIT 1`,
            [userId, type, `%${messagePart}%`]
        );
        return results.length > 0;
    } catch (err) {
        console.error('[NotificationService] Error checking notification existence:', err.message);
        return false;
    }
};

/**
 * Notify users about a match
 * Sends to: lost item owner, found item owner, and all admins
 * 
 * @param {number} lostItemId 
 * @param {number} foundItemId 
 * @param {number} similarityScore 
 */
const notifyOnMatch = async (lostItemId, foundItemId, similarityScore) => {
    try {
        // Fetch item details
        const [[lostItem]] = await db.query(
            `SELECT id, title, user_id, description FROM items WHERE id = ?`,
            [lostItemId]
        );

        const [[foundItem]] = await db.query(
            `SELECT id, title, user_id, description FROM items WHERE id = ?`,
            [foundItemId]
        );

        if (!lostItem || !foundItem) {
            console.error('[NotificationService] Items not found for match notification');
            return;
        }

        const score = (similarityScore * 100).toFixed(0);
        const matchMessage = `A potential match found! Your "${lostItem.title}" may match a found item with ${score}% similarity. Check the details to confirm.`;
        const adminMessage = `AI Match Alert: Lost item "${lostItem.title}" (ID: ${lostItemId}) matched with found item "${foundItem.title}" (ID: ${foundItemId}) - Confidence: ${score}%`;

        // Notify lost item owner
        if (lostItem.user_id) {
            await createNotification(
                lostItem.user_id,
                matchMessage,
                NOTIFICATION_TYPES.MATCH_FOUND,
                { matchId: lostItemId, itemId: foundItemId }
            );
        }

        // Notify found item owner
        if (foundItem.user_id) {
            await createNotification(
                foundItem.user_id,
                matchMessage,
                NOTIFICATION_TYPES.MATCH_FOUND,
                { matchId: foundItemId, itemId: lostItemId }
            );
        }

        // Notify all admins
        await notifyAdmins(adminMessage, NOTIFICATION_TYPES.MATCH_FOUND);

        console.log(`[NotificationService] Match notifications sent (Lost: ${lostItem.user_id}, Found: ${foundItem.user_id}, Admins: notified)`);
    } catch (err) {
        console.error('[NotificationService] Error notifying on match:', err.message);
    }
};

/**
 * Notify admins about a new item post
 * 
 * @param {number} itemId 
 * @param {string} itemType - 'lost' or 'found'
 * @param {string} title 
 * @param {number} userId 
 */
const notifyOnNewItem = async (itemId, itemType, title, userId) => {
    try {
        const type = itemType === 'lost' ? NOTIFICATION_TYPES.LOST_POST : NOTIFICATION_TYPES.FOUND_POST;
        const action = itemType === 'lost' ? 'LOST' : 'FOUND';
        const message = `New ${action} item reported: "${title}" (ID: ${itemId}). Review and verify as needed.`;

        await notifyAdmins(message, type);
    } catch (err) {
        console.error('[NotificationService] Error notifying on new item:', err.message);
    }
};

/**
 * Mark a notification as read
 * 
 * @param {number} notificationId 
 * @param {number} userId 
 */
const markAsRead = async (notificationId, userId) => {
    try {
        const [result] = await db.query(
            `UPDATE notifications SET is_read = TRUE WHERE id = ? AND user_id = ?`,
            [notificationId, userId]
        );
        return result.affectedRows > 0;
    } catch (err) {
        console.error('[NotificationService] Error marking notification as read:', err.message);
        return false;
    }
};

/**
 * Get all unread notifications for a user
 * 
 * @param {number} userId 
 * @returns {Promise<Array>}
 */
const getUnreadNotifications = async (userId) => {
    try {
        const [notifications] = await db.query(
            `SELECT id, message, type, created_at FROM notifications 
             WHERE user_id = ? AND is_read = FALSE 
             ORDER BY created_at DESC LIMIT 50`,
            [userId]
        );
        return notifications;
    } catch (err) {
        console.error('[NotificationService] Error fetching notifications:', err.message);
        return [];
    }
};

module.exports = {
    createNotification,
    notifyAdmins,
    notifyOnMatch,
    notifyOnNewItem,
    notificationExists,
    markAsRead,
    getUnreadNotifications,
    NOTIFICATION_TYPES
};
