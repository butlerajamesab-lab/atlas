import axios from 'axios';
import dotenv from 'dotenv';
import { asArray, postSignalsToAtlas, sourceUrlFrom, toIsoTimestamp } from './ingestClient.js';
import { heldSourceWindow } from './sourceWindow.js';
import { evaluateAdapterCliReceipt } from '../services/adapterReceiptAcceptance.js';

dotenv.config();

const OPENSTATES_API_KEY = process.env.OPENSTATES_API_KEY || process.env.OPEN_STATES_API_KEY;
const OPENSTATES_API_BASE_URL = process.env.OPENSTATES_API_BASE_URL || 'https://v3.openstates.org';

function apiHeaders(apiKey = OPENSTATES_API_KEY) {
  return apiKey ? { 'X-API-KEY': apiKey, Accept: 'application/json' } : { Accept: 'application/json' };
}

function jurisdictionFromBill(bill, fallback = 'us_states') {
  return bill.jurisdiction?.id || bill.jurisdiction?.name || bill.jurisdiction || fallback;
}

export function normalizeOpenStatesBill(bill, { jurisdiction = 'us_states' } = {}) {
  const region = jurisdictionFromBill(bill, jurisdiction);
  const sourceUrl = sourceUrlFrom(bill.openstates_url, bill.openstatesUrl, bill.sources?.[0]?.url, bill.source_url);

  return {
    signal_type: 'legislative_activity',
    timestamp: toIsoTimestamp(bill.updated_at, bill.updatedAt, bill.created_at, bill.createdAt, bill.latest_action_date, bill.latestActionDate),
    spacetime: {
      region,
      jurisdiction: region,
      session: bill.session || bill.legislative_session || null,
      chamber: bill.from_organization?.classification || bill.fromOrganization?.classification || null,
    },
    provenance: {
      channel: 'open_states',
      source_system: 'open_states',
      source_url: sourceUrl,
    },
    payload: {
      external_id: bill.id,
      identifier: bill.identifier,
      title: bill.title,
      classification: asArray(bill.classification),
      subjects: asArray(bill.subject || bill.subjects),
      latest_action_date: bill.latest_action_date || bill.latestActionDate || null,
      latest_action_description: bill.latest_action_description || bill.latestActionDescription || null,
      source_url: sourceUrl,
      raw: bill,
    },
  };
}

export function normalizeToStatute(bill, jurisdiction = 'us_states') {
  return normalizeOpenStatesBill(bill, { jurisdiction });
}

export async function fetchStatutes(jurisdiction = 'ca', apiKey = OPENSTATES_API_KEY, session = undefined, page = 1, pageSize = 20, updatedSince = undefined) {
  if (!apiKey) throw new Error('OPENSTATES_API_KEY is required for live OpenStates API fetches.');

  const params = { jurisdiction, page, per_page: pageSize, include: ['abstracts', 'versions'] };
  if (session) params.session = session;
  if (updatedSince) params.updated_since = updatedSince;

  const response = await axios.get(`${OPENSTATES_API_BASE_URL}/bills`, {
    params,
    headers: apiHeaders(apiKey),
    timeout: 20000,
  });

  const bills = response.data?.results ?? response.data?.bills;
  const pagination = response.data?.pagination;
  if (!Array.isArray(bills) || !pagination
    || !Number.isSafeInteger(pagination.max_page) || !Number.isSafeInteger(pagination.page)
    || (pagination.max_page < pagination.page && !(pagination.total_items === 0 && bills.length === 0)) || pagination.page !== page) {
    throw new Error('openstates_unverifiable_pagination_response');
  }
  return {
    results: bills, bills, pagination,
    next: page < pagination.max_page ? page + 1 : null,
  };
}

// Open States answers 20 bills a page. A run used to read page 1 and, finding
// more pages, hold the whole window (fail-closed), so nothing was stored.
// Now: read every page of the window (bills updated since `updatedSince`),
// pausing between pages for the API's rate limit; if the window has more
// pages than maxPages, hold it rather than store part of it.
export const OPENSTATES_LOOKBACK_DAYS = Number(process.env.OPENSTATES_LOOKBACK_DAYS || 3);
export const OPENSTATES_MAX_PAGES = Number(process.env.OPENSTATES_MAX_PAGES || 60);

export function openStatesUpdatedSince(now = new Date(), days = OPENSTATES_LOOKBACK_DAYS) {
  return new Date(now.getTime() - days * 86400000).toISOString().slice(0, 10);
}

export async function ingestOpenStatesSignals({ bills, jurisdiction = 'us_states', apiBaseUrl, apiKey = OPENSTATES_API_KEY, fetchPage = fetchStatutes, postSignals = postSignalsToAtlas, updatedSince, maxPages = OPENSTATES_MAX_PAGES, pauseMs = Number(process.env.OPENSTATES_PAGE_PAUSE_MS ?? 6500), sleep = (ms) => new Promise((r) => setTimeout(r, ms)) } = {}) {
  let sourceBills = bills;
  if (sourceBills === undefined) {
    sourceBills = [];
    if (!updatedSince) updatedSince = openStatesUpdatedSince();
    let page = 1;
    for (;;) {
      let res;
      try {
        res = await fetchPage(jurisdiction, apiKey, undefined, page, 20, updatedSince);
      } catch (e) {
        // One retry after a request timeout (live log, 2026-12-23: "timeout of
        // 20000ms exceeded"); any other error, or a second timeout, fails the run.
        if (!/timeout of \d+ms exceeded/.test(String(e?.message ?? ''))) throw e;
        await sleep(Math.max(pauseMs, 1000));
        res = await fetchPage(jurisdiction, apiKey, undefined, page, 20, updatedSince);
      }
      if (!Array.isArray(res?.results) || res.next === undefined) throw new Error('openstates_unverifiable_pagination_response');
      sourceBills.push(...res.results);
      if (res.next === null) break;
      if (page >= maxPages) return heldSourceWindow('open_states', sourceBills.length);
      page = res.next;
      if (pauseMs > 0) await sleep(pauseMs);
    }
  }
  if (bills === undefined && sourceBills.length === 0) {
    return { accepted: true, status: 'source_empty', ingested_count: 0, records_seen: 0, nothing_new: `Open States answered: no ${jurisdiction} bill updated since ${updatedSince}` };
  }
  const signals = sourceBills.map((bill) => normalizeOpenStatesBill(bill, { jurisdiction }));
  return postSignals({
    sourceId: 'open_states',
    jurisdictionId: 'us_states',
    moduleHint: 'legislative',
    signals,
    apiBaseUrl,
  });
}

export async function runIngestOpenStatesWA(_supabase = null, apiKey = OPENSTATES_API_KEY, fetchPage = fetchStatutes, postSignals = postSignalsToAtlas) {
  return ingestOpenStatesSignals({ jurisdiction: 'wa', apiKey, fetchPage, postSignals, updatedSince: openStatesUpdatedSince() });
}

function sampleBills() {
  return [
    {
      id: 'ocd-bill/sample-atlas-openstates-1',
      identifier: 'HB 1001',
      title: 'Sample Atlas legislative activity',
      classification: ['bill'],
      subject: ['public accountability'],
      session: '2025-2026',
      updated_at: new Date().toISOString(),
      latest_action_date: new Date().toISOString().slice(0, 10),
      latest_action_description: 'Referred to committee',
      jurisdiction: { id: 'ocd-jurisdiction/country:us/state:wa/government', name: 'Washington' },
      from_organization: { classification: 'lower', name: 'House' },
      sources: [{ url: 'https://openstates.org/sample/atlas-openstates-1' }],
    },
  ];
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const useSample = process.argv.includes('--sample');
  const result = useSample
    ? await ingestOpenStatesSignals({ bills: sampleBills(), jurisdiction: 'wa' })
    : await runIngestOpenStatesWA();
  const cli = evaluateAdapterCliReceipt(result);
  if (!cli.ok) process.exitCode = cli.exit_code;
  console.log(JSON.stringify({ ok: cli.ok, source: 'open_states', mode: useSample ? 'sample' : 'live', result, error: cli.reason }, null, 2));
}
