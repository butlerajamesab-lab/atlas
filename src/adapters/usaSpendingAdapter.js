import axios from 'axios';
import dotenv from 'dotenv';
import { postSignalsToAtlas, toIsoTimestamp, combineIngestReceipts } from './ingestClient.js';
import { fecNameMatchBasis, readFecStackNames, fecNameSlice } from './fecCampaignFinanceAdapter.js';
dotenv.config();

const USA_SPENDING_BASE = 'https://api.usaspending.gov/api/v2';

export function normalizeContract(award) {
  const recipient = award.recipient || {};
  const recipientName = recipient.recipient_name || award.recipient_name || 'Unknown';
  const amount = award.total_obligation || award.Award_Amount || 0;
  const agency = award.awarding_agency?.toptier_agency?.name || award.awarding_agency_name || '';
  const subAgency = award.awarding_agency?.subtier_agency?.name || '';
  const state = recipient.location?.state_code || award.recipient_state || '';
  const description = award.description || '';
  const awardId = award.generated_internal_id || award.award_id || award.id || '';
  const startDate = award.period_of_performance_start_date || award.start_date || '';

  // Flag large no-bid contracts and repeat winners
  const isLarge = amount > 1000000;
  const signalType = isLarge ? 'large_federal_contract' : 'federal_contract_award';

  return {
    signal_type: signalType,
    timestamp: toIsoTimestamp(startDate || award.action_date),
    spacetime: {
      region: state ? `us_state_${state}` : 'us_federal',
      jurisdiction: 'us_federal',
      agency,
    },
    provenance: {
      channel: 'usa_spending',
      source_system: 'usaspending_gov',
      source_url: `https://www.usaspending.gov/award/${awardId}`,
    },
    payload: {
      external_id: `usaspend_${awardId}`,
      award_id: awardId,
      recipient_name: recipientName,
      recipient_state: state,
      recipient_uei: recipient.recipient_uei || null,
      amount,
      awarding_agency: agency,
      awarding_sub_agency: subAgency,
      description: description.slice(0, 500),
      start_date: startDate,
      end_date: award.period_of_performance_current_end_date || null,
      award_type: award.type_description || award.award_type || null,
      naics_code: award.naics_code || null,
      naics_description: award.naics_description || null,
    },
  };
}

export async function fetchRecentContracts({ state = 'WA', minAmount = 100000, limit = 100 } = {}) {
  const body = {
    filters: {
      time_period: [
        {
          start_date: new Date(Date.now() - 90 * 86400000).toISOString().slice(0, 10),
          end_date: new Date().toISOString().slice(0, 10),
        },
      ],
      award_type_codes: ['A', 'B', 'C', 'D'], // Contracts only
      recipient_locations: state ? [{ country: 'USA', state }] : undefined,
      award_amounts: [{ lower_bound: minAmount }],
    },
    fields: [
      'Award ID', 'Recipient Name', 'Total Obligation', 'Awarding Agency',
      'Awarding Sub Agency', 'Start Date', 'End Date', 'Description',
      'recipient_state_code', 'generated_internal_id',
    ],
    limit,
    page: 1,
    sort: 'Total Obligation',
    order: 'desc',
  };

  const response = await axios.post(`${USA_SPENDING_BASE}/search/spending_by_award/`, body, {
    timeout: 30000,
    headers: { 'Content-Type': 'application/json' },
  });

  const results = response.data?.results || [];
  return results.map((award) => normalizeContract({
    ...award,
    generated_internal_id: award.generated_internal_id || award['Award ID'],
    recipient_name: award['Recipient Name'],
    total_obligation: award['Total Obligation'],
    awarding_agency_name: award['Awarding Agency'],
    description: award.Description || '',
    period_of_performance_start_date: award['Start Date'],
    recipient_state: award.recipient_state_code || state,
  }));
}

export async function ingestUsaSpendingSignals({ state = 'WA', minAmount = 100000, apiBaseUrl } = {}) {
  const signals = await fetchRecentContracts({ state, minAmount });
  if (!signals.length) {
    return { accepted: true, ingested_count: 0, note: 'No contracts returned' };
  }
  return postSignalsToAtlas({
    sourceId: 'usa_spending',
    jurisdictionId: 'us_federal',
    moduleHint: 'federal_contracts',
    signals,
    apiBaseUrl,
  });
}

// ---------------------------------------------------------------------------
// Federal awards to ownership-stack organizations (Atlas data-pulls plan,
// Dec 20 2026). Replaces the 50-row "largest recent contracts" seed as the
// scheduled pull: no amount ranking and no size label. For each organization
// name in the national ownership stack (src/reference/fecStackOrgNames.json,
// one daily slice), USAspending's recipient search is read and only
// recipients whose name equals the stack name (or differs only in
// punctuation) are kept. Every award to each kept recipient's UEI is then
// read, all award groups, FY2008 on. The award joins to Atlas by the
// recipient's UEI (an official ID); the recipient joins to a CMS owner by
// name only, labeled shared_detail_not_identity.
// ---------------------------------------------------------------------------
export const USAS_AWARDS_SOURCE_ID = 'usaspending_stack_awards';
export const USAS_AWARD_GROUPS = Object.freeze({
  contracts: ['A', 'B', 'C', 'D'],
  idvs: ['IDV_A', 'IDV_B', 'IDV_B_A', 'IDV_B_B', 'IDV_B_C', 'IDV_C', 'IDV_D', 'IDV_E'],
  grants: ['02', '03', '04', '05'],
  direct_payments: ['06', '10'],
  loans: ['07', '08'],
  other: ['09', '11'],
});
const USAS_FIELDS = ['Award ID', 'Recipient Name', 'Recipient UEI', 'recipient_id', 'Award Amount', 'Loan Value', 'Total Outlays', 'Start Date', 'End Date', 'Awarding Agency', 'Awarding Sub Agency', 'Funding Agency', 'Description', 'generated_internal_id'];
const USAS_FIRST_DAY = '2007-10-01'; // earliest date the award search accepts

async function usasPost(path, body, { httpPost, sleep, tries = 5 }) {
  let lastErr;
  for (let t = 0; t < tries; t += 1) {
    try {
      return await httpPost(`${USA_SPENDING_BASE}${path}`, body);
    } catch (err) {
      lastErr = err;
      const status = err?.response?.status;
      if (status && status < 500 && status !== 429) throw err;
      await sleep(status === 429 ? 60000 : 10000 * (t + 1));
    }
  }
  throw lastErr;
}

// An answer without its results list is not an answer of "none".
function usasResults(data) {
  if (!Array.isArray(data?.results)) throw new Error(`usaspending_unexpected_response_shape: ${String(data?.detail ?? data?.message ?? 'no results list').slice(0, 200)}`);
  return data.results;
}

const defaultHttpPost = async (url, body) => (await axios.post(url, body, { timeout: 90000, headers: { 'Content-Type': 'application/json' } })).data;
const defaultSleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Recipients whose name matches the stack name; returns { kept, read, truncated }.
export async function findUsasRecipients(name, { httpPost = defaultHttpPost, sleep = defaultSleep } = {}) {
  const data = await usasPost('/recipient/', { keyword: name, limit: 100, page: 1 }, { httpPost, sleep });
  const rows = usasResults(data);
  const kept = [];
  for (const r of rows) {
    const basis = fecNameMatchBasis(r.name, name);
    if (!basis || !r.uei) continue;
    kept.push({ uei: r.uei, recipient_id: r.id, recipient_name: r.name, recipient_level: r.recipient_level || null, basis });
  }
  return { kept, read: rows.length, truncated: Boolean(data?.page_metadata?.hasNext) };
}

export async function fetchUsasAwardsForUei(uei, { httpPost = defaultHttpPost, sleep = defaultSleep, today = new Date(), maxPages = 10, pauseMs = 500 } = {}) {
  const out = [];
  let truncated = false;
  for (const [group, codes] of Object.entries(USAS_AWARD_GROUPS)) {
    for (let page = 1; page <= maxPages; page += 1) {
      const body = {
        filters: { recipient_search_text: [uei], award_type_codes: codes, time_period: [{ start_date: USAS_FIRST_DAY, end_date: today.toISOString().slice(0, 10) }] },
        fields: USAS_FIELDS, limit: 100, page, sort: 'Award ID', order: 'asc',
      };
      const data = await usasPost('/search/spending_by_award/', body, { httpPost, sleep });
      for (const row of usasResults(data)) out.push({ group, row });
      if (pauseMs) await sleep(pauseMs);
      if (!data?.page_metadata?.hasNext) break;
      if (page === maxPages) truncated = true;
    }
  }
  return { awards: out, truncated };
}

export function usasAwardDateHold(row, { now = new Date() } = {}) {
  const d = row['Start Date'];
  if (!d) return 'source_date_missing';
  const t = Date.parse(d);
  if (Number.isNaN(t)) return 'source_date_invalid';
  if (t > now.getTime() + 366 * 86400000) return 'source_date_after_fetch';
  return null;
}

export function normalizeUsasAward(row, group) {
  const gid = row.generated_internal_id;
  const url = `https://www.usaspending.gov/award/${encodeURIComponent(gid)}`;
  const amount = row['Award Amount'] ?? row['Loan Value'] ?? null;
  return {
    signal_type: 'federal_award',
    timestamp: toIsoTimestamp(row['Start Date']),
    spacetime: { region: 'us_federal', jurisdiction: 'us_federal', agency: row['Awarding Agency'] || null },
    provenance: { channel: 'usa_spending', source_system: 'usaspending_gov_spending_by_award', source_url: url },
    payload: {
      external_id: `usas_${gid}`,
      record_id: gid,
      award_id: row['Award ID'] || null,
      award_group: group,
      recipient_name: row['Recipient Name'] || null,
      recipient_uei: row['Recipient UEI'] || null,
      recipient_id: row.recipient_id || null,
      amount,
      amount_field: row['Award Amount'] != null ? 'Award Amount' : (row['Loan Value'] != null ? 'Loan Value' : null),
      total_outlays: row['Total Outlays'] ?? null,
      start_date: row['Start Date'] || null,
      end_date: row['End Date'] || null,
      event_date: row['Start Date'] || null,
      awarding_agency: row['Awarding Agency'] || null,
      awarding_sub_agency: row['Awarding Sub Agency'] || null,
      funding_agency: row['Funding Agency'] || null,
      description: row.Description || null,
      join_note: 'joins to Atlas by recipient_uei; any tie to a CMS owner is by name only (shared_detail_not_identity)',
      source_url: url,
    },
  };
}

export async function ingestUsaSpendingStackAwards({
  names = null,
  sliceSize = 200,
  now = new Date(),
  findRecipients = findUsasRecipients,
  fetchAwards = fetchUsasAwardsForUei,
  post = (signals) => postSignalsToAtlas({ sourceId: USAS_AWARDS_SOURCE_ID, jurisdictionId: 'us_federal', moduleHint: 'federal_contracts', signals }),
  dryRun = false,
} = {}) {
  let list = names;
  let sliceStart = 0;
  if (!list) {
    const slice = fecNameSlice(readFecStackNames().names, { sliceSize, now });
    list = slice.names;
    sliceStart = slice.start;
  }
  const byGid = new Map();
  const held = [];
  const matches = [];
  const truncated = [];
  const doneUei = new Set();
  for (const name of list) {
    const rec = await findRecipients(name);
    if (rec.truncated) truncated.push({ name, step: 'recipient_search' });
    for (const r of rec.kept) {
      matches.push({ queried_name: name, ...r, label: 'shared_detail_not_identity' });
      if (doneUei.has(r.uei)) continue;
      doneUei.add(r.uei);
      const got = await fetchAwards(r.uei, { today: now });
      if (got.truncated) truncated.push({ name, uei: r.uei, step: 'awards' });
      for (const { group, row } of got.awards) {
        if (!row.generated_internal_id) { held.push({ record_id: row['Award ID'] || null, reason: 'award_id_missing' }); continue; }
        const reason = usasAwardDateHold(row, { now });
        if (reason) { held.push({ record_id: row.generated_internal_id, reason }); continue; }
        if (!byGid.has(row.generated_internal_id)) byGid.set(row.generated_internal_id, normalizeUsasAward(row, group));
      }
    }
  }
  const signals = [...byGid.values()];
  const summary = {
    slice_start: sliceStart,
    names_queried: list.length,
    recipients_matched: matches.length,
    recipient_matches: matches,
    awards: signals.length,
    truncated,
    held_count: held.length,
    held,
  };
  if (dryRun) return { ...summary, dry_run: true, record_ids: [...byGid.keys()].sort() };
  if (!signals.length) {
    const answered = list.length > 0 && !held.length && !truncated.length;
    return { ...combineIngestReceipts([]), status: 'source_empty', ...summary, ...(answered ? { nothing_new: `USAspending answered for ${list.length} organization names: no award in any of those exact names` } : {}) };
  }
  const result = await post(signals);
  return { ...combineIngestReceipts([result]), ...summary };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  // node src/adapters/usaSpendingAdapter.js --stack [--names-file f.json] [--dry-run]
  const argv = process.argv.slice(2);
  if (argv.includes('--stack')) {
    const i = argv.indexOf('--names-file');
    const names = i >= 0 ? JSON.parse((await import('node:fs')).readFileSync(argv[i + 1], 'utf8')) : null;
    const result = await ingestUsaSpendingStackAwards({ names, dryRun: argv.includes('--dry-run') });
    console.log(JSON.stringify({ ok: true, source: USAS_AWARDS_SOURCE_ID, ...result }, null, 2));
  } else {
    const state = argv[0] || 'WA';
    console.log(`Fetching USAspending contracts for ${state}...`);
    const result = await ingestUsaSpendingSignals({ state });
    console.log(JSON.stringify({ ok: true, source: 'usa_spending', state, result }, null, 2));
  }
}
