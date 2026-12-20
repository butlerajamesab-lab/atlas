#!/usr/bin/env node
// Load every reference table and check its pin, columns and keys.
// Read-only; prints one receipt per table.
//   From a folder:   node scripts/verify-reference-tables.mjs /mnt/project-files
//   From storage:    node scripts/verify-reference-tables.mjs --storage
//                    (same settings as the live route: REFERENCE_STORAGE_URL or SUPABASE_URL, REFERENCE_STORAGE_KEY or
//                    SUPABASE_SERVICE_ROLE_KEY, REFERENCE_STORAGE_BUCKET default atlas-reference, REFERENCE_STORAGE_PREFIX default '')
// The storage key is read from the environment and never printed.
import { join } from 'node:path';
import { REFERENCE_TABLES, loadReferenceTable, loadReferenceTableFromStorage } from '../src/reference/referenceTables.js';
import { referenceStorageConfig } from '../src/routes/referenceTables.js';

const storage = process.argv[2] === '--storage';
const root = storage ? null : (process.argv[2] ?? '/mnt/project-files');
const cfg = referenceStorageConfig(process.env);
let failed = 0;
for (const t of REFERENCE_TABLES) {
  try {
    const loaded = storage ? await loadReferenceTableFromStorage(t.table_id, cfg) : loadReferenceTable(t.table_id, join(root, t.project_file));
    console.log(JSON.stringify(loaded.receipt));
  } catch (e) {
    failed += 1;
    console.log(JSON.stringify({ table_id: t.table_id, error: e.message }));
  }
}
process.exit(failed ? 1 : 0);
