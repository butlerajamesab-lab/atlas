// Elder-care dossier for one state, generated from the files Atlas
// reads, so its numbers cannot drift from the data (decided 2026-12-11
// under Alexander's "move this ball forward"; status doc
// https://claude.ai/artifact/EEQcow9WSWbS9Susw5zBW7).
//
// Deterministic: the same input files give the same dossier. No
// scores, no ranks, no labels beyond the agencies' own words.
// Names: the hierarchy (facilities, owners, controllers) as filed;
// never residents, families or people who reported.
//
// Inputs (all public, all hashed into the dossier):
//   --providers  CMS Provider Information (4pq5-n9py)
//   --health     CMS Health Deficiencies (r5ix-sfxw)
//   --penalties  CMS Penalties (g6vv-u9sr)
//   --enrollments CMS SNF Enrollments (CCN -> enrollment ID)
//   --owners     CMS SNF All Owners
//   --hcris      CMS SNF Cost Report summary for one fiscal year
//   --inversions report from scripts/build-elder-care-inversions.mjs
//   --reports    folder of 2567 PDFs named <ccn>-health-<kind>-<date>.pdf (optional)
//   --state WA --release 2026-11-01 --as-of 2026-12-11 --out-dir DIR

import { createReadStream, readFileSync, readdirSync, writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseCsvRows } from './loadCmsNationalBulk.mjs';
import { fileSha256 } from './build-company-stack.mjs';
import { readForm2567Text } from '../src/adapters/cmsForm2567Text.js';

const HARM = new Set(['G', 'H', 'I', 'J', 'K', 'L']);
const IJ = new Set(['J', 'K', 'L']);
const NO_ACTUAL_HARM = new Set(['A', 'B', 'C', 'D', 'E', 'F']);
// CMS owner roles that the dossier lists for each home. Codes as CMS
// files them; the text column is printed as filed.
const ROLES_SHOWN = new Set(['34', '35', '40', '41', '42', '43', '44', '45']);

export async function readCsv(path, encoding) {
  let header = null;
  const out = [];
  const stream = encoding ? createReadStream(path, { encoding }) : createReadStream(path);
  for await (const values of parseCsvRows(stream)) {
    if (!header) { header = values.map((v) => v.replace(/^﻿/, '').trim()); continue; }
    const row = {};
    header.forEach((h, i) => { row[h] = (values[i] ?? '').trim(); });
    out.push(row);
  }
  return out;
}

const money = (n) => `$${Math.round(n).toLocaleString('en-US')}`;
const pct = (a, b) => (b ? `${((100 * a) / b).toFixed(0)}%` : 'n/a');
const tagOf = (r) => (r['Deficiency Tag Number'] || '').padStart(4, '0');

// Names the grades present, e.g. "D or E"; never a range wider than the data.
function gradeBand(grades) {
  if (!grades.length) return 'no such grades';
  if (grades.length === 1) return grades[0];
  return `${grades.slice(0, -1).join(', ')} or ${grades[grades.length - 1]}`;
}

export function buildDossierModel({ providers, health, penalties, enrollments, owners, hcris, inversions, reports, state, release }) {
  const prov = providers.filter((p) => p.State === state);
  const ccns = new Set(prov.map((p) => p['CMS Certification Number (CCN)']));
  const held = { health_other_release: 0, penalties_other_release: 0 };
  const cit = health.filter((r) => ccns.has(r['CMS Certification Number (CCN)']) && (r['Processing Date'] === release || (held.health_other_release++, false)));
  const pen = penalties.filter((r) => ccns.has(r['CMS Certification Number (CCN)']) && (r['Processing Date'] === release || (held.penalties_other_release++, false)));

  const revenue = new Map();
  const hcrisState = hcris.filter((r) => r['State Code'] === state);
  const hcrisStateTotal = { reports: hcrisState.length, facilities: new Set(hcrisState.map((r) => r['Provider CCN'])).size, net_patient_revenue: hcrisState.reduce((n, r) => n + Number(r['Net Patient Revenue'] || 0), 0) };
  for (const r of hcris) {
    if (!ccns.has(r['Provider CCN'])) continue;
    const prev = revenue.get(r['Provider CCN']) ?? { net_patient_revenue: 0, reports: 0, fiscal_years: [] };
    prev.net_patient_revenue += Number(r['Net Patient Revenue'] || 0);
    prev.reports += 1;
    prev.fiscal_years.push(`${r['Fiscal Year Begin Date']} to ${r['Fiscal Year End Date']}`);
    revenue.set(r['Provider CCN'], prev);
  }

  const enrollByCcn = new Map();
  for (const e of enrollments) if (ccns.has(e.CCN)) {
    if (!enrollByCcn.has(e.CCN)) enrollByCcn.set(e.CCN, new Set());
    enrollByCcn.get(e.CCN).add(e['ENROLLMENT ID']);
  }
  const ownersByEnroll = new Map();
  for (const o of owners) {
    if (!ROLES_SHOWN.has(o['ROLE CODE - OWNER'])) continue;
    if (!ownersByEnroll.has(o['ENROLLMENT ID'])) ownersByEnroll.set(o['ENROLLMENT ID'], []);
    ownersByEnroll.get(o['ENROLLMENT ID']).push(o);
  }

  const findingsByCcn = new Map();
  const inversionSummary = [];
  for (const f of inversions.findings) {
    const items = f.items.filter((i) => i.state === state);
    inversionSummary.push({ id: f.definition_id, label: f.label, law: f.law, unproven: f.unproven, national: f.count, state: items.length, items });
    for (const i of items) if (i.ccn) {
      if (!findingsByCcn.has(i.ccn)) findingsByCcn.set(i.ccn, []);
      findingsByCcn.get(i.ccn).push(f.definition_id.replace('atlas.inversion.', ''));
    }
  }

  const homes = prov.map((p) => {
    const ccn = p['CMS Certification Number (CCN)'];
    const rows = cit.filter((r) => r['CMS Certification Number (CCN)'] === ccn);
    const tagDates = new Map();
    for (const r of rows) {
      const t = tagOf(r);
      if (!tagDates.has(t)) tagDates.set(t, new Set());
      tagDates.get(t).add(r['Survey Date']);
    }
    const abuse = rows.filter((r) => tagOf(r) === '0600');
    const p_ = pen.filter((r) => r['CMS Certification Number (CCN)'] === ccn);
    const standardDates = [...new Set(rows.filter((r) => r['Standard Deficiency'] === 'Y').map((r) => r['Survey Date']))].sort();
    const hierarchy = [];
    for (const enr of enrollByCcn.get(ccn) ?? []) for (const o of ownersByEnroll.get(enr) ?? []) {
      const name = o['ORGANIZATION NAME - OWNER'] || [o['FIRST NAME - OWNER'], o['MIDDLE NAME - OWNER'], o['LAST NAME - OWNER']].filter(Boolean).join(' ');
      hierarchy.push({ name, role: o['ROLE TEXT - OWNER'], percent: o['PERCENTAGE OWNERSHIP'] || '', since: o['ASSOCIATION DATE - OWNER'] || '' });
    }
    const seen = new Set();
    const uniqueHierarchy = hierarchy
      .sort((a, b) => (a.role + a.name).localeCompare(b.role + b.name))
      .filter((h) => { const k = `${h.name}|${h.role}`; if (seen.has(k)) return false; seen.add(k); return true; });
    return {
      ccn,
      name: p['Provider Name'],
      city: p['City/Town'],
      ownership_type: p['Ownership Type'],
      legal_business_name: p['Legal Business Name'],
      chain: p['Chain Name'] || '',
      beds: p['Number of Certified Beds'],
      overall_rating: p['Overall Rating'] || 'not rated',
      abuse_icon: p['Abuse Icon'],
      special_focus: p['Special Focus Status'] || '',
      revenue: revenue.get(ccn) ?? null,
      citations: rows.length,
      harm_or_worse: rows.filter((r) => HARM.has(r['Scope Severity Code'])).length,
      immediate_jeopardy: rows.filter((r) => IJ.has(r['Scope Severity Code'])).length,
      abuse_citations: abuse.map((r) => ({ date: r['Survey Date'], grade: r['Scope Severity Code'] })).sort((a, b) => a.date.localeCompare(b.date)),
      failure_to_report: rows.filter((r) => tagOf(r) === '0609').map((r) => ({ date: r['Survey Date'], grade: r['Scope Severity Code'] })).sort((a, b) => a.date.localeCompare(b.date)),
      tags_at_3_plus_surveys: [...tagDates.values()].filter((s) => s.size >= 3).length,
      last_standard_survey: standardDates[standardDates.length - 1] ?? null,
      fines: p_.filter((r) => r['Penalty Type'] === 'Fine').reduce((n, r) => n + Number(r['Fine Amount'] || 0), 0),
      fine_count: p_.filter((r) => r['Penalty Type'] === 'Fine').length,
      payment_denials: p_.filter((r) => r['Penalty Type'] !== 'Fine').length,
      findings: (findingsByCcn.get(ccn) ?? []).sort(),
      hierarchy: uniqueHierarchy,
      reports: (reports ?? []).filter((d) => d.header.ccn === ccn),
    };
  }).sort((a, b) => a.name.localeCompare(b.name));

  const abuseAll = cit.filter((r) => tagOf(r) === '0600');
  return {
    state,
    release,
    held,
    totals: {
      homes: homes.length,
      citations: cit.length,
      harm_or_worse: cit.filter((r) => HARM.has(r['Scope Severity Code'])).length,
      homes_with_harm: homes.filter((h) => h.harm_or_worse > 0).length,
      immediate_jeopardy: cit.filter((r) => IJ.has(r['Scope Severity Code'])).length,
      abuse_citations: abuseAll.length,
      abuse_no_actual_harm: abuseAll.filter((r) => NO_ACTUAL_HARM.has(r['Scope Severity Code'])).length,
      // The grades actually present among the no-actual-harm abuse citations, so the text names the real band.
      abuse_no_actual_harm_grades: [...new Set(abuseAll.map((r) => r['Scope Severity Code']).filter((g) => NO_ACTUAL_HARM.has(g)))].sort(),
      homes_abuse_and_failure_to_report_same_survey: homes.filter((h) => h.abuse_citations.some((a) => h.failure_to_report.some((f) => f.date === a.date))).length,
      fines: pen.filter((r) => r['Penalty Type'] === 'Fine').reduce((n, r) => n + Number(r['Fine Amount'] || 0), 0),
      homes_fined: new Set(pen.filter((r) => r['Penalty Type'] === 'Fine').map((r) => r['CMS Certification Number (CCN)'])).size,
      payment_denials: pen.filter((r) => r['Penalty Type'] !== 'Fine').length,
      homes_with_denial: new Set(pen.filter((r) => r['Penalty Type'] !== 'Fine').map((r) => r['CMS Certification Number (CCN)'])).size,
      hcris_state_reports: hcrisStateTotal.reports,
      hcris_state_facilities: hcrisStateTotal.facilities,
      hcris_state_net_patient_revenue: hcrisStateTotal.net_patient_revenue,
      hcris_reports: [...revenue.values()].reduce((n, r) => n + r.reports, 0),
      hcris_facilities: revenue.size,
      net_patient_revenue: [...revenue.values()].reduce((n, r) => n + r.net_patient_revenue, 0),
      fines_at_hcris_homes: pen.filter((r) => r['Penalty Type'] === 'Fine' && revenue.has(r['CMS Certification Number (CCN)'])).reduce((n, r) => n + Number(r['Fine Amount'] || 0), 0),
      homes_without_hcris: homes.filter((h) => !revenue.has(h.ccn)).map((h) => h.ccn).sort(),
      homes_with_tag_at_3_plus: homes.filter((h) => h.tags_at_3_plus_surveys > 0).length,
    },
    inversions: inversionSummary,
    homes,
  };
}

function lawLine(law) {
  if (!law) return '';
  const quotes = (Array.isArray(law.quote) ? law.quote : [law.quote]).filter(Boolean).map((q) => `> "${q}"`).join('\n>\n');
  return `> **${law.cite}**\n>\n${quotes}\n>\n> Source: ${law.source_url ?? ''}${law.read_by ? `. ${law.read_by}` : ''}`;
}

export function renderDossier(model, { sources, asOf }) {
  const t = model.totals;
  const out = [];
  out.push(`# Elder-care dossier: ${model.state} nursing homes`);
  out.push('');
  out.push(`Generated by Atlas from public CMS files, release ${model.release}, as of ${asOf}. Every number below is computed from the files listed under Sources and can be regenerated from them. Nothing here is a score or a rank. Facilities, owners and controllers are named as they appear in public filings. Residents, families and the people who reported are never named.`);
  out.push('');
  out.push('## 1. The record on one page');
  out.push('');
  // Like-for-like: fines and revenue at the same homes (listed by CMS and filing a cost report).
  const perThousand = t.net_patient_revenue ? (t.fines_at_hcris_homes / 2.8) / (t.net_patient_revenue / 1000) : 0;
  out.push(`**The numbers.** ${t.homes} homes. Net patient revenue ${money(t.hcris_state_net_patient_revenue)} in the state's FY2024 cost reports (${t.hcris_state_reports} reports, ${t.hcris_state_facilities} facilities); ${money(t.net_patient_revenue)} of it at the ${t.hcris_facilities} homes on today's CMS list (the rest filed by facilities no longer listed). Federal fines on record ${money(t.fines)} at ${t.homes_fined} homes in the penalties file's rolling three-year window (${money(t.fines_at_hcris_homes)} at the ${t.hcris_facilities} homes with cost reports), about $${perThousand.toFixed(2)} per $1,000 of revenue per year at those same homes if spread over 2.8 years. Listed homes with no FY2024 cost report: ${t.homes_without_hcris.join(', ') || 'none'}. Payment denials: ${t.payment_denials} at ${t.homes_with_denial} homes.`);
  out.push('');
  out.push(`**The grades.** ${t.citations} health citations; ${t.harm_or_worse} graded actual harm or worse, at ${t.homes_with_harm} homes; ${t.immediate_jeopardy} immediate jeopardy. Of ${t.abuse_citations} abuse citations (F600), ${t.abuse_no_actual_harm} (${pct(t.abuse_no_actual_harm, t.abuse_citations)}) are graded "no actual harm" (${gradeBand(t.abuse_no_actual_harm_grades)}). ${t.homes_abuse_and_failure_to_report_same_survey} homes were cited for abuse and for failing to report (F609) at the same survey.`);
  out.push('');
  out.push(`**The law against the record.** See section 2. Each finding quotes the regulation as read on eCFR and lists what the public files cannot show.`);
  out.push('');
  out.push('## 2. Findings');
  out.push('');
  for (const f of model.inversions) {
    out.push(`### ${f.label}`);
    out.push('');
    out.push(`${model.state}: **${f.state}** · national: ${f.national} · definition \`${f.id}\``);
    out.push('');
    const law = lawLine(f.law);
    if (law.trim()) { out.push(law); out.push(''); }
    if (f.unproven?.length) { out.push('**Not shown by the public files:**'); for (const u of f.unproven) out.push(`- ${u}`); out.push(''); }
  }
  out.push('### Abuse confirmed, graded "no actual harm", in the inspectors\' words');
  out.push('');
  out.push(`${t.abuse_no_actual_harm} of ${t.abuse_citations} abuse citations in ${model.state} are graded "no actual harm" (${gradeBand(t.abuse_no_actual_harm_grades)}). Where the inspection report has been read by the document lane, the inspectors' own text follows, as CMS printed it (residents de-identified by CMS).`);
  out.push('');
  for (const h of model.homes) for (const d of h.reports) for (const c of d.citations.filter((x) => x.tag === 'F0600')) {
    out.push(`#### ${h.name} (${h.ccn}), survey ${d.header.survey_date}: ${c.level_of_harm}; residents affected: ${c.residents_affected}`);
    out.push('');
    out.push(`> ${c.statement}`);
    out.push('');
  }
  out.push('CMS guidance beside it (SOM Appendix P, IV.E, Transmittal 156, 2016): severity is set "based on the highest level of physical or psychosocial outcome", and "the survey team should use the reasonable person concept when the resident\'s psychosocial outcome may not be readily determined", including where there are "cognitive impairments". Not yet checked: whether a later CMS release replaced this text.');
  out.push('');
  out.push('## 3. Home by home');
  out.push('');
  for (const h of model.homes) {
    out.push(`### ${h.name} (CCN ${h.ccn}), ${h.city}`);
    out.push('');
    out.push(`- Ownership type: ${h.ownership_type}. Legal business name: ${h.legal_business_name || 'not listed'}.${h.chain ? ` Chain: ${h.chain}.` : ''} Certified beds: ${h.beds}.`);
    out.push(`- Overall rating: ${h.overall_rating}. Abuse icon: ${h.abuse_icon}.${h.special_focus ? ` Special focus status: ${h.special_focus}.` : ''}`);
    out.push(`- Net patient revenue (FY2024 cost report${h.revenue && h.revenue.reports > 1 ? 's, summed' : ''}): ${h.revenue ? money(h.revenue.net_patient_revenue) : 'no FY2024 cost report in the file'}.`);
    out.push(`- Health citations: ${h.citations}; actual harm or worse: ${h.harm_or_worse}; immediate jeopardy: ${h.immediate_jeopardy}; tags cited at three or more surveys: ${h.tags_at_3_plus_surveys}. Last standard survey: ${h.last_standard_survey ?? 'none in the file'}.`);
    out.push(`- Abuse (F600): ${h.abuse_citations.length ? h.abuse_citations.map((a) => `${a.date} (${a.grade})`).join(', ') : 'none'}. Failure to report (F609): ${h.failure_to_report.length ? h.failure_to_report.map((a) => `${a.date} (${a.grade})`).join(', ') : 'none'}.`);
    out.push(`- Fines on record: ${money(h.fines)} (${h.fine_count}). Payment denials: ${h.payment_denials}.`);
    out.push(`- In findings: ${h.findings.length ? h.findings.join(', ') : 'none'}.`);
    if (h.hierarchy.length) {
      out.push('- Ownership and control as filed with CMS:');
      for (const o of h.hierarchy) out.push(`  - ${o.name}: ${o.role}${o.percent ? `, ${o.percent}%` : ''}${o.since ? `, since ${o.since}` : ''}`);
    } else out.push('- Ownership and control: no rows in the CMS owners file for this home\'s enrollment.');
    out.push('');
  }
  out.push('## 4. What this dossier cannot show');
  out.push('');
  out.push('- State fines under RCW 18.51: not in the federal files.');
  out.push('- Terminations, temporary management and state monitoring: no field in the public files.');
  out.push('- Payments to the owners\' related companies (rent, management fees): need the cost-report worksheets (A-8-1), not in the summary file. Planned next.');
  out.push('- Nonprofit insider transactions and related organizations (990 Schedules L and R): not yet read.');
  out.push('- Inspection-report text: only for reports the document lane has read so far.');
  out.push('- Fines are amounts imposed as recorded, not collections. The penalties file is a rolling three-year window; each home\'s citation window is its own last survey cycles.');
  out.push('');
  out.push('## 5. Sources');
  out.push('');
  for (const s of sources) out.push(`- ${s.label}: \`${s.file}\`, sha256 \`${s.sha256}\``);
  if (model.held.health_other_release || model.held.penalties_other_release) out.push(`- Held (other release): ${model.held.health_other_release} citation rows, ${model.held.penalties_other_release} penalty rows.`);
  out.push('');
  return `${out.join('\n')}\n`;
}

function homesCsv(model) {
  const head = ['ccn', 'name', 'city', 'ownership_type', 'overall_rating', 'abuse_icon', 'net_patient_revenue_fy2024', 'citations', 'harm_or_worse', 'immediate_jeopardy', 'abuse_citations', 'abuse_graded_no_actual_harm', 'failure_to_report_citations', 'tags_at_3_plus_surveys', 'last_standard_survey', 'fines', 'payment_denials', 'findings'];
  const esc = (v) => { const s = String(v ?? ''); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const lines = [head.join(',')];
  for (const h of model.homes) lines.push([h.ccn, h.name, h.city, h.ownership_type, h.overall_rating, h.abuse_icon, h.revenue ? Math.round(h.revenue.net_patient_revenue) : '', h.citations, h.harm_or_worse, h.immediate_jeopardy, h.abuse_citations.length, h.abuse_citations.filter((a) => NO_ACTUAL_HARM.has(a.grade)).length, h.failure_to_report.length, h.tags_at_3_plus_surveys, h.last_standard_survey ?? '', Math.round(h.fines), h.payment_denials, h.findings.join(' ')].map(esc).join(','));
  return `${lines.join('\n')}\n`;
}

function parseArgs(argv) {
  const a = {};
  for (let i = 0; i < argv.length; i += 2) a[argv[i].replace(/^--/, '')] = argv[i + 1];
  for (const k of ['providers', 'health', 'penalties', 'enrollments', 'owners', 'hcris', 'inversions', 'state', 'release', 'as-of', 'out-dir']) if (!a[k]) throw new Error(`dossier_flag_required: --${k}`);
  return a;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const a = parseArgs(process.argv.slice(2));
  const reports = [];
  if (a.reports) for (const f of readdirSync(a.reports).filter((x) => x.endsWith('.pdf')).sort()) reports.push(await readForm2567Text(readFileSync(join(a.reports, f))));
  const model = buildDossierModel({
    providers: await readCsv(a.providers),
    health: await readCsv(a.health),
    penalties: await readCsv(a.penalties),
    enrollments: await readCsv(a.enrollments),
    owners: await readCsv(a.owners),
    hcris: await readCsv(a.hcris, 'latin1'),
    inversions: JSON.parse(readFileSync(a.inversions, 'utf8')),
    reports,
    state: a.state,
    release: a.release,
  });
  const sources = [];
  for (const [label, key] of [['CMS Provider Information', 'providers'], ['CMS Health Deficiencies', 'health'], ['CMS Penalties', 'penalties'], ['CMS SNF Enrollments', 'enrollments'], ['CMS SNF All Owners', 'owners'], ['CMS SNF Cost Report FY2024', 'hcris'], ['Atlas elder-care inversions report', 'inversions']]) {
    sources.push({ label, file: a[key].split('/').pop(), sha256: await fileSha256(a[key]) });
  }
  mkdirSync(a['out-dir'], { recursive: true });
  const base = `${a.state.toLowerCase()}-elder-care-dossier-${a.release}`;
  writeFileSync(join(a['out-dir'], `${base}.md`), renderDossier(model, { sources, asOf: a['as-of'] }));
  writeFileSync(join(a['out-dir'], `${base}-homes.csv`), homesCsv(model));
  writeFileSync(join(a['out-dir'], `${base}-model.json`), `${JSON.stringify({ sources, ...model }, null, 1)}\n`);
  console.log(JSON.stringify(model.totals));
}
