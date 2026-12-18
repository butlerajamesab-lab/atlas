#!/usr/bin/env node
// Build the FEC and WA PDC money lanes from the filed money files.
// Read-only dry run; prints the lane sums and gate counts.
//   node scripts/build-money-lanes.mjs /mnt/project-files 2026-12-18
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { parseCsvText, referenceTable } from '../src/reference/referenceTables.js';
import { moneyRecords } from '../src/adapters/moneyMatchFiles.js';
import { buildMoneyLanes } from '../src/lanes/moneyLanes.js';

const [root = '/mnt/project-files', asOf] = process.argv.slice(2);
if (!asOf) { console.error('usage: build-money-lanes.mjs ROOT AS_OF'); process.exit(2); }
const read = (id) => {
  const t = referenceTable(id);
  const bytes = readFileSync(join(root, t.project_file));
  const sha = createHash('sha256').update(bytes).digest('hex');
  if (sha !== t.sha256) throw new Error(`sha256 mismatch for ${t.project_file}`);
  return { rows: parseCsvText(bytes.toString('utf8')), sha };
};
const fec = read('money_name_match_fec_wa_stack');
const pdc = read('money_name_match_pdc_wa_stack');
const result = buildMoneyLanes(moneyRecords({ fecRows: fec.rows, fecSha: fec.sha, pdcRows: pdc.rows, pdcSha: pdc.sha }), { as_of: asOf });
console.log(JSON.stringify(result, null, 1));
