import axios from 'axios';
import { supabaseResumeStore } from './courtListenerAdapter.js';
import { isFullyStored, postSignalsToAtlas, toIsoTimestamp } from './ingestClient.js';
import { notStated, stated } from './notStated.js';
import { SourceFetchError } from './sourceFetchError.js';
import { daysAgo, recentWholeReading, saveWholeReading } from './weeklyReading.js';

// Single audits from the Federal Audit Clearinghouse: every nonprofit and
// public body that spends enough federal money must be audited. Each report
// prints the tax ID (EIN), the federal ID (UEI), every award and who passed
// the money down, and every finding.
const API_URL = 'https://api.fac.gov';
const REPORT_URL = 'https://app.fac.gov/dissemination/summary/';
const STREAM_ID = 'federal_audits';
// The most rows the Clearinghouse returns for one question.
const ROW_CAP = 20000;
const REPORTS_PER_QUESTION = 60;
const HELD_PAGE = 1000;
// The Clearinghouse refuses (429) questions asked back to back.
const PAUSE_MS = 1500;
const pause = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });
// The contact people, their phones and emails are never asked for.
const REPORT_FIELDS = [
  'report_id', 'audit_year', 'auditee_name', 'auditee_ein', 'auditee_uei', 'auditee_city', 'auditee_state', 'entity_type',
  'fy_start_date', 'fy_end_date', 'fac_accepted_date', 'audit_type', 'total_amount_expended', 'gaap_results',
  'is_going_concern_included', 'is_internal_control_deficiency_disclosed', 'is_internal_control_material_weakness_disclosed',
  'is_material_noncompliance_disclosed', 'is_low_risk_auditee', 'agencies_with_prior_findings', 'auditor_firm_name', 'auditor_ein',
  'is_public', 'resubmission_status', 'resubmission_version',
];
const PARTS = {
  federal_awards: ['report_id', 'award_reference', 'federal_agency_prefix', 'federal_award_extension', 'federal_program_name', 'additional_award_identification', 'amount_expended', 'is_direct', 'is_major', 'audit_report_type', 'passthrough_amount'],
  passthrough: ['report_id', 'award_reference', 'passthrough_id', 'passthrough_name'],
  findings: ['report_id', 'award_reference', 'reference_number', 'type_requirement', 'is_material_weakness', 'is_significant_deficiency', 'is_modified_opinion', 'is_other_matters', 'is_other_findings', 'is_questioned_costs', 'is_repeat_finding', 'prior_finding_ref_numbers'],
  additional_eins: ['report_id', 'additional_ein'],
  additional_ueis: ['report_id', 'additional_uei'],
};

// An ID is used to match records, so words that mean "no ID" are stored blank.
// "GSA_MIGRATION" is the Clearinghouse's own mark for a value lost in its move.
const NO_ID = /^(n\/?a|none|unknown|GSA_MIGRATION)$/i;
const statedId = (value) => (NO_ID.test(String(value ?? '').trim()) ? null : stated(value));

function groupBy(rows, key) {
  const groups = new Map();
  for (const row of rows ?? []) groups.set(key(row), [...(groups.get(key(row)) ?? []), row]);
  return groups;
}

// One finding is listed once for each award it touches. Rows that say the same
// thing are joined; rows of one finding that differ stay apart.
function findingsOf(rows) {
  const said = ({ report_id: _report, award_reference: _award, ...rest }) => rest;
  return [...groupBy(rows, (row) => JSON.stringify(said(row))).values()].map((same) => ({
    ...said(same[0]), awards: same.map((row) => row.award_reference),
  }));
}

// A few auditors type a person and their email after the payer's name. Only the
// organization, which comes first, is kept.
function payerName(printed) {
  const name = stated(printed);
  return name?.includes('@') ? stated(name.split(',')[0].replace(/\S*@\S*/g, '')) : name;
}

export function normalizeFederalAudit(report, parts = {}) {
  if (!report?.report_id) throw new Error('federal_audit_without_report_id');
  const payers = groupBy(parts.passthrough, (row) => row.award_reference);
  const { is_public: _public, ...facts } = report;
  const reportId = report.report_id;
  const said = Object.fromEntries(Object.entries(facts).map(([name, value]) => [name, /_(ein|uei)$/.test(name) ? statedId(value) : stated(value)]));
  return {
    signal_type: 'federal_single_audit',
    timestamp: toIsoTimestamp(report.fac_accepted_date),
    spacetime: { region: `us_state_${report.auditee_state.toLowerCase()}`, jurisdiction: 'us_federal', city: stated(report.auditee_city) },
    provenance: { channel: 'federal_audit_clearinghouse', source_system: 'fac_api', source_url: `${REPORT_URL}${reportId}` },
    payload: {
      external_id: reportId,
      ...said,
      additional_eins: (parts.additional_eins ?? []).map((row) => statedId(row.additional_ein)).filter(Boolean),
      additional_ueis: (parts.additional_ueis ?? []).map((row) => statedId(row.additional_uei)).filter(Boolean),
      awards: (parts.federal_awards ?? []).map((award) => ({
        award_reference: award.award_reference,
        program_number: `${award.federal_agency_prefix}.${award.federal_award_extension}`,
        program_name: stated(award.federal_program_name),
        award_id: statedId(award.additional_award_identification),
        amount_expended: award.amount_expended,
        is_direct: stated(award.is_direct),
        is_major: stated(award.is_major),
        opinion: stated(award.audit_report_type),
        passed_on_amount: award.passthrough_amount,
        received_through: (payers.get(award.award_reference) ?? []).map((row) => ({ name: payerName(row.passthrough_name), id: statedId(row.passthrough_id) })),
      })),
      findings: findingsOf(parts.findings),
      source_url: `${REPORT_URL}${reportId}`,
    },
    not_stated_by_source: notStated(said),
  };
}

async function defaultHttpGet(url) {
  await pause(PAUSE_MS);
  if (!process.env.FAC_API_KEY) throw new SourceFetchError('federal_audits', 'FAC_API_KEY is not set');
  try {
    return (await axios.get(url, { timeout: 90000, headers: { 'X-Api-Key': process.env.FAC_API_KEY } })).data;
  } catch (error) {
    // The whole error holds the request, key included. Only these words go on.
    throw new SourceFetchError('federal_audits', `${error?.response?.status ?? error?.code ?? 'no answer'}: ${error?.message}`);
  }
}

async function ask(table, query, httpGet) {
  const rows = await httpGet(`${API_URL}/${table}?${query}&limit=${ROW_CAP}`);
  if (!Array.isArray(rows)) throw new SourceFetchError('federal_audits', `${table}: the answer is not a list of records`);
  return rows;
}

// One table for a group of reports. An answer that reaches the cap may be cut
// short, so the group is asked again in halves.
async function askForReports(table, ids, httpGet) {
  const rows = await ask(table, `report_id=in.(${ids.join(',')})&select=${PARTS[table].join(',')}&order=${PARTS[table].slice(0, 3).join(',')}`, httpGet);
  if (rows.length < ROW_CAP) return rows;
  if (ids.length === 1) throw new SourceFetchError('federal_audits', `${table}: ${ids[0]} has more records than one answer holds`);
  const half = Math.ceil(ids.length / 2);
  return [...await askForReports(table, ids.slice(0, half), httpGet), ...await askForReports(table, ids.slice(half), httpGet)];
}

export async function fetchFederalAudits({ state, since, httpGet = defaultHttpGet }) {
  const listed = await ask('general', `auditee_state=eq.${state}&fac_accepted_date=gte.${since}&select=${REPORT_FIELDS.join(',')}&order=report_id`, httpGet);
  if (listed.length >= ROW_CAP) throw new SourceFetchError('federal_audits', `more than ${ROW_CAP} reports since ${since}`);
  // A Tribe can keep its report off the public site. Those are not stored.
  const reports = listed.filter((report) => report.is_public === true);
  const signals = [];
  for (let start = 0; start < reports.length; start += REPORTS_PER_QUESTION) {
    const group = reports.slice(start, start + REPORTS_PER_QUESTION);
    const parts = {};
    for (const table of Object.keys(PARTS)) {
      parts[table] = groupBy(await askForReports(table, group.map((report) => report.report_id), httpGet), (row) => row.report_id);
    }
    for (const report of group) {
      const own = Object.fromEntries(Object.entries(parts).map(([table, rows]) => [table, rows.get(report.report_id)]));
      // Every single audit covers at least one award; none means a short answer.
      if (!own.federal_awards) throw new SourceFetchError('federal_audits', `${report.report_id}: no awards were returned`);
      signals.push(normalizeFederalAudit(report, own));
    }
  }
  return { signals, notPublic: listed.length - reports.length };
}

// Reports Atlas holds that their owner has since taken off the public site. The
// list of all reports kept off the site is compared here and goes no further:
// only a report Atlas already holds gets a record, with its number and the day
// this was first seen. That record is then the newest copy, so the full one
// stops counting. It is sent again each day, in case the report was public for
// a while in between.
export async function reportsNoLongerPublic({ state, held, now, httpGet = defaultHttpGet }) {
  if (!held.size) return [];
  const listed = await ask('general', `auditee_state=eq.${state}&is_public=eq.false&select=report_id,is_public&order=report_id`, httpGet);
  if (listed.length >= ROW_CAP || listed.some((report) => report.is_public !== false)) {
    throw new SourceFetchError('federal_audits', 'the list of reports kept off the public site is not what was asked for');
  }
  return listed.filter((report) => held.has(report.report_id)).map(({ report_id: reportId }) => {
    const seenOn = held.get(reportId) ?? now.toISOString().slice(0, 10);
    return {
      signal_type: 'federal_audit_no_longer_public',
      timestamp: `${seenOn}T00:00:00.000Z`,
      spacetime: { jurisdiction: 'us_federal' },
      provenance: { channel: 'federal_audit_clearinghouse', source_system: 'fac_api' },
      payload: { external_id: reportId, not_public_seen_on: seenOn },
    };
  });
}

// Every report number Atlas holds, with the day it was seen to be off the
// public site, if it was.
export async function heldReports(db) {
  const held = new Map();
  for (let start = 0; ; start += HELD_PAGE) {
    const { data, error } = await db.from('signal_events')
      .select('report_id:payload->>external_id, seen_on:payload->>not_public_seen_on')
      .eq('stream_id', STREAM_ID).order('offset', { ascending: true }).range(start, start + HELD_PAGE - 1);
    if (error) throw new Error(`federal_audits_held_read_failed: ${error.message}`);
    for (const { report_id: reportId, seen_on: seenOn } of data) held.set(reportId, held.get(reportId) ?? seenOn);
    if (data.length < HELD_PAGE) return held;
  }
}

// Every day: reports accepted in the last 30 days. Once a week: all of them
// since the Clearinghouse moved to its present site in October 2023.
export async function ingestFederalAudits({ state = 'WA', coverageSince = '2023-10-01', now = new Date(), resumeStore = null, readHeld = async () => new Map(), read = fetchFederalAudits, readNoLongerPublic = reportsNoLongerPublic, post = postSignalsToAtlas, apiBaseUrl } = {}) {
  const wholeReading = !await recentWholeReading(resumeStore, STREAM_ID, { now, since: coverageSince, scope: state });
  const since = wholeReading ? coverageSince : daysAgo(now, 30);
  const { signals, notPublic } = await read({ state, since });
  if (wholeReading && !signals.length) throw new SourceFetchError('federal_audits', 'the whole list came back empty');
  const noLongerPublic = await readNoLongerPublic({ state, held: await readHeld(), now });
  // A month can pass with no new public audit.
  if (!signals.length && !noLongerPublic.length) {
    return { accepted: true, ingested_count: 0, source_count: notPublic, not_public: notPublic, accepted_since: since, nothing_new: `no public audit was accepted since ${since}` };
  }
  const receipt = await post({ sourceId: STREAM_ID, jurisdictionId: 'us_federal', moduleHint: 'public_money', signals: [...signals, ...noLongerPublic], apiBaseUrl });
  if (wholeReading && isFullyStored(receipt)) await saveWholeReading(resumeStore, STREAM_ID, { now, since, scope: state, records: signals.length });
  return { ...receipt, source_count: signals.length + notPublic, not_public: notPublic, no_longer_public: noLongerPublic.length, accepted_since: since };
}

// Scheduler entry point.
export async function runScheduledFederalAudits(args = {}) {
  const { supabase } = await import('../lib/supabaseClient.js');
  return ingestFederalAudits({ ...args, resumeStore: supabaseResumeStore(supabase), readHeld: () => heldReports(supabase) });
}
