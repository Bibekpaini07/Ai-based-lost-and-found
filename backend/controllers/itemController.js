// controllers/itemController.js
// ============================================================
// ITEM CONTROLLER - FIXED VERSION
// Handles all item reporting and retrieval
// ============================================================

const db = require('../config/db');
const { runMatching } = require('../services/matchingService');
const { notifyOnNewItem } = require('../services/notificationService');
const { getPoliceStationDetails } = require('../services/reminderService');

/**
 * POST /api/items
 * Report a new lost or found item (authenticated users only)
 * 
 * FIXED to:
 * - Set status = 'open' (not 'reported')
 * - Set verification_status = 'pending'
 * - Notify admins about the new item
 * - Trigger AI matching automatically
 */
const createItem = async (req, res) => {
    const { type, title, description, latitude, longitude } = req.body;
    const userId = req.user.id;

    // Validate input
    if (!type || !title || !description) {
        return res.status(400).json({ message: 'Type, title, and description are required.' });
    }
    if (!['lost', 'found'].includes(type)) {
        return res.status(400).json({ message: 'Type must be "lost" or "found".' });
    }

    // Validate title and description length
    if (title.trim().length < 3 || title.trim().length > 200) {
        return res.status(400).json({ message: 'Title must be between 3 and 200 characters.' });
    }
    if (description.trim().length < 10) {
        return res.status(400).json({ message: 'Description must be at least 10 characters.' });
    }

    // If image uploaded via multer, save relative path
    const imagePath = req.file ? `/uploads/${req.file.filename}` : null;

    try {
        // FIXED: Set status = 'open' and verification_status = 'pending'
        const [result] = await db.query(
            `INSERT INTO items (
                user_id, type, title, description, image_path, 
                latitude, longitude, status, verification_status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'open', 'pending', NOW())`,
            [userId, type, title, description, imagePath, latitude || null, longitude || null]
        );

        const newItemId = result.insertId;
        console.log(`[ItemController] Item #${newItemId} (${type}) created by user #${userId}`);

        // ============================================================
        // NOTIFY ADMINS
        // Admins should be notified about new lost/found items
        // ============================================================
        await notifyOnNewItem(newItemId, type, title, userId).catch(err => {
            console.error('[ItemController] Error notifying admins:', err.message);
            // Don't fail the request if notification fails
        });

        // ============================================================
        // TRIGGER AI MATCHING (async - don't wait for it)
        // The matching engine will find potential matches among
        // all existing open items of opposite type
        // ============================================================
        const newItem = { id: newItemId, type, title, description };
        setImmediate(() => {
            runMatching(newItem).catch(err => {
                console.error('[ItemController] Matching error:', err.message);
            });
        });

        res.status(201).json({
            message: `${type.charAt(0).toUpperCase() + type.slice(1)} item reported successfully.`,
            itemId: newItemId
        });
    } catch (err) {
        console.error('[ItemController] CreateItem error:', err.message);
        res.status(500).json({ message: 'Server error while creating item.' });
    }
};

/**
 * POST /api/items/:id/submit-physical
 * Found user submits the physical item to a police station
 * 
 * FIXED: Item status remains 'open'/'matched', verification_status tracks physical verification
 */
const submitPhysical = async (req, res) => {
    const itemId = req.params.id;
    const userId = req.user.id;
    const { police_station, location_details } = req.body;

    try {
        // Ensure item exists and belongs to the found user
        const [items] = await db.query('SELECT * FROM items WHERE id = ?', [itemId]);
        if (items.length === 0) {
            return res.status(404).json({ message: 'Item not found.' });
        }

        const item = items[0];
        if (item.user_id !== userId) {
            return res.status(403).json({ message: 'Only the reporting user can submit this item.' });
        }
        if (item.type !== 'found') {
            return res.status(400).json({ message: 'Only found items can be submitted physically.' });
        }

        // Create submission record
        const [result] = await db.query(
            `INSERT INTO submissions (item_id, found_user_id, police_station, location_details, status) 
             VALUES (?, ?, ?, ?, 'pending')`,
            [itemId, userId, police_station || null, location_details || null]
        );

        // Update item: keep status as-is, set verification_status to indicate physical verification pending
        // Note: status remains 'open' or 'matched', verification_status tracks physical verification
        await db.query(
            `UPDATE items 
             SET verification_status = 'pending', submission_timestamp = NOW() 
             WHERE id = ?`,
            [itemId]
        );

        res.status(201).json({
            message: 'Item submitted to police. Verification pending.',
            submissionId: result.insertId
        });
    } catch (err) {
        console.error('[SubmitPhysical]', err.message);
        res.status(500).json({ message: 'Server error.' });
    }
};

/**
 * GET /api/items
 * Return all items (public) - includes only items with status != 'closed'
 */
const getAllItems = async (req, res) => {
    try {
        const [items] = await db.query(
            `SELECT 
                i.id, i.user_id, i.type, i.title, i.description, i.image_path,
                i.latitude, i.longitude, i.status, i.verification_status,
                i.created_at,
                u.name AS reporter_name, u.email AS reporter_email, u.phone AS reporter_phone
             FROM items i
             JOIN users u ON i.user_id = u.id
             WHERE i.status != 'closed'
             ORDER BY i.created_at DESC`
        );
        res.json(items);
    } catch (err) {
        console.error('[GetAllItems]', err.message);
        res.status(500).json({ message: 'Server error.' });
    }
};

/**
 * GET /api/items/open
 * Return only open items (public)
 */
const getOpenItems = async (req, res) => {
    try {
        const [items] = await db.query(
            `SELECT i.*, u.name AS reporter_name, u.phone AS reporter_phone, v.name AS verifier_name
             FROM items i
             JOIN users u ON i.user_id = u.id
             LEFT JOIN users v ON i.verified_by = v.id
             WHERE i.status IN ('open', 'reported')
             ORDER BY i.created_at DESC`
        );
        res.json(items);
    } catch (err) {
        console.error('[GetOpenItems]', err.message);
        res.status(500).json({ message: 'Server error.' });
    }
};

/**
 * GET /api/items/:id
 * Return a single item with match info if available
 */
const getItemById = async (req, res) => {
    const { id } = req.params;
    try {
        const [items] = await db.query(
            `SELECT i.*, u.name AS reporter_name, u.email AS reporter_email, v.name AS verifier_name
             FROM items i
             JOIN users u ON i.user_id = u.id
             LEFT JOIN users v ON i.verified_by = v.id
             WHERE i.id = ?`,
            [id]
        );

        if (items.length === 0) {
            return res.status(404).json({ message: 'Item not found.' });
        }

        const item = items[0];

        // Fetch match info if this item was matched
        const [matches] = await db.query(
            `SELECT m.*,
                    li.title AS lost_title, li.description AS lost_desc,
                    fi.title AS found_title, fi.description AS found_desc
             FROM matches m
             JOIN items li ON m.lost_item_id = li.id
             JOIN items fi ON m.found_item_id = fi.id
             WHERE m.lost_item_id = ? OR m.found_item_id = ?`,
            [id, id]
        );

        let policeStationDetails = null;

        // If there's a match and this is the lost item, check if found item was submitted to police
        if (matches.length > 0 && item.type === 'lost') {
            const match = matches[0];
            const foundItemId = match.found_item_id;

            // Check if found item has been submitted to police
            const [submissions] = await db.query(
                `SELECT s.id, s.police_station, s.status
                 FROM submissions s
                 WHERE s.item_id = ? AND s.status IN ('accepted', 'pending')`,
                [foundItemId]
            );

            if (submissions.length > 0) {
                const submission = submissions[0];
                policeStationDetails = await getPoliceStationDetails(submission.id);
            }
        }

        res.json({
            ...item,
            match: matches[0] || null,
            police_station: policeStationDetails
        });
    } catch (err) {
        console.error('[GetItemById]', err.message);
        res.status(500).json({ message: 'Server error.' });
    }
};

/**
 * GET /api/items/matches (admin only)
 * Return all match records
 */
const getAllMatches = async (req, res) => {
    try {
        const [matches] = await db.query(
            `SELECT m.*,
                    li.title AS lost_title, li.description AS lost_desc, li.image_path AS lost_image,
                    fi.title AS found_title, fi.description AS found_desc, fi.image_path AS found_image,
                    lu.name AS lost_reporter, fu.name AS found_reporter
             FROM matches m
             JOIN items li ON m.lost_item_id = li.id
             JOIN items fi ON m.found_item_id = fi.id
             JOIN users lu ON li.user_id = lu.id
             JOIN users fu ON fi.user_id = fu.id
             ORDER BY m.created_at DESC`
        );
        res.json(matches);
    } catch (err) {
        console.error('[GetAllMatches]', err.message);
        res.status(500).json({ message: 'Server error.' });
    }
};

/**
 * PATCH /api/items/:id/status (admin only)
 * Update item status (open / matched / resolved)
 */
const updateItemStatus = async (req, res) => {
    const { id } = req.params;
    const { status } = req.body;

    if (!['open', 'matched', 'verified', 'reported', 'pending_physical', 'physically_verified', 'resolved'].includes(status)) {
        return res.status(400).json({ message: 'Invalid status value.' });
    }

    try {
        if (status === 'physically_verified') {
            await db.query(
                `UPDATE items SET status = ?, physically_verified = TRUE, verification_type = 'Physical', verification_timestamp = NOW(), verified_by = ? WHERE id = ?`,
                [status, req.user.id, id]
            );
        } else {
            await db.query('UPDATE items SET status = ? WHERE id = ?', [status, id]);
        }

        res.json({ message: `Item #${id} status updated to '${status}'.` });
    } catch (err) {
        console.error('[UpdateStatus]', err.message);
        res.status(500).json({ message: 'Server error.' });
    }
};

/**
 * GET /api/admin/stats (admin only)
 * Summary statistics for the admin dashboard
 */
const getStats = async (req, res) => {
    try {
        const [[{ total }]]   = await db.query('SELECT COUNT(*) AS total FROM items');
        const [[{ lost }]]    = await db.query('SELECT COUNT(*) AS lost FROM items WHERE type="lost"');
        const [[{ found }]]   = await db.query('SELECT COUNT(*) AS found FROM items WHERE type="found"');
        const [[{ open }]]    = await db.query('SELECT COUNT(*) AS open FROM items WHERE status="open"');
        const [[{ reported }]] = await db.query('SELECT COUNT(*) AS reported FROM items WHERE status="reported"');
        const [[{ pending_physical }]] = await db.query('SELECT COUNT(*) AS pending_physical FROM items WHERE status="pending_physical"');
        const [[{ physically_verified }]] = await db.query('SELECT COUNT(*) AS physically_verified FROM items WHERE status="physically_verified"');
        const [[{ matched }]] = await db.query('SELECT COUNT(*) AS matched FROM items WHERE status="matched"');
        const [[{ resolved }]]= await db.query('SELECT COUNT(*) AS resolved FROM items WHERE status="resolved"');
        const [[{ users }]]   = await db.query('SELECT COUNT(*) AS users FROM users');
        const [[{ totalMatches }]] = await db.query('SELECT COUNT(*) AS totalMatches FROM matches');

        res.json({ total, lost, found, open, reported, pending_physical, physically_verified, matched, resolved, users, totalMatches });
    } catch (err) {
        console.error('[GetStats]', err.message);
        res.status(500).json({ message: 'Server error.' });
    }
};

/**
 * DELETE /api/items/:id
 * - user: delete own item
 * - admin/police: delete any item
 * - does not touch blockchain records (no blockchain table in this project)
 */
const deleteItem = async (req, res) => {
    const itemId = Number(req.params.id);
    if (!itemId || isNaN(itemId) || itemId <= 0) {
        return res.status(400).json({ message: 'Invalid item ID.' });
    }

    try {
        const [items] = await db.query('SELECT * FROM items WHERE id = ?', [itemId]);
        if (items.length === 0) {
            return res.status(404).json({ message: 'Item not found.' });
        }

        const item = items[0];
        const user = req.user;

        if (!user || !user.role) {
            return res.status(403).json({ message: 'Unauthorized.' });
        }

        if (user.role === 'user' && item.user_id !== user.id) {
            return res.status(403).json({ message: 'Users can only delete their own items.' });
        }

        if (!['user', 'admin', 'police'].includes(user.role)) {
            return res.status(403).json({ message: 'Unauthorized role.' });
        }

        await db.query('DELETE FROM items WHERE id = ?', [itemId]);

        return res.status(200).json({ message: 'Item deleted successfully.' });
    } catch (err) {
        console.error('[DeleteItem]', err.message);
        return res.status(500).json({ message: 'Server error.' });
    }
};

module.exports = { createItem, getAllItems, getOpenItems, getItemById, getAllMatches, updateItemStatus, getStats, submitPhysical, deleteItem };
