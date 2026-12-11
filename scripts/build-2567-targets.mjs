// Build the list of CMS Form 2567 health-inspection reports to fetch
// for one state, from a frozen CMS Health Deficiencies file.
// Document lane (brief 2026-12-10; Alexander's yes 2026-12-10).
//
// One target per (CCN, survey date). Each target carries the kinds to
// try, in order, and the citation rows the report must hold (tag and
// grade), so binding the text back to the rows needs no database read.
// Kinds come from CMS's own flags on the rows: a date with standard
// citations tries the standard report first; a date with complaint
// citations tries the complaint report. Only the complaint link format
// has been proven (four WA reports, 2026-12-10); the fetch receipts
// every attempt, so the standard format gets tested, not assumed.
//
// Usage:
//   node scripts/build-2567-targets.mjs --health NH_HealthCitations.csv \
//     --state WA --release 2026-11-01 --out docs/lanes/wa-2567-targets-2026-11.json

import { createReadStream, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { parseCsvRows } from './loadCmsNationalBulk.mjs';
import { fileSha256 } from './build-company-stack.mjs';

export function buildForm2567Targets(rows, { state, release }) {
  const bySurvey = new Map();
  const held = [];
  for (const r of rows) {
    if (r.state !== state) continue;
    if (r.processing_date !== release) { held.push({ reason: 'other_release', ccn: r.ccn, survey_date: r.survey_date, processing_date: r.processing_date }); continue; }
    if (r.survey_type !== 'Health') { held.push({ reason: 'not_health_survey', ccn: r.ccn, survey_date: r.survey_date, survey_type: r.survey_type }); continue; }
    const key = `${r.ccn}|${r.survey_date}`;
    if (!bySurvey.has(key)) bySurvey.set(key, { ccn: r.ccn, survey_date: r.survey_date, standard: false, complaint: false, rows: [] });
    const t = bySurvey.get(key);
    t.standard ||= r.standard === 'Y';
    t.complaint ||= r.complaint === 'Y';
    t.rows.push([r.tag, r.scope_severity]);
  }
  const targets = [...bySurvey.values()]
    .sort((a, b) => (a.ccn < b.ccn ? -1 : a.ccn > b.ccn ? 1 : a.survey_date < b.survey_date ? -1 : a.survey_date > b.survey_date ? 1 : 0))
    .map((t) => ({
      ccn: t.ccn,
      survey_date: t.survey_date,
      kinds: [...(t.standard ? ['standard-inspection'] : []), ...(t.complaint ? ['complaint-inspection'] : [])],
      rows: t.rows.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0)),
    }));
  return { targets, held };
}

const COLUMNS = {
  ccn: 'CMS Certification Number (CCN)',
  state: 'State',
  survey_date: 'Survey Date',
  survey_type: 'Survey Type',
  tag: 'Deficiency Tag Number',
  scope_severity: 'Scope Severity Code',
  standard: 'Standard Deficiency',
  complaint: 'Complaint Deficiency',
  processing_date: 'Processing Date',
};

export async function readHealthRows(path) {
  let header = null;
  const out = [];
  for await (const values of parseCsvRows(createReadStream(path))) {
    if (!header) { header = values.map((v) => v.replace(/^﻿/, '')); continue; }
    const row = {};
    for (const [key, column] of Object.entries(COLUMNS)) {
      const i = header.indexOf(column);
      if (i < 0) throw new Error(`cms_2567_targets_missing_column: ${column}`);
      row[key] = (values[i] ?? '').trim();
    }
    out.push(row);
  }
  return out;
}

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 2) args[argv[i].replace(/^--/, '')] = argv[i + 1];
  for (const k of ['health', 'state', 'release', 'out']) if (!args[k]) throw new Error(`cms_2567_targets_flag_required: --${k}`);
  return args;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const args = parseArgs(process.argv.slice(2));
  const rows = await readHealthRows(args.health);
  const { targets, held } = buildForm2567Targets(rows, { state: args.state, release: args.release });
  const report = {
    built_from: { file: 'CMS Health Deficiencies (r5ix-sfxw)', file_sha256: await fileSha256(args.health), release: args.release, state: args.state },
    target_count: targets.length,
    row_count: targets.reduce((n, t) => n + t.rows.length, 0),
    held_count: held.length,
    held,
    targets,
  };
  writeFileSync(args.out, `${JSON.stringify(report)}\n`);
  console.log(JSON.stringify({ target_count: report.target_count, row_count: report.row_count, held_count: report.held_count }));
}
