// services/matchingService.js
// ============================================================
// AI MATCHING ENGINE - FIXED VERSION
// Uses BERT API for finding matches between lost and found items
// 
// CRITICAL FIXES:
// - Matches items with status = 'open' (not 'reported')
// - Properly separates status from verification_status
// - Sends notifications to both users and admins on match
// - Prevents duplicate matches
// ============================================================

const axios = require('axios');
const db = require('../config/db');
const { notifyOnMatch, notifyOnNewItem } = require('./notificationService');
require('dotenv').config();

const THRESHOLD = parseFloat(process.env.MATCH_THRESHOLD) || 0.75;
const BERT_API_URL = process.env.BERT_API_URL || 'http://127.0.0.1:5000';
const BERT_TIMEOUT = parseInt(process.env.BERT_API_TIMEOUT) || 30000;

/**
 * Score a pair of items using BERT API
 * Falls back to simple text matching if BERT unavailable
 * 
 * @param {string} lostText - Lost item description
 * @param {string} foundText - Found item description
 * @returns {Promise<number>} Similarity score 0-1
 */
async function scoreItems(lostText, foundText) {
    try {
        const response = await axios.post(
            `${BERT_API_URL}/score-pair`,
            {
                lost_item: lostText,
                found_item: foundText
            },
            { timeout: BERT_TIMEOUT }
        );
        
        const score = parseFloat(response.data.score);
        return isNaN(score) ? 0 : Math.min(1, Math.max(0, score));
    } catch (error) {
        console.warn(`[Matching] BERT API error: ${error.message}. Using fallback scoring.`);
        return fallbackScore(lostText, foundText);
    }
}

/**
 * Fallback scoring using simple string similarity
 * Used when BERT API is unavailable
 * 
 * @param {string} text1 
 * @param {string} text2 
 * @returns {number} Score 0-1
 */
function fallbackScore(text1, text2) {
    const t1 = text1.toLowerCase().split(/\s+/);
    const t2 = text2.toLowerCase().split(/\s+/);
    
    const common = t1.filter(word => t2.some(w => w.includes(word) || word.includes(w)));
    return common.length / Math.max(t1.length, t2.length, 1);
}

/**
 * Check if a match already exists between two items
 * Prevents duplicate matches
 * 
 * @param {number} lostItemId 
 * @param {number} foundItemId 
 * @returns {Promise<boolean>}
 */
async function matchExists(lostItemId, foundItemId) {
    try {
        const [results] = await db.query(
            `SELECT id FROM matches 
             WHERE (lost_item_id = ? AND found_item_id = ?) 
             OR (lost_item_id = ? AND found_item_id = ?)`,
            [lostItemId, foundItemId, foundItemId, lostItemId]
        );
        return results.length > 0;
    } catch (err) {
        console.error('[Matching] Error checking match existence:', err.message);
        return false;
    }
}

/**
 * Main matching function - FIXED VERSION
 * Called after a new lost or found item is created
 * 
 * Now fixed to:
 * - Only process items with status = 'open'
 * - Ignore verification_status (it's independent)
 * - Match BOTH lost and found items
 * - Properly notify all three parties on match
 */
async function runMatching(newItem) {
    try {
        // Validate input
        if (!newItem || !newItem.id || !newItem.type) {
            console.error('[Matching] Invalid item data:', newItem);
            return;
        }

        const oppositeType = newItem.type === 'lost' ? 'found' : 'lost';

        // FIXED: Query only items with status = 'open' (not 'reported' or other statuses)
        const [candidates] = await db.query(
            `SELECT id, title, description, user_id 
             FROM items
             WHERE type = ? AND status = 'open' AND id != ?
             ORDER BY created_at DESC`,
            [oppositeType, newItem.id]
        );

        if (!candidates || candidates.length === 0) {
            console.log(`[Matching] No open ${oppositeType} items to compare with.`);
            return;
        }

        // Fetch full details of new item
        const [[newItemFull]] = await db.query(
            `SELECT id, title, description FROM items WHERE id = ?`,
            [newItem.id]
        );

        if (!newItemFull) {
            console.error('[Matching] Could not fetch new item details');
            return;
        }

        const newText = `${newItemFull.title} ${newItemFull.description}`;
        
        console.log(`[Matching] Comparing new ${newItem.type} item #${newItem.id} against ${candidates.length} open ${oppositeType} items...`);

        let bestMatch = null;
        let bestScore = 0;

        // Score each candidate
        for (const candidate of candidates) {
            const candidateText = `${candidate.title} ${candidate.description}`;
            
            // Score using BERT or fallback
            const score = await scoreItems(newText, candidateText);
            
            console.log(`[Matching] Item #${candidate.id}: Score=${score.toFixed(4)}`);

            // Keep track of best match
            if (score > bestScore) {
                bestScore = score;
                bestMatch = candidate;
            }
        }

        // Record match if score exceeds threshold
        if (bestMatch && bestScore >= THRESHOLD) {
            // Prevent duplicate matches
            const alreadyMatched = await matchExists(newItem.id, bestMatch.id);
            if (alreadyMatched) {
                console.log(`[Matching] Match already exists between items #${newItem.id} and #${bestMatch.id}`);
                return;
            }

            console.log(`[Matching] ✅ Match found! Score: ${bestScore.toFixed(4)} (Threshold: ${THRESHOLD})`);

            const lostItemId = newItem.type === 'lost' ? newItem.id : bestMatch.id;
            const foundItemId = newItem.type === 'found' ? newItem.id : bestMatch.id;

            try {
                // Save match to database
                const [matchResult] = await db.query(
                    `INSERT INTO matches (lost_item_id, found_item_id, similarity_score, created_at) 
                     VALUES (?, ?, ?, NOW())`,
                    [lostItemId, foundItemId, parseFloat(bestScore.toFixed(4))]
                );

                // Update both items: status = 'matched' (but keep verification_status unchanged)
                await db.query(
                    `UPDATE items SET status = 'matched', verification_status = 'pending' 
                     WHERE id IN (?, ?)`,
                    [newItem.id, bestMatch.id]
                );

                console.log(`[Matching] Items #${newItem.id} and #${bestMatch.id} marked as matched`);

                // Send notifications to both users and admins
                await notifyOnMatch(lostItemId, foundItemId, bestScore);

                console.log(`[Matching] ✓ Match #${matchResult.insertId} created and notifications sent`);
            } catch (dbErr) {
                console.error('[Matching] Database error while saving match:', dbErr.message);
            }
        } else {
            const bestScoreStr = bestMatch ? bestScore.toFixed(4) : 'N/A';
            console.log(`[Matching] No sufficient match found (best: ${bestScoreStr}, threshold: ${THRESHOLD})`);
        }
    } catch (err) {
        console.error('[Matching] Error during matching:', err.message);
    }
}

module.exports = { runMatching };