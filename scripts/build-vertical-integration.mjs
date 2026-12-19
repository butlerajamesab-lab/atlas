#!/usr/bin/env node
// Builds the vertical-integration table from CMS owner + enrollment files and,
// with --key, grades it against a frozen answer key. Local files only; writes
// nothing to any database.
//
// node scripts/build-vertical-integration.mjs --dir <folder of CMS files> --state WA \
//   [--key docs/keys/wa-vertical-integration.key.json] [--out result.json]
// File names follow data.cms.gov: SNF_Enrollments_*, SNF_All_Owners_*, Hospital_Enrollments_*,
// Hospital_Owners_*, HHA_*, Hospice_*, FQHC_*, RHC_* (the newest of each is used).
import { createReadStream, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { basename, join } from 'node:path';
import { parseCsvRows } from './loadCmsNationalBulk.mjs';
import { buildVerticalIntegration, checkVerticalIntegrationKey } from '../src/stack/verticalIntegration.js';

const PREFIX = { SNF: 'SNF', HOSPITAL: 'Hospital', HHA: 'HHA', HOSPICE: 'Hospice', FQHC: 'FQHC', RHC: 'RHC' };

function arg(name) { const i = process.argv.indexOf(`--${name}`); return i > 0 ? process.argv[i + 1] : null; }
const sha = (p) => createHash('sha256').update(readFileSync(p)).digest('hex');

// The held CMS file whose name equals a pinned file name. Compares base names, so a
// --cms-dir of '.' (which yields bare file names) matches the same as a full path.
export function findPinnedCmsFile(files, name) {
  return Object.values(files).flatMap((f) => [f.enrollments, f.owners]).find((p) => p && basename(p) === name);
}

export function findKindFiles(dir) {
  const names = readdirSync(dir).filter((n) => n.endsWith('.csv')).sort();
  const out = {};
  for (const [kind, p] of Object.entries(PREFIX)) {
    const enr = names.filter((n) => n.startsWith(`${p}_Enrollments_`)).pop();
    const own = names.filter((n) => n.startsWith(`${p}_All_Owners_`) || n.startsWith(`${p}_Owners_`)).pop();
    if (enr && own) out[kind] = { enrollments: join(dir, enr), owners: join(dir, own) };
  }
  return out;
}

async function main() {
  const dir = arg('dir'); const state = arg('state');
  if (!dir || !state) throw new Error('usage: --dir <folder> --state <XX> [--key file] [--out file]');
  const files = findKindFiles(dir);
  const inputs = {};
  const pins = {};
  for (const [kind, f] of Object.entries(files)) {
    pins[kind] = { enrollments: { file: f.enrollments.split('/').pop(), sha256: sha(f.enrollments) }, owners: { file: f.owners.split('/').pop(), sha256: sha(f.owners) } };
    inputs[kind] = {
      enrollments: parseCsvRows(createReadStream(f.enrollments)),
      owners: parseCsvRows(createReadStream(f.owners)),
      enrollmentsMeta: { dataset: `cms_${kind.toLowerCase()}_enrollments`, dataset_version: pins[kind].enrollments.file, source_url: 'https://data.cms.gov', file_sha256: pins[kind].enrollments.sha256 },
      ownersMeta: { dataset: `cms_${kind.toLowerCase()}_owners`, dataset_version: pins[kind].owners.file, source_url: 'https://data.cms.gov', file_sha256: pins[kind].owners.sha256 },
    };
  }
  const result = await buildVerticalIntegration(inputs, { state });
  result.source_files = pins;
  const keyPath = arg('key');
  if (keyPath) {
    const key = JSON.parse(readFileSync(keyPath, 'utf8'));
    for (const [f, pin] of Object.entries(key.source_files)) {
      const held = Object.values(pins).flatMap((k) => [k.enrollments, k.owners]).find((x) => x.file === f);
      if (!held || held.sha256 !== pin.sha256) throw new Error(`key_source_mismatch ${f}`);
    }
    result.key_check = checkVerticalIntegrationKey(result, key);
  }
  const out = arg('out');
  if (out) writeFileSync(out, JSON.stringify(result, null, 2) + '\n');
  console.log(JSON.stringify({ owner_count: result.owner_count, held: result.held, row_counts: result.row_counts, key_check: result.key_check }, null, 1));
  if (result.key_check && !result.key_check.pass) process.exit(1);
}

if (import.meta.url === `file://${process.argv[1]}`) main().catch((e) => { console.error(e.message); process.exit(1); });
