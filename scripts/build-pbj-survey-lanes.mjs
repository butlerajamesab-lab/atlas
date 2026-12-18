#!/usr/bin/env node
// Build the CMS survey-events lane (with the 42 CFR 488.414
// candidate check) and the PBJ daily nurse staffing lane from the CMS
// release files. Dry run: reads local files, writes JSON/CSV, never
// connects to a database.
//
// Survey events + 488.414 candidate:
//   node --max-old-space-size=8192 scripts/build-pbj-survey-lanes.mjs survey \
//     --survey-dates NH_SurveyDates_Nov2026.csv --health NH_HealthCitations_Nov2026.csv \
//     --providers NH_ProviderInfo_Nov2026.csv --release 2026-11-01 --as-of 2026-12-18 --out survey.json
//
// PBJ (one or more quarterly files; each file is gated on its own, in
// groups of whole CCNs, because the lane key starts with the CCN):
//   node scripts/build-pbj-survey-lanes.mjs pbj --as-of 2026-12-18 --out pbj-quarters.csv \
//     --receipts pbj-receipts.json FILE.csv [FILE.csv ...]
//
// Offsets are row numbers in the file (0 = first data row), not Atlas
// offsets; every file's sha256 is written in the output.

import { createReadStream, writeFileSync } from 'node:fs';
import { basename } from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseCsvRows, mapBulkRow } from './loadCmsNationalBulk.mjs';
import { readFileRecords } from './build-cms-facility-lanes.mjs';
import { fileSha256 } from './build-company-stack.mjs';
import {
  canonicalPbjHeaders, normalizePbjDailyNurseStaffing, normalizeCmsSurveyDate, SURVEY_DATES_HEADERS,
} from '../src/adapters/cmsPbjAdapter.js';
import { buildSurveyEvents } from '../src/lanes/surveyEvents.js';
import { addPbjBatch, finishPbjRows, PBJ_DEFINITIONS, PBJ_STAFFING_ENGINE } from '../src/lanes/pbjStaffing.js';

function args(argv) {
  const out = { _: [] };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i].startsWith('--')) { out[argv[i].slice(2)] = argv[i + 1]; i += 1; } else out._.push(argv[i]);
  }
  return out;
}

export async function readSurveyDateRecords(path, { stateByCcn, stateSource, sha }) {
  const records = [];
  let headers = null;
  let offset = 0;
  for await (const values of parseCsvRows(createReadStream(path))) {
    if (!headers) {
      headers = values.map((h) => h.replace(/^\uFEFF/, '').trim());
      const missing = Object.keys(SURVEY_DATES_HEADERS).filter((h) => !headers.includes(h));
      if (missing.length) throw new Error(`cms_survey_dates_header_missing: ${missing.join(',')}`);
      continue;
    }
    if (values.length === 1 && values[0] === '') continue;
    const record = {};
    headers.forEach((h, i) => { if (SURVEY_DATES_HEADERS[h]) record[SURVEY_DATES_HEADERS[h]] = values[i] ?? ''; });
    const signal = normalizeCmsSurveyDate(record, { stateByCcn, stateSource, sourceSha256: sha });
    records.push({ stream_id: 'cms_nh_survey_dates_national', offset: offset++, signal_type: signal.signal_type, payload: signal.payload });
  }
  return records;
}

export async function readProviderStates(path) {
  const states = new Map();
  let headers = null;
  for await (const values of parseCsvRows(createReadStream(path))) {
    if (!headers) { headers = values.map((h) => h.replace(/^\uFEFF/, '').trim()); continue; }
    if (values.length === 1 && values[0] === '') continue;
    const r = mapBulkRow('providers', headers, values);
    if (r.cms_certification_number_ccn) states.set(r.cms_certification_number_ccn.trim(), (r.state ?? '').trim());
  }
  return states;
}

async function runSurvey(a) {
  const shas = {
    survey_dates: await fileSha256(a['survey-dates']),
    health: await fileSha256(a.health),
    providers: await fileSha256(a.providers),
  };
  const stateByCcn = await readProviderStates(a.providers);
  const stateSource = `CMS Provider Information ${basename(a.providers)} sha256 ${shas.providers}`;
  const records = [
    ...(await readSurveyDateRecords(a['survey-dates'], { stateByCcn, stateSource, sha: shas.survey_dates })),
    ...(await readFileRecords('health', a.health)),
  ];
  const result = buildSurveyEvents(records, {
    as_of: a['as-of'],
    releases: { cms_survey_event: a.release, cms_health_deficiency: a.release },
  });
  const out = { files: Object.fromEntries(Object.entries(shas).map(([k, v]) => [k, { file: basename(a[k === 'survey_dates' ? 'survey-dates' : k]), sha256: v }])), ...result };
  writeFileSync(a.out, `${JSON.stringify(out, null, 1)}\n`);
  console.log(JSON.stringify({ national: result.national, WA: result.by_state.WA, run_hash: result.run_hash, gate: result.gate.lanes }));
}

const CSV_COLUMNS = [
  'ccn', 'state', 'quarter', 'name_as_listed', 'first_day', 'last_day', 'days_reported', 'days_summed', 'days_with_blank_cells', 'resident_days',
  'rn_hours', 'lpn_hours', 'nurse_aide_hours', 'total_nurse_hours',
  'rn_contract_hours', 'lpn_contract_hours', 'nurse_aide_contract_hours', 'total_contract_hours',
  'rn_hours_per_resident_day', 'nurse_aide_hours_per_resident_day', 'total_nurse_hours_per_resident_day',
  'days_with_zero_rn_hours', 'incomplete_flag_days',
];
const csvCell = (v) => {
  if (v === null || v === undefined) return '';
  const s = String(v);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

export async function gatePbjFile(path, { asOf, acc, groupSize = 500 }) {
  const sha = await fileSha256(path);
  const file = basename(path);
  let header = null;
  let offset = 0;
  let batch = [];
  let batchCcns = new Set();
  const totals = { rows: 0, admitted: 0, held: {} };
  const flush = () => {
    if (!batch.length) return;
    const summary = addPbjBatch(acc, batch, { as_of: asOf });
    totals.admitted += summary.admitted_count;
    for (const [reason, n] of Object.entries(summary.lanes.cms_pbj_daily_nurse_staffing?.held ?? {})) totals.held[reason] = (totals.held[reason] ?? 0) + n;
    batch = [];
    batchCcns = new Set();
  };
  for await (const values of parseCsvRows(createReadStream(path))) {
    if (!header) { header = canonicalPbjHeaders(values); continue; }
    if (values.length === 1 && values[0] === '') continue;
    const signal = normalizePbjDailyNurseStaffing(values, header, { sourceFile: file, sourceSha256: sha });
    const ccn = signal.payload.cms_certification_number_ccn;
    if (!batchCcns.has(ccn) && batchCcns.size >= groupSize) flush();
    batchCcns.add(ccn);
    batch.push({ stream_id: 'cms_pbj_daily_nurse_staffing_national', offset: offset++, signal_type: signal.signal_type, payload: signal.payload });
    totals.rows += 1;
  }
  flush();
  return {
    file, sha256: sha, ...totals,
    header_check: { unknown_columns: header.unknown_columns, duplicate_columns: header.duplicate_columns, absent_fields: header.absent_fields },
  };
}

async function runPbj(a) {
  const receipts = [];
  const rows = [];
  for (const path of a._) {
    const acc = new Map();
    const receipt = await gatePbjFile(path, { asOf: a['as-of'], acc });
    const finished = finishPbjRows(acc);
    receipt.home_quarters = finished.length;
    receipts.push(receipt);
    rows.push(...finished);
    console.log(JSON.stringify({ file: receipt.file, rows: receipt.rows, admitted: receipt.admitted, held: receipt.held, home_quarters: finished.length }));
  }
  rows.sort((x, y) => x.ccn.localeCompare(y.ccn) || x.quarter.localeCompare(y.quarter));
  writeFileSync(a.out, `${[CSV_COLUMNS.join(','), ...rows.map((r) => CSV_COLUMNS.map((c) => csvCell(r[c])).join(','))].join('\n')}\n`);
  writeFileSync(a.receipts, `${JSON.stringify({ engine: PBJ_STAFFING_ENGINE, as_of: a['as-of'], definitions: PBJ_DEFINITIONS, files: receipts }, null, 1)}\n`);
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [mode, ...rest] = process.argv.slice(2);
  const a = args(rest);
  if (mode === 'survey') await runSurvey(a);
  else if (mode === 'pbj') await runPbj(a);
  else { console.error('usage: build-pbj-survey-lanes.mjs survey|pbj ...'); process.exit(2); }
}
