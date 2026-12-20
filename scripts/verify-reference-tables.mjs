#!/usr/bin/env node
// Load every reference table and check its pin, columns and keys.
// Read-only; prints one receipt per table.
//   From a folder:   node scripts/verify-reference-tables.mjs /mnt/project-files
//   From storage:    REFERENCE_STORAGE_URL=... REFERENCE_STORAGE_KEY=... REFERENCE_STORAGE_BUCKET=... \
//                    [REFERENCE_STORAGE_PREFIX=files/] node scripts/verify-reference-tables.mjs --storage
// The storage key is read from the environment and never printed.
import { join } from 'node:path';
import { REFERENCE_TABLES, loadReferenceTable, loadReferenceTableFromStorage } from '../src/reference/referenceTables.js';

const storage = process.argv[2] === '--storage';
const root = storage ? null : (process.argv[2] ?? '/mnt/project-files');
const cfg = {
  supabaseUrl: process.env.REFERENCE_STORAGE_URL,
  key: process.env.REFERENCE_STORAGE_KEY,
  bucket: process.env.REFERENCE_STORAGE_BUCKET,
  prefix: process.env.REFERENCE_STORAGE_PREFIX ?? '',
};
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
