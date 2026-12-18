#!/usr/bin/env node
// Load every reference table from the project files and check its pin,
// columns and keys. Read-only; prints one receipt per table.
//   node scripts/verify-reference-tables.mjs /mnt/project-files
import { join } from 'node:path';
import { REFERENCE_TABLES, loadReferenceTable } from '../src/reference/referenceTables.js';

const root = process.argv[2] ?? '/mnt/project-files';
let failed = 0;
for (const t of REFERENCE_TABLES) {
  try {
    console.log(JSON.stringify(loadReferenceTable(t.table_id, join(root, t.project_file)).receipt));
  } catch (e) {
    failed += 1;
    console.log(JSON.stringify({ table_id: t.table_id, error: e.message }));
  }
}
process.exit(failed ? 1 : 0);
