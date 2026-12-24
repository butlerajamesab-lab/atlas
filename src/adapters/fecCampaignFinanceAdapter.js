import axios from 'axios';
import crypto from 'crypto';
import { readFileSync } from 'node:fs';
import dotenv from 'dotenv';
import { stated, statedNumber, notStated } from './notStated.js';
import { postSignalsToAtlas, toIsoTimestamp, combineIngestReceipts } from './ingestClient.js';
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

// The scheduled run takes one slice of the list a day, in list order, so the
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
      if (status && status < 500 && status !== 429) throw err;
      await sleep(status === 429 ? 60000 : 15000);
    }
  }
  throw lastErr;
}

// All Schedule A rows FEC returns for one contributor_name query, following
// last_indexes, up to maxPages. Returns { rows, count, pages, truncated }.
export async function fetchFecReceiptsForName(name, {
  cycles = FEC_RECEIPT_CYCLES,
  maxPages = FEC_MAX_PAGES_PER_NAME,
  httpGet = async (url, params) => (await axios.get(url, { params, timeout: 90000, paramsSerializer: { indexes: null } })).data,
  sleep = (ms) => new Promise((r) => setTimeout(r, ms)),
  pauseMs = 1000,
} = {}) {
  const base = fecParams({ contributor_name: name, sort: '-contribution_receipt_date', two_year_transaction_period: [...cycles] });
  const rows = [];
  let count = null;
  let last = null;
  let pages = 0;
  while (pages < maxPages) {
    const params = { ...base, ...(last || {}) };
    const data = await fecGetWithRetry(`${FEC_API_BASE}/schedules/schedule_a/`, params, { httpGet, sleep });
    pages += 1;
    if (count === null) count = data?.pagination?.count ?? null;
    if (!Array.isArray(data?.results)) throw new Error(`fec_unexpected_response_shape: ${String(data?.error?.message ?? data?.message ?? 'no results list').slice(0, 200)}`);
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

export async function ingestFecOrgReceipts({
  names = null,
  sliceSize = 1000,
  now = new Date(),
  cycles = FEC_RECEIPT_CYCLES,
  fetchForName = fetchFecReceiptsForName,
  post = (signals) => postSignalsToAtlas({ sourceId: FEC_RECEIPTS_SOURCE_ID, jurisdictionId: 'us_federal', moduleHint: 'campaign_finance', signals }),
  dryRun = false,
} = {}) {
  let list = names;
  let sliceStart = 0;
  let listSource = null;
  if (!list) {
    const ref = readFecStackNames();
    listSource = ref.source;
    const slice = fecNameSlice(ref.names, { sliceSize, now });
    list = slice.names;
    sliceStart = slice.start;
  }
  const bySubId = new Map();
  const held = [];
  const queries = [];
  for (const name of list) {
    const got = await fetchForName(name, { cycles });
    const f = filterFecRowsForName(got.rows, name);
    for (const { row } of f.kept) {
      const reason = fecReceiptDateHold(row);
      if (reason) { held.push({ record_id: String(row.sub_id), reason, contribution_receipt_date: row.contribution_receipt_date ?? null, load_date: row.load_date ?? null }); continue; }
      if (!bySubId.has(String(row.sub_id))) bySubId.set(String(row.sub_id), row);
    }
    queries.push({
      name,
      fec_result_count: got.count,
      rows_read: got.rows.length,
      pages: got.pages,
      truncated: got.truncated,
      kept_exact: f.kept.filter((k) => k.basis === 'exact_name').length,
      kept_punctuation_only: f.kept.filter((k) => k.basis === 'same_name_apart_from_punctuation').length,
      dropped_individual: f.dropped_individual,
      dropped_other_name: f.dropped_other_name,
    });
  }
  const signals = [...bySubId.values()].map(normalizeFecReceipt);
  const summary = {
    list_source: listSource,
    slice_start: sliceStart,
    names_queried: queries.length,
    names_truncated: queries.filter((q) => q.truncated).map((q) => q.name),
    receipts: signals.length,
    held_count: held.length,
    held,
  };
  if (dryRun) return { ...summary, dry_run: true, record_ids: [...bySubId.keys()].sort(), queries };
  if (!signals.length) {
    const answered = queries.length > 0 && !held.length && !summary.names_truncated.length;
    return { ...combineIngestReceipts([]), status: 'source_empty', ...summary, ...(answered ? { nothing_new: `the FEC answered for ${queries.length} organization names: no receipt in any of those exact names` } : {}) };
  }
  const result = await post(signals);
  return { ...combineIngestReceipts([result]), ...summary };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  // node src/adapters/fecCampaignFinanceAdapter.js [--names-file f.json] [--dry-run]
  const argv = process.argv.slice(2);
  const dryRun = argv.includes('--dry-run');
  const i = argv.indexOf('--names-file');
  const names = i >= 0 ? JSON.parse(readFileSync(argv[i + 1], 'utf8')) : null;
  const result = await ingestFecOrgReceipts({ names, dryRun });
  const { queries, ...rest } = result;
  console.log(JSON.stringify({ ok: true, source: FEC_RECEIPTS_SOURCE_ID, ...rest, queries_with_matches: (queries || []).filter((q) => q.kept_exact + q.kept_punctuation_only > 0) }, null, 2));
}
