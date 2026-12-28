import axios from 'axios';
import crypto from 'crypto';
import { readFileSync } from 'node:fs';
import dotenv from 'dotenv';
import { stated, statedNumber, notStated } from './notStated.js';
import { supabaseResumeStore } from './courtListenerAdapter.js';
import { isFullyStored, postSignalsToAtlas, toIsoTimestamp, combineIngestReceipts } from './ingestClient.js';
dotenv.config();

const FEC_API_BASE = 'https://api.open.fec.gov/v1';
const FEC_API_KEY = process.env.FEC_API_KEY || 'DEMO_KEY';

function fecParams(extra = {}) {
  return { api_key: FEC_API_KEY, per_page: 100, ...extra };
}

export function normalizeCommittee(committee) {
  const name = stated(committee.name);
  const id = committee.committee_id || committee.id;
  const type = stated(committee.committee_type_full, committee.committee_type);
  const designation = committee.designation_full || committee.designation || '';
  const party = committee.party_full || committee.party || '';
  const state = committee.state || '';
  const totalReceipts = statedNumber(committee.total_receipts, committee.receipts);
  const totalDisbursements = statedNumber(committee.total_disbursements, committee.disbursements);

  // These source classifications can justify disclosure review, but do not by
  // themselves establish hidden funding, unlawful conduct, or "dark money."
  const typeText = String(type ?? '').toLowerCase();
  const disclosureReviewReasons = [
    typeText.includes('super pac') ? 'source_classifies_super_pac' : null,
    designation.toLowerCase().includes('unauthorized') ? 'source_classifies_unauthorized' : null,
    typeText.includes('independent') && !party ? 'independent_committee_without_declared_party' : null,
  ].filter(Boolean);
  const exactCommitteeId = id ? `fec:committee:${id}` : null;

  return {
    signal_type: 'campaign_finance_committee',
    timestamp: toIsoTimestamp(committee.last_file_date || committee.first_file_date),
    spacetime: {
      region: state ? `us_state_${state}` : 'us_federal',
      jurisdiction: 'us_federal',
      state: state || null,
    },
    provenance: {
      channel: 'fec',
      source_system: 'federal_election_commission',
      source_url: `https://www.fec.gov/data/committee/${id}/`,
    },
    payload: {
      external_id: `fec_${id}`,
      committee_id: id,
      committee_name: name,
      committee_type: type,
      designation,
      party,
      state,
      total_receipts: totalReceipts,
      total_disbursements: totalDisbursements,
      requires_disclosure_review: disclosureReviewReasons.length > 0,
      disclosure_review_reasons: disclosureReviewReasons,
      first_file_date: committee.first_file_date || null,
      last_file_date: committee.last_file_date || null,
      treasurer_name: committee.treasurer_name || null,
      candidate_ids: committee.candidate_ids || [],
      integrity_observation: exactCommitteeId ? {
        kind: 'entity_registration',
        canonical_entity_id: exactCommitteeId,
        entity_name: name,
        status: stated(committee.committee_status, committee.status),
        formed_at: committee.first_file_date || null,
        exact_identifiers: { fec_committee_id: [String(id)] },
        interest_tags: [type, designation, party].filter(Boolean),
        jurisdiction_id: 'us_federal',
      } : null,
    },
    not_stated_by_source: notStated({
      committee_name: name, committee_type: type, total_receipts: totalReceipts, total_disbursements: totalDisbursements,
    }),
  };
}

export function normalizeDisbursement(disbursement) {
  const recipientName = stated(disbursement.recipient_name);
  const amount = statedNumber(disbursement.disbursement_amount);
  const committeeId = disbursement.committee_id || '';
  const committeeName = disbursement.committee?.name || disbursement.committee_name || '';
  const purpose = disbursement.disbursement_description || disbursement.purpose || '';
  const state = disbursement.recipient_state || '';
  const recipientCommitteeId = disbursement.recipient_committee_id
    || disbursement.recipient?.committee_id
    || null;
  const transactionId = disbursement.sub_id || disbursement.transaction_id || crypto
    .createHash('sha256')
    .update(JSON.stringify({
      committee_id: committeeId,
      recipient_committee_id: recipientCommitteeId,
      recipient_name: recipientName,
      amount,
      date: disbursement.disbursement_date || null,
      purpose,
    }))
    .digest('hex');
  const fromEntityId = committeeId ? `fec:committee:${committeeId}` : null;
  const toEntityId = recipientCommitteeId ? `fec:committee:${recipientCommitteeId}` : null;

  return {
    signal_type: 'campaign_disbursement',
    timestamp: toIsoTimestamp(disbursement.disbursement_date),
    spacetime: {
      region: state ? `us_state_${state}` : 'us_federal',
      jurisdiction: 'us_federal',
    },
    provenance: {
      channel: 'fec',
      source_system: 'federal_election_commission',
      source_url: `https://www.fec.gov/data/committee/${committeeId}/`,
    },
    payload: {
      external_id: `fec_disb_${transactionId}`,
      committee_id: committeeId,
      committee_name: committeeName,
      recipient_name: recipientName,
      recipient_state: state,
      amount,
      purpose,
      disbursement_date: disbursement.disbursement_date || null,
      category: disbursement.disbursement_type_description || null,
      recipient_committee_id: recipientCommitteeId,
      integrity_identity_gaps: [
        !fromEntityId ? 'missing_exact_payer_committee_id' : null,
        !toEntityId ? 'missing_exact_recipient_committee_id' : null,
      ].filter(Boolean),
      integrity_observation: fromEntityId && toEntityId && Number(amount) > 0 && disbursement.disbursement_date ? {
        kind: 'financial_transfer',
        transfer_id: `fec_disb_${transactionId}`,
        from_entity_id: fromEntityId,
        to_entity_id: toEntityId,
        from_entity_name: committeeName || committeeId,
        to_entity_name: recipientName,
        amount: Number(amount),
        occurred_at: disbursement.disbursement_date,
        purpose_tags: [purpose, disbursement.disbursement_type_description].filter(Boolean),
        jurisdiction_id: 'us_federal',
      } : null,
    },
  };
}

export async function fetchSuperPacs(state = null, cycle = 2024) {
  const params = fecParams({
    committee_type: ['O', 'U'], // Super PACs (independent expenditure only)
    cycle,
    // The /committees/ endpoint rejects sort=-total_receipts with HTTP 422
    // ("Cannot sort on value ... choose one of: ... receipts"). Its
    // 'receipts' sort is itself only allowed when a name keyword 'q' is
    // given, so largest-first ordering is not available for a full pull.
    // Most recently filed first is a valid ordering for this endpoint.
    sort: '-last_file_date',
  });
  if (state) params.state = state;

  const response = await axios.get(`${FEC_API_BASE}/committees/`, { params, timeout: 30000 });
  return (response.data?.results || []).map(normalizeCommittee);
}

export async function fetchLargeDisbursements(minAmount = 100000, cycle = 2024) {
  const params = fecParams({
    min_amount: minAmount,
    two_year_transaction_period: cycle,
    sort: '-disbursement_date',
  });

  const response = await axios.get(`${FEC_API_BASE}/schedules/schedule_b/`, { params, timeout: 30000 });
  return (response.data?.results || []).map(normalizeDisbursement);
}

export async function ingestFecSignals({ state = 'WA', cycle = 2024, minDisbursement = 50000, apiBaseUrl } = {}) {
  const [committees, disbursements] = await Promise.all([
    fetchSuperPacs(state, cycle),
    fetchLargeDisbursements(minDisbursement, cycle),
  ]);

  const signals = [...committees, ...disbursements];
  if (!signals.length) {
    return { accepted: true, ingested_count: 0, note: 'No FEC data returned' };
  }

  return postSignalsToAtlas({
    sourceId: 'fec_campaign_finance',
    jurisdictionId: 'us_federal',
    moduleHint: 'campaign_finance',
    signals,
    apiBaseUrl,
  });
}

// ---------------------------------------------------------------------------
// FEC Schedule A receipts by organization name (Atlas data pulls, round 1).
// The query list is every organization CMS lists in the national ownership
// stack (src/reference/fecStackOrgNames.json, built by
// scripts/build-fec-name-list.mjs from a pinned stack run). FEC's
// contributor_name search is full-text, so each returned row is kept only
// when its contributor name equals the queried name (exact, or apart from
// punctuation), and never when FEC marks the contributor as an individual.
// The record keeps what the filing says. Which CMS owner a receipt might
// belong to is NOT in the record: that tie is a name match, labeled
// shared_detail_not_identity, and lives in the money name-match tables.

export const FEC_RECEIPTS_SOURCE_ID = 'fec_schedule_a_receipts';
export const FEC_RECEIPT_CYCLES = Object.freeze([2022, 2024, 2026]);
const FEC_MAX_PAGES_PER_NAME = 20;
// The FEC takes at most 10 names in one request, 60 requests a minute and
// 1,000 an hour. A run stays under all three.
const FEC_NAMES_PER_REQUEST = 10;
const FEC_REQUESTS_PER_RUN = 900;
const FEC_PAUSE_MS = 1100;
const FEC_TRIES = 2;
const FEC_DAYS_BETWEEN_READINGS = 7;

export const fecNameExact = (s) => String(s || '').toUpperCase().split(/\s+/).filter(Boolean).join(' ');
export const fecNameNoPunct = (s) => String(s || '').toUpperCase().replace(/[^A-Z0-9 ]/g, ' ').split(/\s+/).filter(Boolean).join(' ');

// 'exact_name', 'same_name_apart_from_punctuation', or null.
export function fecNameMatchBasis(contributorName, queriedName) {
  if (!contributorName || !queriedName) return null;
  if (fecNameExact(contributorName) === fecNameExact(queriedName)) return 'exact_name';
  if (fecNameNoPunct(contributorName) === fecNameNoPunct(queriedName)) return 'same_name_apart_from_punctuation';
  return null;
}

export function fecReceiptDateHold(row) {
  const used = row?.contribution_receipt_date || '';
  if (!used) return 'source_date_missing';
  const eventMs = new Date(used).getTime();
  if (Number.isNaN(eventMs)) return 'source_date_invalid';
  const loadMs = row?.load_date ? new Date(row.load_date).getTime() : NaN;
  if (Number.isFinite(loadMs) && eventMs > loadMs) return 'source_date_after_load';
  return null;
}

export function normalizeFecReceipt(row) {
  const committee = row.committee || {};
  const committeeId = row.committee_id || committee.committee_id || '';
  const committeeName = committee.name || row.committee_name || '';
  const state = row.contributor_state || '';
  return {
    signal_type: 'fec_schedule_a_receipt',
    timestamp: toIsoTimestamp(row.contribution_receipt_date),
    spacetime: {
      region: state ? `us_state_${state}` : 'us_federal',
      jurisdiction: 'us_federal',
      state: state || null,
    },
    provenance: {
      channel: 'fec',
      source_system: 'federal_election_commission',
      source_url: row.pdf_url || `https://www.fec.gov/data/receipts/?committee_id=${committeeId}`,
    },
    payload: {
      external_id: `fec_sa_${row.sub_id}`,
      record_id: String(row.sub_id),
      record_url: row.pdf_url || null,
      event_date: row.contribution_receipt_date ? String(row.contribution_receipt_date).slice(0, 10) : null,
      amount: Number.isFinite(Number(row.contribution_receipt_amount)) ? Number(row.contribution_receipt_amount) : null,
      recipient: `${committeeName} (${committeeId})`,
      committee_id: committeeId,
      committee_name: committeeName,
      contributor_name: row.contributor_name || null,
      contributor_city: row.contributor_city || null,
      contributor_state: state,
      contributor_zip: row.contributor_zip || null,
      entity_type: row.entity_type || null,
      fec_line: row.line_number || null,
      fec_line_label: row.line_number_label || null,
      receipt_type: row.receipt_type || null,
      receipt_type_desc: row.receipt_type_desc || null,
      // The filer's own words for the receipt, e.g. INTEREST INCOME: a bank
      // paying interest on a campaign's account isn't giving to the campaign.
      filer_label: stated(row.receipt_type_full),
      memo_text: stated(row.memo_text),
      amendment_indicator: stated(row.amendment_indicator),
      filing_form: stated(row.filing_form),
      memo_code: row.memo_code || null,
      report: [row.report_type, row.report_year].filter(Boolean).join(' ') || null,
      image_number: row.image_number || null,
      file_number: row.file_number ?? null,
      two_year_transaction_period: row.two_year_transaction_period ?? null,
      fec_load_date: row.load_date || null,
    },
  };
}

// Keep a returned row only for an organization whose filed name equals the
// query. Returns { kept: [{row, basis}], dropped_individual, dropped_other_name }.
export function filterFecRowsForName(rows, queriedName) {
  const kept = [];
  let droppedIndividual = 0;
  let droppedOtherName = 0;
  for (const row of rows || []) {
    if (row?.entity_type === 'IND') { droppedIndividual += 1; continue; }
    const basis = fecNameMatchBasis(row?.contributor_name, queriedName);
    if (!basis) { droppedOtherName += 1; continue; }
    kept.push({ row, basis });
  }
  return { kept, dropped_individual: droppedIndividual, dropped_other_name: droppedOtherName };
}

export function readFecStackNames() {
  return JSON.parse(readFileSync(new URL('../reference/fecStackOrgNames.json', import.meta.url), 'utf8'));
}

// Used by the federal awards pull, which takes one slice of the list a day, in list order, so the
// whole list is covered every ceil(N / sliceSize) days. Day 0 is 1970-01-01 UTC.
export function fecNameSlice(names, { sliceSize = 1000, now = new Date() } = {}) {
  if (!names.length) return { start: 0, names: [] };
  const slices = Math.ceil(names.length / sliceSize);
  const day = Math.floor(now.getTime() / 86400000);
  const start = (day % slices) * sliceSize;
  return { start, names: names.slice(start, start + sliceSize) };
}

async function fecGetWithRetry(url, params, { httpGet, sleep, tries = 6 }) {
  let lastErr;
  for (let t = 0; t < tries; t += 1) {
    try {
      return await httpGet(url, params);
    } catch (err) {
      lastErr = err;
      const status = err?.response?.status;
      // Asking again while refused for asking too fast only extends the refusal.
      if (status && status < 500) throw err;
      if (t < tries - 1) await sleep(15000);
    }
  }
  throw lastErr;
}

// All Schedule A rows FEC returns for the names in one request (one name, or a
// list of up to 10), following last_indexes, up to maxPages.
// Returns { rows, count, pages, truncated }.
export async function fetchFecReceiptsForName(name, {
  cycles = FEC_RECEIPT_CYCLES,
  maxPages = FEC_MAX_PAGES_PER_NAME,
  httpGet = async (url, params) => (await axios.get(url, { params, timeout: 90000, paramsSerializer: { indexes: null } })).data,
  sleep = (ms) => new Promise((r) => setTimeout(r, ms)),
  pauseMs = FEC_PAUSE_MS,
  tries = 6,
} = {}) {
  const base = fecParams({ contributor_name: name, sort: '-contribution_receipt_date', two_year_transaction_period: [...cycles] });
  const rows = [];
  let count = null;
  let last = null;
  let pages = 0;
  while (pages < maxPages) {
    const params = { ...base, ...(last || {}) };
    const data = await fecGetWithRetry(`${FEC_API_BASE}/schedules/schedule_a/`, params, { httpGet, sleep, tries });
    pages += 1;
    if (!Array.isArray(data?.results)) throw new Error(`fec_unexpected_response_shape: ${String(data?.error?.message ?? data?.message ?? 'no results list').slice(0, 200)}`);
    if (count === null) count = data?.pagination?.count ?? null;
    const results = data.results;
    rows.push(...results);
    last = data?.pagination?.last_indexes || null;
    if (!results.length || !last || (count !== null && rows.length >= count)) {
      return { rows, count, pages, truncated: false };
    }
    if (pauseMs) await sleep(pauseMs);
  }
  return { rows, count, pages, truncated: true };
}

class RequestLimitReached extends Error {
  constructor() { super('this run used all the requests it may make'); }
}

// Reads the whole name list, ten names to a request, and starts again a week
// after the last reading began. Each request's receipts are stored before the
// next request, and the next name is saved, so a run that ends early loses
// nothing and the next run continues there.
export async function ingestFecOrgReceipts({
  names = null,
  now = new Date(),
  cycles = FEC_RECEIPT_CYCLES,
  requestsPerRun = FEC_REQUESTS_PER_RUN,
  pauseMs = FEC_PAUSE_MS,
  fetchForName = fetchFecReceiptsForName,
  post = (signals) => postSignalsToAtlas({ sourceId: FEC_RECEIPTS_SOURCE_ID, jurisdictionId: 'us_federal', moduleHint: 'campaign_finance', signals }),
  resumeStore = null,
  sleep = (ms) => new Promise((r) => setTimeout(r, ms)),
  dryRun = false,
} = {}) {
  const ref = names ? null : readFecStackNames();
  const list = names ?? ref.names;
  const position = resumeStore ? await resumeStore.load(FEC_RECEIPTS_SOURCE_ID) : null;
  const finished = position?.last_stopped_by === 'window_complete';
  const nextReading = finished ? new Date(new Date(position.window_started_at).getTime() + FEC_DAYS_BETWEEN_READINGS * 86400000) : null;
  if (nextReading && now < nextReading) {
    return { ...combineIngestReceipts([]), status: 'source_empty', nothing_new: `the FEC was asked for all ${list.length} organization names in the reading that began ${String(position.window_started_at).slice(0, 10)}; the next begins ${nextReading.toISOString().slice(0, 10)}` };
  }
  const continuing = Boolean(position && !finished && position.scope);
  const readingStarted = continuing ? position.window_started_at : now.toISOString();
  const found = continuing ? list.findIndex((name) => name >= position.scope) : 0;
  const start = found < 0 ? list.length : found;
  const earlier = continuing ? position : { pages_read: 0, records_read: 0 };

  const seen = new Set();
  const held = [];
  const queries = [];
  const unanswered = [];
  const receipts = [];
  let requests = 0;
  let stoppedEarly = null;
  let next = start;

  const save = async () => {
    if (!resumeStore || dryRun) return;
    const complete = next >= list.length;
    await resumeStore.save(FEC_RECEIPTS_SOURCE_ID, {
      window_since: String(readingStarted).slice(0, 10),
      window_started_at: readingStarted,
      next_url: null,
      scope: complete ? null : list[next],
      hour_started_at: now.toISOString(),
      requests_this_hour: requests,
      pages_read: earlier.pages_read + requests,
      records_read: earlier.records_read + seen.size,
      stopped_by: complete ? 'window_complete' : 'hourly_budget',
    });
  };

  // One group of names. A group with more pages than one name may have is asked
  // again in halves, so a common name can't cut off the others. A group that
  // would pass the run's request limit is left whole for the next run.
  // The same goes for a group the FEC can't answer: a search that takes it too
  // long, or a name it finds too short.
  const read = async (group, periods = cycles) => {
    const left = requestsPerRun - requests;
    const maxPages = Math.min(FEC_MAX_PAGES_PER_NAME, left);
    if (maxPages < 1) throw new RequestLimitReached();
    let got;
    try {
      got = await fetchForName(group, { cycles: periods, pauseMs, maxPages, tries: FEC_TRIES });
    } catch (err) {
      const status = err?.response?.status;
      const tooShort = status === 422;
      if (!tooShort && status && status < 500) throw err;
      requests += tooShort ? 1 : FEC_TRIES;
      if (pauseMs) await sleep(pauseMs);
      if (group.length > 1) return readHalves(group);
      if (!tooShort && periods.length > 1) {
        const parts = [];
        for (const period of periods) parts.push(...await read(group, [period]));
        return parts;
      }
      return [{ group, unanswered: tooShort ? 'too_short' : `no answer: ${err.message}` }];
    }
    requests += got.pages;
    if (got.truncated && maxPages < FEC_MAX_PAGES_PER_NAME) throw new RequestLimitReached();
    if (pauseMs) await sleep(pauseMs);
    return got.truncated && group.length > 1 ? readHalves(group) : [{ group, got }];
  };
  const readHalves = async (group) => {
    const half = Math.ceil(group.length / 2);
    return [...await read(group.slice(0, half)), ...await read(group.slice(half))];
  };

  while (next < list.length && requests < requestsPerRun) {
    const group = list.slice(next, next + FEC_NAMES_PER_REQUEST);
    const signals = [];
    let answers;
    try {
      answers = await read(group);
      // Nothing answered at all means the FEC is down, not that names are hard.
      const down = answers.every((answer) => answer.unanswered) && answers.find((answer) => answer.unanswered !== 'too_short');
      if (down) throw new Error(`fec_not_answering: ${down.unanswered}`);
    } catch (err) {
      // What was read is stored; the rest waits for the next run.
      const refused = err?.response?.status === 429;
      if (!(refused || err instanceof RequestLimitReached) || next === start) throw err;
      stoppedEarly = refused ? 'the FEC refused a request for asking too fast' : err.message;
      break;
    }
    for (const { group: asked, got, unanswered: reason } of answers) {
      if (reason) { unanswered.push({ name: asked[0], reason }); continue; }
      for (const name of asked) {
        const f = filterFecRowsForName(got.rows, name);
        for (const { row } of f.kept) {
          const id = String(row.sub_id);
          if (seen.has(id)) continue;
          seen.add(id);
          const reason = fecReceiptDateHold(row);
          if (reason) held.push({ record_id: id, reason, contribution_receipt_date: row.contribution_receipt_date ?? null, load_date: row.load_date ?? null });
          else signals.push(normalizeFecReceipt(row));
        }
        queries.push({
          name,
          truncated: got.truncated,
          kept_exact: f.kept.filter((k) => k.basis === 'exact_name').length,
          kept_punctuation_only: f.kept.filter((k) => k.basis === 'same_name_apart_from_punctuation').length,
        });
      }
    }
    if (signals.length && !dryRun) {
      const receipt = await post(signals);
      receipts.push(receipt);
      // The place isn't saved, so the next run sends this group again.
      if (!isFullyStored(receipt)) break;
    }
    next += group.length;
    await save();
  }

  const summary = {
    list_source: ref?.source ?? null,
    names_total: list.length,
    slice_start: start,
    names_queried: queries.length,
    next_name: list[next] ?? null,
    requests,
    stopped_early: stoppedEarly,
    names_truncated: queries.filter((q) => q.truncated).map((q) => q.name),
    receipts: seen.size - held.length,
    names_unanswered: unanswered,
    held_count: held.length,
    held,
  };
  if (dryRun) return { ...summary, dry_run: true, record_ids: [...seen].sort(), queries };
  if (!receipts.length) {
    const answered = !held.length && !summary.names_truncated.length && unanswered.every(({ reason }) => reason === 'too_short');
    return { ...combineIngestReceipts([]), status: 'source_empty', ...summary, ...(answered ? { nothing_new: `the FEC answered for ${queries.length} organization names: no receipt in any of those exact names` } : {}) };
  }
  return { ...combineIngestReceipts(receipts), ...summary };
}

// Scheduler entry point.
export async function runScheduledFecOrgReceipts(args = {}) {
  const { supabase } = await import('../lib/supabaseClient.js');
  return ingestFecOrgReceipts({ ...args, resumeStore: supabaseResumeStore(supabase) });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  // node src/adapters/fecCampaignFinanceAdapter.js [--names-file f.json] [--dry-run]
  const argv = process.argv.slice(2);
  const dryRun = argv.includes('--dry-run');
  const i = argv.indexOf('--names-file');
  const names = i >= 0 ? JSON.parse(readFileSync(argv[i + 1], 'utf8')) : null;
  // The whole list continues from the saved place, like the scheduled run.
  const result = names || dryRun ? await ingestFecOrgReceipts({ names, dryRun }) : await runScheduledFecOrgReceipts();
  const { queries, ...rest } = result;
  console.log(JSON.stringify({ ok: true, source: FEC_RECEIPTS_SOURCE_ID, ...rest, queries_with_matches: (queries || []).filter((q) => q.kept_exact + q.kept_punctuation_only > 0) }, null, 2));
}
