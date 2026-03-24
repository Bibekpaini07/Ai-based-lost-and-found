// Add verification_status column
const db = require('./config/db');

async function addColumn() {
    try {
        await db.query(`ALTER TABLE items ADD COLUMN verification_status ENUM('pending', 'verified', 'rejected') DEFAULT 'pending' AFTER status`);
        console.log('✅ verification_status column added successfully');
    } catch (err) {
        if (err.code === 'ER_DUP_FIELDNAME') {
            console.log('✅ verification_status column already exists');
        } else {
            console.error('❌ Error adding column:', err.message);
        }
    }
    process.exit(0);
}

addColumn();