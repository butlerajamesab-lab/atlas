// Build src/reference/fecStackOrgNames.json: every organization name
// that CMS lists as an owner or disclosed party in the national
// ownership stack run (owner_type O), as the FEC receipts pull's query
// list. Deterministic: names are trimmed, upper-cased, de-duplicated and
// sorted. Individuals (owner_type I) are never read into the list.
//
// usage: node scripts/build-fec-name-list.mjs <links.jsonl or .jsonl.gz> <run.json>
import { createReadStream, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { createGunzip } from 'node:zlib';
import { createInterface } from 'node:readline';

const [linksPath, runPath] = process.argv.slice(2);
if (!linksPath || !runPath) {
  console.error('usage: node scripts/build-fec-name-list.mjs <links.jsonl[.gz]> <run.json>');
  process.exit(2);
}
const fileSha = createHash('sha256').update(readFileSync(linksPath)).digest('hex');
const run = JSON.parse(readFileSync(runPath, 'utf8')).run;
let input = createReadStream(linksPath);
if (linksPath.endsWith('.gz')) input = input.pipe(createGunzip());
const names = new Set();
let links = 0;
for await (const line of createInterface({ input, crlfDelay: Infinity })) {
  if (!line.trim()) continue;
  links += 1;
  const a = JSON.parse(line).attributes || {};
  if (a.owner_type !== 'O') continue;
  const n = String(a.owner_name || '').trim().toUpperCase().split(/\s+/).join(' ');
  if (n) names.add(n);
}
if (links !== run.link_count) {
  console.error(`links file has ${links} links, run.json says ${run.link_count}`);
  process.exit(1);
}
const out = {
  purpose: 'Query list for the FEC Schedule A receipts pull (fecCampaignFinanceAdapter.ingestFecOrgReceipts)',
  rule: 'every owner_name with owner_type O in the national ownership stack run, trimmed, upper-cased, inner spaces collapsed, de-duplicated, sorted; individuals never included',
  source: {
    engine_id: run.engine_id,
    engine_version: run.engine_version,
    link_set_hash: run.link_set_hash,
    link_count: run.link_count,
    links_file_sha256: fileSha,
  },
  name_count: names.size,
  names: [...names].sort(),
};
writeFileSync(new URL('../src/reference/fecStackOrgNames.json', import.meta.url), `${JSON.stringify(out, null, 1)}\n`);
console.log(JSON.stringify({ name_count: out.name_count, links, links_file_sha256: fileSha }));
