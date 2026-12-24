#!/usr/bin/env node
// Nursing-home ownership changes: the lane, graded against its key,
// and the before/after view. Dry run: reads local files, writes JSON
// and CSV, never connects to a database.
//
// node --max-old-space-size=8192 scripts/build-snf-ownership-changes.mjs \
//   --chow SNF_CHOW_2026.09.29.csv --npis SNF_CHOW_NPIs_2026.09.29.csv --release 2026-09-29 \
//   --snf-enrollments SNF_Enrollments_2026.11.12.csv --snf-owners SNF_All_Owners_2026.11.12.csv \
//   --chow-owners SNF_CHOW_Owners_2026.09.29.csv --provider-info NH_ProviderInfo_Nov2026.csv \
//   --pbj-dir DIR_OF_PBJ_LANE_QUARTER_CSVS --health NH_HealthCitations_Nov2026.csv \
//   --survey-dates NH_SurveyDates_Nov2026.csv --key docs/keys/owner-changes/SNF_OWNERSHIP_CHANGES_KEY_v0.4.1.json \
//   --as-of 2026-12-24 --out-dir OUT
//
// The PBJ quarter CSVs are the output of Atlas's existing PBJ lane
// (scripts/build-pbj-survey-lanes.mjs pbj), one per CMS quarter file.

import crypto from 'node:crypto';
import { readFileSync, readdirSync, writeFileSync, mkdirSync } from 'node:fs';
import { basename, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseCsvRows } from './loadCmsNationalBulk.mjs';
import { readFileRecords } from './build-cms-facility-lanes.mjs';
import { runGate } from '../src/foundation/gate.js';
import {
  CHOW_HEADERS, CHOW_NPI_HEADERS, CHOW_STREAM, chowHeaderIndex, normalizeCmsChow, normalizeCmsChowNpi,
} from '../src/adapters/cmsChowAdapter.js';
import { SURVEY_DATES_HEADERS } from '../src/adapters/cmsPbjAdapter.js';
import { buildOwnershipChanges, OWNERSHIP_CHANGES_ENGINE } from '../src/lanes/ownershipChanges.js';

const sha256Bytes = (buf) => crypto.createHash('sha256').update(buf).digest('hex');
const sha256 = (value) => crypto.createHash('sha256').update(JSON.stringify(value)).digest('hex');

// CMS files are UTF-8 except for the odd Windows byte (the 2026-09-29
// change-of-ownership file holds two 0xA0 no-break spaces), so a file
// that is not valid UTF-8 is read as Latin-1, and the output says which.
export function readCmsText(path) {
  const buf = readFileSync(path);
  try {
    return { text: new TextDecoder('utf-8', { fatal: true }).decode(buf).replace(/^\uFEFF/, ''), encoding: 'utf-8', sha256: sha256Bytes(buf) };
  } catch {
    return { text: buf.toString('latin1'), encoding: 'latin-1 (file is not valid UTF-8)', sha256: sha256Bytes(buf) };
  }
}

async function readRows(path) {
  const { text, encoding, sha256: sha } = readCmsText(path);
  const rows = [];
  for await (const values of parseCsvRows([text])) {
    if (values.length === 1 && values[0] === '') continue;
    rows.push(values);
  }
  return { header: rows[0], rows: rows.slice(1), encoding, sha256: sha };
}

export async function readChowRecords(path, { release }) {
  const { header, rows, encoding, sha256: sha } = await readRows(path);
  const fields = chowHeaderIndex(header, CHOW_HEADERS);
  const records = rows.map((values, offset) => {
    const signal = normalizeCmsChow(values, fields, { sourceFile: basename(path), sourceSha256: sha, release });
    return { stream_id: CHOW_STREAM, offset, signal_type: signal.signal_type, payload: signal.payload };
  });
  return { records, encoding, sha256: sha };
}

export async function readChowNpis(path, { release }) {
  const { header, rows, encoding, sha256: sha } = await readRows(path);
  const fields = chowHeaderIndex(header, CHOW_NPI_HEADERS);
  return { npis: rows.map((v) => normalizeCmsChowNpi(v, fields, { sourceFile: basename(path), sourceSha256: sha, release }).payload), encoding, sha256: sha };
}

async function readKeyed(path, keyColumn) {
  const { header, rows, sha256: sha } = await readRows(path);
  const i = header.indexOf(keyColumn);
  if (i < 0) throw new Error(`${basename(path)} has no ${keyColumn} column`);
  return { values: rows.map((r) => r[i]), header, rows, sha256: sha };
}

export function gradeLane(admitted, held, extra, key) {
  const P = admitted;
  const wa = P.filter((p) => p.buyer_enrollment_state === 'WA');
  const tally = (f) => Object.fromEntries(Object.entries(P.reduce((m, p) => { m[f(p)] = (m[f(p)] ?? 0) + 1; return m; }, {})).sort(([a], [b]) => a.localeCompare(b)));
  const keys = new Map();
  for (const p of P) { const k = `${p.buyer_enrollment_id}|${p.seller_enrollment_id}|${p.effective_date}`; keys.set(k, (keys.get(k) ?? 0) + 1); }
  const dates = P.map((p) => p.effective_date).sort();
  const actual = {
    rows: P.length + held.length,
    type_counts: tally((p) => p.chow_type_text),
    effective_date_min: dates[0],
    effective_date_max: dates[dates.length - 1],
    blank_effective_dates: held.filter((h) => h.detail === 'effective_date').length,
    distinct_buyer_ccn: new Set(P.map((p) => p.buyer_ccn)).size,
    rows_buyer_ccn_ne_seller_ccn: P.filter((p) => p.buyer_ccn !== p.seller_ccn).length,
    duplicate_buyer_seller_date_keys: [...keys.values()].filter((n) => n > 1).length,
    rows_by_year: tally((p) => p.effective_date.slice(0, 4)),
    buyer_state_not_seller_state: P.filter((p) => p.buyer_enrollment_state !== p.seller_enrollment_state).length,
    wa_rows_buyer_state: wa.length,
    wa_distinct_ccn: new Set(wa.map((p) => p.buyer_ccn)).size,
    wa_rows_2024_on: wa.filter((p) => p.effective_date >= '2024-01-01').length,
    wa_newest_effective: wa.map((p) => p.effective_date).sort().pop(),
    ...extra,
  };
  const checks = Object.entries(key.expected_counts)
    .filter(([k]) => k in actual)
    .map(([k, expected]) => ({ check: k, expected, actual: actual[k], pass: JSON.stringify(expected) === JSON.stringify(actual[k]) }));
  return { actual, checks, passed: checks.filter((c) => c.pass).length, of: checks.length };
}

async function readPbjLaneDir(dir) {
  const rows = [];
  const files = readdirSync(dir).filter((f) => f.endsWith('.csv')).sort();
  for (const f of files) {
    let header = null;
    for await (const values of parseCsvRows([readFileSync(join(dir, f), 'utf8')])) {
      if (!header) { header = values; continue; }
      if (values.length === 1 && values[0] === '') continue;
      const g = (c) => values[header.indexOf(c)];
      rows.push({
        ccn: g('ccn'), state: g('state'), quarter: g('quarter'),
        days_summed: Number(g('days_summed')), resident_days: Number(g('resident_days')),
        rn_hours: Number(g('rn_hours')), total_nurse_hours: Number(g('total_nurse_hours')),
      });
    }
  }
  return { rows, files };
}

async function readSurveyDates(path) {
  const { header, rows, sha256: sha } = await readRows(path);
  const map = header.map((h) => SURVEY_DATES_HEADERS[h.replace(/^\uFEFF/, '').trim()]);
  const ccnI = map.indexOf('cms_certification_number_ccn');
  const dateI = map.indexOf('survey_date');
  const typeI = map.indexOf('type_of_survey');
  const relI = map.indexOf('processing_date');
  if ([ccnI, dateI, typeI, relI].some((i) => i < 0)) throw new Error('survey dates header not recognised');
  return {
    surveys: rows.map((r) => ({ ccn: r[ccnI].trim(), survey_date: r[dateI].trim(), type: r[typeI].trim(), release: r[relI].trim() })),
    sha256: sha,
  };
}

const csvCell = (v) => {
  if (v === null || v === undefined) return '';
  const s = String(v);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

// Which of the key's known gaps touch this row (ids from key.known_gaps).
export function gapsForRow(r, gaps) {
  const ids = new Set(gaps.map((g) => g.id));
  const out = [];
  const add = (id) => { if (ids.has(id)) out.push(id); };
  add('older_chow_releases_not_read'); add('other_change_label_current_file_only');
  if (r.inspections.after.status === 'covered') add('federal_shutdown_fall_2025');
  if (r.windows.sale_quarter === '2025Q3') add('september_2026_surveys_incomplete');
  if ([...r.windows.before.quarters, ...r.windows.after.quarters].includes('2020Q1')) add('pbj_2020q1_thin');
  add('change_of_ownership_not_control');
  return out;
}

function flatten(r) {
  const s = r.staffing; const i = r.inspections;
  return {
    buyer_ccn: r.buyer_ccn, joined_ccn: r.joined_ccn, ccn_join: r.ccn_join, longer_ccn_zip_check: r.longer_ccn_zip_check ?? '',
    state: r.state, effective_date: r.effective_date, sale_quarter: r.windows.sale_quarter, chow_type: r.chow_type,
    seller_organization: r.seller.organization_name, seller_associate_id: r.seller.associate_id, seller_enrollment_id: r.seller.enrollment_id,
    buyer_organization: r.buyer.organization_name, buyer_associate_id: r.buyer.associate_id, buyer_enrollment_id: r.buyer.enrollment_id,
    staffing_before_status: s.before.status, staffing_before_total_hprd: s.before.total_nurse_hours_per_resident_day ?? '', staffing_before_rn_hprd: s.before.rn_hours_per_resident_day ?? '',
    staffing_after_status: s.after.status, staffing_after_total_hprd: s.after.total_nurse_hours_per_resident_day ?? '', staffing_after_rn_hprd: s.after.rn_hours_per_resident_day ?? '',
    comparison_before_total_hprd: s.comparison_before.total_nurse_hours_per_resident_day ?? '', comparison_after_total_hprd: s.comparison_after.total_nurse_hours_per_resident_day ?? '',
    comparison_before_rn_hprd: s.comparison_before.rn_hours_per_resident_day ?? '', comparison_after_rn_hprd: s.comparison_after.rn_hours_per_resident_day ?? '',
    inspections_before_status: i.before.status, health_surveys_before: i.before.health_surveys ?? '', health_citations_before: i.before.health_citations ?? '', harm_or_worse_before: i.before.harm_or_worse_citations ?? '',
    inspections_after_status: i.after.status, health_surveys_after: i.after.health_surveys ?? '', health_citations_after: i.after.health_citations ?? '', harm_or_worse_after: i.after.harm_or_worse_citations ?? '',
    comparison_homes_inspections: i.comparison_before.homes ?? '', comparison_citations_before: i.comparison_before.health_citations ?? '', comparison_citations_after: i.comparison_after.health_citations ?? '',
    owner_ids_on_both_sides_5pct_or_more: r.labels.owner_ids_on_both_sides_5pct_or_more.join(' '),
    other_ownership_changes_in_span_this_file: r.labels.other_ownership_changes_in_span_this_file.join(' '),
    known_gaps: r.known_gaps.join(' '),
  };
}

// CMS Provider Information (same release as the citations): every certified home with its
// official CCN and State. Fails on a missing column or a repeated CCN.
export async function readProviderInfo(path) {
  const { text, sha256: digest } = readCmsText(path);
  const rows = [];
  for await (const values of parseCsvRows([text])) rows.push(values);
  const head = rows[0];
  const ccnI = head.indexOf('CMS Certification Number (CCN)');
  const stI = head.indexOf('State');
  const relI = head.indexOf('Processing Date');
  const zipI = head.indexOf('ZIP Code');
  if (ccnI < 0 || stI < 0 || relI < 0 || zipI < 0) throw new Error('cms_provider_info_header_mismatch');
  const homes = new Map(); const releases = new Set(); const zips = new Map();
  for (const r of rows.slice(1)) {
    if (r.length === 1 && r[0] === '') continue;
    const ccn = r[ccnI].trim();
    if (homes.has(ccn)) throw new Error(`cms_provider_info_duplicate_ccn ${ccn}`);
    homes.set(ccn, r[stI].trim()); releases.add(r[relI].trim()); zips.set(ccn, (r[zipI] || '').trim().slice(0, 5));
  }
  return { homes: new Map([...homes.entries()].sort(([x], [y]) => x.localeCompare(y))), zips, releases: [...releases].sort(), sha256: digest };
}

export async function main(argv) {
  const a = {};
  for (let k = 0; k < argv.length; k += 2) a[argv[k].replace(/^--/, '')] = argv[k + 1];
  for (const need of ['chow', 'npis', 'release', 'as-of', 'key', 'out-dir']) if (!a[need]) throw new Error(`missing --${need}`);
  mkdirSync(a['out-dir'], { recursive: true });
  const key = JSON.parse(readFileSync(a.key, 'utf8'));

  const chow = await readChowRecords(a.chow, { release: a.release });
  const npis = await readChowNpis(a.npis, { release: a.release });
  const gate = runGate(chow.records, { as_of: a['as-of'] });
  const byRef = new Map(chow.records.map((r) => [String(r.offset), r.payload]));
  const admitted = gate.admitted.map((x) => byRef.get(String(x.ref.offset)));

  const extra = {};
  const enrollmentZipByCcn = new Map();
  const inputs = { chow: { file: basename(a.chow), sha256: chow.sha256, encoding: chow.encoding }, chow_npis: { file: basename(a.npis), sha256: npis.sha256 } };
  if (a['snf-enrollments']) {
    const enr = await readRows(a['snf-enrollments']);
    const idI = enr.header.indexOf('ENROLLMENT ID'); const ccnI = enr.header.indexOf('CCN');
    const ids = new Set(enr.rows.map((r) => r[idI])); const ccns = new Set(enr.rows.map((r) => r[ccnI]));
    extra.join_buyer_ccn_in_snf_enrollments = admitted.filter((p) => ccns.has(p.buyer_ccn)).length;
    extra.join_buyer_enrollment_in_snf_enrollments = admitted.filter((p) => ids.has(p.buyer_enrollment_id)).length;
    extra.join_seller_enrollment_in_snf_enrollments = admitted.filter((p) => ids.has(p.seller_enrollment_id)).length;
    inputs.snf_enrollments = { file: basename(a['snf-enrollments']), sha256: enr.sha256 };
    const zipI = enr.header.indexOf('ZIP CODE');
    for (const r of enr.rows) if (r[ccnI] && zipI >= 0) enrollmentZipByCcn.set(r[ccnI], (r[zipI] || '').slice(0, 5));
  }
  if (a['snf-owners']) {
    const own = await readKeyed(a['snf-owners'], 'ENROLLMENT ID');
    const ids = new Set(own.values);
    extra.join_buyer_enrollment_in_snf_all_owners = admitted.filter((p) => ids.has(p.buyer_enrollment_id)).length;
    inputs.snf_all_owners = { file: basename(a['snf-owners']), sha256: own.sha256 };
  }
  const chowEnr = new Set(admitted.flatMap((p) => [p.buyer_enrollment_id, p.seller_enrollment_id]));
  extra.npi_rows = npis.npis.length;
  extra.npi_rows_enrollment_in_chow = npis.npis.filter((n) => chowEnr.has(n.enrollment_id)).length;
  extra.multiple_npi_flag_rows = admitted.filter((p) => p.buyer_multiple_npi_flag === 'Y' || p.seller_multiple_npi_flag === 'Y').length;
  const grade = gradeLane(admitted, gate.held, extra, key);
  const lane = { engine: OWNERSHIP_CHANGES_ENGINE, key: { id: key.key_id, version: key.version }, inputs, gate: { run_hash: gate.run_hash, status: gate.status, lanes: gate.lanes, held: gate.held }, grade };
  writeFileSync(join(a['out-dir'], 'lane.json'), `${JSON.stringify(lane, null, 1)}\n`);
  console.log(JSON.stringify({ lane_checks: `${grade.passed} of ${grade.of}`, failed: grade.checks.filter((c) => !c.pass) }));

  if (!a['pbj-dir'] || !a.health || !a['survey-dates']) return;
  if (!a['provider-info']) throw new Error('--provider-info (the same release\'s NH_ProviderInfo file) is required: it is the comparison population');
  const pbj = await readPbjLaneDir(a['pbj-dir']);
  const healthRecords = await readFileRecords('health', a.health);
  const citations = healthRecords.map((r) => ({ ccn: r.payload.cms_certification_number_ccn, state: r.payload.state, survey_date: r.payload.survey_date, scope_severity_code: r.payload.scope_severity_code, release: r.payload.processing_date }));
  const releases = new Set(citations.map((c) => c.release));
  if (releases.size !== 1) throw new Error(`health citations hold ${releases.size} releases`);
  const sv = await readSurveyDates(a['survey-dates']);
  const svReleases = new Set(sv.surveys.map((s) => s.release));
  if (svReleases.size !== 1 || [...svReleases][0] !== [...releases][0]) throw new Error('survey dates and citations are from different releases');
  const pi = await readProviderInfo(a['provider-info']);
  if (pi.releases.length !== 1 || pi.releases[0] !== [...releases][0]) throw new Error(`provider information release ${pi.releases.join(',')} is not the citations release ${[...releases][0]}`);
  const releaseHomes = pi.homes;

  if (!a['chow-owners']) throw new Error('--chow-owners (SNF_CHOW_Owners file, same release as the change-of-ownership file) is required for the owner-on-both-sides label');
  const co = await readRows(a['chow-owners']);
  const coI = (h) => { const i = co.header.indexOf(h); if (i < 0) throw new Error(`cms_chow_owners_header_mismatch ${h}`); return i; };
  // CMS's own role codes: 34 = 5% or greater direct ownership interest, 35 = 5% or greater
  // indirect. The percentage column is blank on many rows, so it is not used.
  const eI = coI('ENROLLMENT ID'); const oI = coI('ASSOCIATE ID - OWNER'); const rI = coI('ROLE CODE - OWNER');
  const owners5 = new Map();
  for (const r of co.rows) {
    if (!(r[rI] === '34' || r[rI] === '35') || !r[oI]) continue;
    if (!owners5.has(r[eI])) owners5.set(r[eI], new Set());
    owners5.get(r[eI]).add(r[oI]);
  }
  const labels = new Map();
  for (const p of admitted) {
    const b = owners5.get(p.buyer_enrollment_id) ?? new Set(); const sl = owners5.get(p.seller_enrollment_id) ?? new Set();
    labels.set(`${p.buyer_enrollment_id}|${p.seller_enrollment_id}`, { owner_ids_on_both_sides: [...b].filter((x) => sl.has(x)).sort() });
  }
  inputs.chow_owners = { file: basename(a['chow-owners']), sha256: co.sha256 };
  // ZIP check for CCNs joined by their first six characters: the enrollment file's ZIP for the
  // as-written CCN against Provider Information's ZIP for the six-character home.
  const zipChecks = new Map();
  for (const p of admitted) {
    const c = p.buyer_ccn;
    if (c.length <= 6) continue;
    const ez = enrollmentZipByCcn.get(c); const pz = pi.zips.get(c.slice(0, 6));
    zipChecks.set(c, !ez || !pz ? 'no_zip_to_compare' : ez === pz ? 'same_zip' : 'zip_differs');
  }
  const view = buildOwnershipChanges({ sales: admitted, pbj: pbj.rows, citations, surveys: sv.surveys, releaseHomes, labels, zipChecks });
  const knownGaps = key.known_gaps ?? [];
  for (const r of view.rows) r.known_gaps = gapsForRow(r, knownGaps);
  inputs.health_citations = { file: basename(a.health), sha256: readCmsText(a.health).sha256, release: [...releases][0] };
  inputs.survey_dates = { file: basename(a['survey-dates']), sha256: sv.sha256 };
  inputs.provider_information = { file: basename(a['provider-info']), sha256: pi.sha256, release: pi.releases[0], homes: pi.homes.size };
  inputs.pbj_lane_csvs = pbj.files.map((f) => ({ file: f, sha256: sha256Bytes(readFileSync(join(a['pbj-dir'], f))) }));
  const runHash = sha256({ engine: OWNERSHIP_CHANGES_ENGINE, key: key.version, inputs, rows_hash: sha256(view.rows), known_gaps: knownGaps });
  writeFileSync(join(a['out-dir'], 'before-after.json'), `${JSON.stringify({ engine: OWNERSHIP_CHANGES_ENGINE, key: { id: key.key_id, version: key.version }, method: key.before_after_method, known_gaps: knownGaps, inputs, summary: view.summary, run_hash: runHash, rows: view.rows }, null, 1)}\n`);
  const flat = view.rows.map(flatten);
  const cols = Object.keys(flat[0] ?? {});
  writeFileSync(join(a['out-dir'], 'before-after.csv'), `${[cols.join(','), ...flat.map((r) => cols.map((c) => csvCell(r[c])).join(','))].join('\n')}\n`);
  writeFileSync(join(a['out-dir'], 'run.json'), `${JSON.stringify({ engine: OWNERSHIP_CHANGES_ENGINE, run_hash: runHash, rows_hash: sha256(view.rows), lane_run_hash: gate.run_hash, summary: view.summary, known_gaps: knownGaps, inputs }, null, 1)}\n`);
  console.log(JSON.stringify({ run_hash: runHash, summary: view.summary }));
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  main(process.argv.slice(2)).catch((error) => { console.error(error); process.exit(1); });
}
