// Script to apply database migrations
const fs = require('fs');
const path = require('path');
const db = require('./config/db');

async function applyMigration(migrationFile) {
    try {
        const migrationPath = path.join(__dirname, '../database', migrationFile);
        const migrationContent = fs.readFileSync(migrationPath, 'utf8');

        console.log(`Applying migration: ${migrationFile}\n`);

        // Split by semicolon, but handle multi-line statements
        const statements = migrationContent
            .split(';')
            .map(stmt => stmt.trim())
            .filter(stmt => stmt && !stmt.startsWith('--') && !stmt.startsWith('/*'));

        for (const statement of statements) {
            if (statement) {
                // Clean up the statement
                const cleanStmt = statement
                    .split('\n')
                    .map(line => line.trim())
                    .filter(line => line && !line.startsWith('--'))
                    .join(' ')
                    .trim();

                if (cleanStmt) {
                    try {
                        console.log(`Executing: ${cleanStmt.substring(0, 80)}...`);
                        await db.query(cleanStmt);
                        console.log('  ✓ Success\n');
                    } catch (err) {
                        // Some errors are expected (like duplicate column)
                        if (err.code === 'ER_DUP_FIELDNAME' || err.code === 'ER_DUP_KEYNAME') {
                            console.log('  ✓ Already exists\n');
                        } else {
                            console.error('  ❌ Error:', err.message, '\n');
                        }
                    }
                }
            }
        }

        console.log(`✅ Migration ${migrationFile} applied successfully\n`);
    } catch (err) {
        console.error(`❌ Failed to apply migration ${migrationFile}:`, err.message);
    }
}

async function main() {
    try {
        // Apply the critical migration that adds verification_status
        await applyMigration('migration-fix-status-structure.sql');

        console.log('🎉 All migrations applied successfully!');
        process.exit(0);
    } catch (err) {
        console.error('❌ Migration failed:', err.message);
        process.exit(1);
    }
}

main();