#!/usr/bin/env node
// Wider ownership run: SEC Exhibit 21 and CMS MA parent organizations against the
// CMS owner files. Local files only; writes nothing to any database.
// node scripts/build-wider-ownership.mjs --cms-dir <CMS owner/enrollment files> --ex21 <exhibit21.htm>
//   --ma <Monthly_Report_By_Contract_*.csv> [--key docs/keys/wa-wider-ownership.key.json --ma-zip <pinned zip>
//   [--vi-key docs/keys/wa-vertical-integration.key.json]] [--out file]
import { createReadStream, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { parseCsvRows } from './loadCmsNationalBulk.mjs';
import { findKindFiles } from './build-vertical-integration.mjs';
import { headerIndex } from '../src/stack/cmsOwnershipSource.js';
import { parseExhibit21, nameTies, checkWiderOwnershipKey, WIDER_OWNERSHIP_VERSION } from '../src/stack/widerOwnership.js';

const arg = (n) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : null; };

export async function readListings(dir) {
  const listings = [];
  for (const [kind, f] of Object.entries(findKindFiles(dir))) {
    const enr = new Map();
    let get = null;
    for await (const row of parseCsvRows(createReadStream(f.enrollments))) {
      if (!get) { get = headerIndex(row, ['ENROLLMENT ID', 'ENROLLMENT STATE', 'CCN'], `${kind} enrollments`); continue; }
      enr.set(get(row, 'ENROLLMENT ID'), { state: get(row, 'ENROLLMENT STATE'), ccn: get(row, 'CCN') });
    }
    get = null;
    for await (const row of parseCsvRows(createReadStream(f.owners))) {
      if (!get) { get = headerIndex(row, ['ENROLLMENT ID', 'ASSOCIATE ID - OWNER', 'TYPE - OWNER', 'ROLE CODE - OWNER', 'ORGANIZATION NAME - OWNER', 'ASSOCIATION DATE - OWNER'], `${kind} owners`); continue; }
      if (get(row, 'TYPE - OWNER') !== 'O') continue;
      const e = enr.get(get(row, 'ENROLLMENT ID')) || {};
      listings.push({ kind, owner_associate_id: get(row, 'ASSOCIATE ID - OWNER'), owner_type: 'O', owner_name: get(row, 'ORGANIZATION NAME - OWNER'), role_code: get(row, 'ROLE CODE - OWNER'), association_date: get(row, 'ASSOCIATION DATE - OWNER'), enrollment_state: e.state || null, ccn: e.ccn || null });
    }
  }
  return listings;
}

export async function readMaParents(path) {
  const names = new Set();
  let get = null;
  for await (const row of parseCsvRows(createReadStream(path, { encoding: 'latin1' }))) {
    if (!get) { get = headerIndex(row, ['Contract Number', 'Parent Organization'], 'ma contracts'); continue; }
    const p = get(row, 'Parent Organization');
    if (p) names.add(p);
  }
  return [...names];
}

export async function runWiderOwnership({ cmsDir, ex21Path, maPath }) {
  const listings = await readListings(cmsDir);
  const ex21 = parseExhibit21(readFileSync(ex21Path, 'utf8'));
  const ma = await readMaParents(maPath);
  return {
    version: WIDER_OWNERSHIP_VERSION,
    ex21_items: ex21.length,
    ex21_distinct_names: new Set(ex21.map((x) => x.name)).size,
    ex21_distinct_pairs: new Set(ex21.map((x) => `${x.name}|${x.jurisdiction}`)).size,
    ex21_names: [...new Set(ex21.map((x) => x.name))].sort(),
    ex21_ties: nameTies(ex21.map((x) => x.name), listings, { source: 'sec_exhibit21' }),
    ma_parent_names: ma.length,
    ma_ties: nameTies(ma, listings, { source: 'cms_ma_partd_parent_organization' }),
  };
}

const sha256 = (p) => createHash('sha256').update(readFileSync(p)).digest('hex');

// A key check counts only on the frozen sources. The Exhibit 21 file is pinned
// directly. The MA file is pinned as the CMS zip, so --ma-zip must be the pinned zip
// and --ma the CSV taken from it (its bytes are compared with the zip's entry).
// The CMS owner/enrollment files are pinned in the vertical-integration key.
export async function verifyWiderOwnershipSources(key, { cmsDir, ex21Path, maPath, maZipPath, viKey }) {
  const bad = [];
  const pins = key.source_files;
  const ex = pins['cvs-health-10k-2025-exhibit21.htm'];
  if (!ex || sha256(ex21Path) !== ex.sha256) bad.push('exhibit21 sha256 differs from the key pin');
  const ma = pins['monthly-enrollment-contract-december-2026.zip'];
  if (!maZipPath) bad.push('--ma-zip (the pinned CMS zip) is required with --key');
  else if (!ma || sha256(maZipPath) !== ma.sha256) bad.push('MA zip sha256 differs from the key pin');
  else {
    const { execFileSync } = await import('node:child_process');
    const entry = execFileSync('unzip', ['-Z1', maZipPath], { encoding: 'utf8' }).split('\n').find((n) => n.endsWith('.csv'));
    const fromZip = execFileSync('unzip', ['-p', maZipPath, entry], { maxBuffer: 1 << 28 });
    if (createHash('sha256').update(fromZip).digest('hex') !== sha256(maPath)) bad.push('--ma CSV is not the CSV inside the pinned zip');
  }
  const files = findKindFiles(cmsDir);
  for (const [name, pin] of Object.entries(viKey.source_files)) {
    const held = Object.values(files).flatMap((f) => [f.enrollments, f.owners]).find((p) => p.endsWith(`/${name}`));
    if (!held || sha256(held) !== pin.sha256) bad.push(`CMS file ${name} differs from the pin`);
  }
  if (bad.length) throw new Error(`wider_ownership_source_mismatch: ${bad.join('; ')}`);
}

async function main() {
  const opts = { cmsDir: arg('cms-dir'), ex21Path: arg('ex21'), maPath: arg('ma'), maZipPath: arg('ma-zip') };
  let key = null;
  if (arg('key')) {
    key = JSON.parse(readFileSync(arg('key'), 'utf8'));
    const viKey = JSON.parse(readFileSync(arg('vi-key') || 'docs/keys/wa-vertical-integration.key.json', 'utf8'));
    await verifyWiderOwnershipSources(key, { ...opts, viKey });
  }
  const run = await runWiderOwnership(opts);
  if (key) run.key_check = checkWiderOwnershipKey(run, key);
  if (arg('out')) writeFileSync(arg('out'), JSON.stringify(run, null, 2) + '\n');
  console.log(JSON.stringify({ ex21_items: run.ex21_items, ex21_ties: run.ex21_ties.length, ma_ties: run.ma_ties.length, key_check: run.key_check }, null, 1));
  if (run.key_check && !run.key_check.pass) process.exit(1);
}
if (import.meta.url === `file://${process.argv[1]}`) main().catch((e) => { console.error(e.message); process.exit(1); });
