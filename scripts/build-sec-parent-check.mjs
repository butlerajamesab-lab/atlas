#!/usr/bin/env node
// SEC Exhibit 21 lists of several parent companies against CMS WA enrollments and owner rows.
// Local files only; writes nothing to any database.
// node scripts/build-sec-parent-check.mjs --cms-dir <CMS files> --sec-dir <folder of <TICKER>-<file>.htm>
//   --key docs/keys/wa-wider-ownership-sec.key.json [--vi-key docs/keys/wa-vertical-integration.key.json] [--out file]
import { createReadStream, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { parseCsvRows } from './loadCmsNationalBulk.mjs';
import { findKindFiles } from './build-vertical-integration.mjs';
import { headerIndex } from '../src/stack/cmsOwnershipSource.js';
import { exhibit21Lines, secParentCheck, checkSecParentKey } from '../src/stack/widerOwnership.js';

const arg = (n) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : null; };
const sha256 = (p) => createHash('sha256').update(readFileSync(p)).digest('hex');

export async function readEnrollmentsAndOwnerIds(dir) {
  const enrollments = []; const ownerIds = new Map();
  for (const [kind, f] of Object.entries(findKindFiles(dir))) {
    let get = null;
    for await (const row of parseCsvRows(createReadStream(f.enrollments))) {
      if (!get) { get = headerIndex(row, ['ENROLLMENT ID', 'ENROLLMENT STATE', 'CCN', 'ORGANIZATION NAME'], `${kind} enrollments`); continue; }
      enrollments.push({ kind, enrollment_id: get(row, 'ENROLLMENT ID'), state: get(row, 'ENROLLMENT STATE'), ccn: get(row, 'CCN'), organization: get(row, 'ORGANIZATION NAME') });
    }
    get = null;
    for await (const row of parseCsvRows(createReadStream(f.owners))) {
      if (!get) { get = headerIndex(row, ['ENROLLMENT ID', 'ASSOCIATE ID - OWNER'], `${kind} owners`); continue; }
      const k = `${kind}|${get(row, 'ENROLLMENT ID')}`;
      if (!ownerIds.has(k)) ownerIds.set(k, new Set());
      ownerIds.get(k).add(get(row, 'ASSOCIATE ID - OWNER'));
    }
  }
  return { enrollments, ownerIds };
}

export function filersFromKey(key, secDir) {
  const files = readdirSync(secDir);
  const tickers = [...new Set(Object.keys(key.source_files).map((f) => f.split('-')[0]))];
  return tickers.map((ticker) => {
    const name = Object.keys(key.source_files).find((f) => f.startsWith(`${ticker}-`));
    if (!files.includes(name)) throw new Error(`sec_file_missing ${name}`);
    if (sha256(`${secDir}/${name}`) !== key.source_files[name].sha256) throw new Error(`sec_source_mismatch ${name}`);
    return { ticker, lines: exhibit21Lines(readFileSync(`${secDir}/${name}`, 'utf8')), cms_parent_ids: key.expected_wa[ticker]?.cms_parent_ids || [] };
  });
}

async function main() {
  const key = JSON.parse(readFileSync(arg('key'), 'utf8'));
  const viKey = JSON.parse(readFileSync(arg('vi-key') || 'docs/keys/wa-vertical-integration.key.json', 'utf8'));
  const files = findKindFiles(arg('cms-dir'));
  for (const [name, pin] of Object.entries(viKey.source_files)) {
    const held = Object.values(files).flatMap((f) => [f.enrollments, f.owners]).find((p) => p.endsWith(`/${name}`));
    if (!held || sha256(held) !== pin.sha256) throw new Error(`cms_source_mismatch ${name}`);
  }
  const filers = filersFromKey(key, arg('sec-dir'));
  const { enrollments, ownerIds } = await readEnrollmentsAndOwnerIds(arg('cms-dir'));
  const results = secParentCheck(filers, enrollments, ownerIds, { state: key.state });
  const out = { results, key_check: checkSecParentKey(results, key) };
  if (arg('out')) writeFileSync(arg('out'), JSON.stringify(out, null, 2) + '\n');
  console.log(JSON.stringify(out.key_check), results.map((r) => `${r.ticker}:${r.sec_name_ccns.length}/${r.ccns_with_cms_parent.length}`).join(' '));
  if (!out.key_check.pass) process.exit(1);
}
if (import.meta.url === `file://${process.argv[1]}`) main().catch((e) => { console.error(e.message); process.exit(1); });
