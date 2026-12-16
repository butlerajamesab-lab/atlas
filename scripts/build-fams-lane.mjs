// Build the FAMS misconduct lane report (dry run: reads the committed
// extract, writes one JSON report, touches no database).
//
//   node scripts/build-fams-lane.mjs <as_of YYYY-MM-DD> <out.json>
//
// Two runs over the same extract and as_of give byte-identical output.

import { readFileSync, writeFileSync } from 'node:fs';
import { buildFamsLane } from '../src/lanes/famsMisconduct.js';

const [asOf, outPath] = process.argv.slice(2);
if (!asOf || !outPath) {
  console.error('usage: node scripts/build-fams-lane.mjs <as_of YYYY-MM-DD> <out.json>');
  process.exit(2);
}
const document = JSON.parse(readFileSync(new URL('../docs/lanes/tsa-fams-misconduct-2002-2012.rows.json', import.meta.url)));
const report = buildFamsLane(document, { as_of: asOf });
writeFileSync(outPath, `${JSON.stringify(report, null, 2)}\n`);
console.log(`${report.gate.admitted} admitted, ${report.gate.held} held; run_hash ${report.run_hash}`);
