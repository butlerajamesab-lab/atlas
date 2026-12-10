#!/usr/bin/env node
// Elder-care inversions over the CMS release files, nationwide. Dry
// run: reads local files, writes one JSON report, never connects to a
// database. Citations and penalties pass the foundation gate first
// (one release, real dates, USPS places, duplicates once). Provider
// Information is a facility snapshot, not an event lane: it is read
// as facility attributes keyed by CCN (rating, icons, the two most
// recent standard survey dates).
//
// node --max-old-space-size=8192 scripts/build-elder-care-inversions.mjs \
//   --providers NH_ProviderInfo.csv --health NH_HealthCitations.csv \
//   --penalties NH_Penalties.csv --release 2026-11-01 --as-of 2026-12-10 --out report.json

import { createReadStream, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { parseCsvRows } from './loadCmsNationalBulk.mjs';
import { fileSha256 } from './build-company-stack.mjs';
import { readFileRecords } from './build-cms-facility-lanes.mjs';
import { runGate } from '../src/foundation/gate.js';
import { normalizePlace } from '../src/foundation/places.js';
import { findInversions, inversionInputsFromGate } from '../src/lanes/elderCareInversions.js';

export async function readProviders(path) {
  const providers = new Map();
  const held = [];
  let headers = null;
  let row = 0;
  for await (const values of parseCsvRows(createReadStream(path))) {
    if (!headers) { headers = values.map((h) => h.replace(/^﻿/, '').trim()); continue; }
    if (values.length === 1 && values[0] === '') continue;
    const get = (name) => String(values[headers.indexOf(name)] ?? '').trim();
    const ccn = get('CMS Certification Number (CCN)');
    const place = normalizePlace(get('State'));
    const at = row++;
    if (!ccn) { held.push({ offset: at, reason: 'no_ccn' }); continue; }
    if (place.reason) { held.push({ offset: at, reason: place.reason }); continue; }
    if (providers.has(ccn)) { held.push({ offset: at, reason: 'duplicate' }); continue; }
    providers.set(ccn, {
      state: place.place,
      name: get('Provider Name'),
      overall_rating: get('Overall Rating'),
      high_performing_icon: get('High Performing Icon'),
      last_standard_survey: get('Rating Cycle 1 Standard Survey Health Date'),
      previous_standard_survey: get('Rating Cycle 2 Standard Health Survey Date'),
      processing_date: get('Processing Date'),
      offset: at,
    });
  }
  return { providers, held, rows: row };
}

async function main(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 2) args[argv[i].replace(/^--/, '')] = argv[i + 1];
  for (const need of ['providers', 'health', 'penalties', 'release', 'as-of', 'out']) if (!args[need]) throw new Error(`missing --${need}`);
  const prov = await readProviders(args.providers);
  const otherRelease = [...prov.providers.values()].filter((p) => p.processing_date !== args.release).length;
  if (otherRelease) throw new Error(`provider file holds ${otherRelease} rows from another release`);
  const records = [...await readFileRecords('health', args.health), ...await readFileRecords('penalties', args.penalties)];
  const gate = runGate(records, { as_of: args['as-of'], releases: { cms_health_deficiency: args.release, cms_penalty: args.release } });
  const { citations, penalties } = inversionInputsFromGate(records, gate);
  const result = findInversions({ providers: prov.providers, citations, penalties, releaseDate: args.release });
  const report = {
    run_kind: 'dry_run_local_files_no_database',
    inputs: {
      providers: { file_sha256: fileSha256(args.providers), rows: prov.rows, held: prov.held },
      health: { file_sha256: fileSha256(args.health) },
      penalties: { file_sha256: fileSha256(args.penalties) },
      offsets_note: 'offset = data row number in the named file (0 = first data row)',
    },
    gate: { run_hash: gate.run_hash, status: gate.status, lanes: gate.lanes, as_of: gate.as_of, releases: gate.releases },
    ...result,
  };
  writeFileSync(args.out, JSON.stringify(report, null, 2));
  console.log(JSON.stringify({ gate: gate.lanes, findings: result.findings.map((f) => ({ id: f.definition_id, domains: f.domains, count: f.count, unit: f.count_unit, wa: f.by_state.WA ?? 0 })) }, null, 2));
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  main(process.argv.slice(2)).catch((error) => { console.error(error); process.exit(1); });
}
