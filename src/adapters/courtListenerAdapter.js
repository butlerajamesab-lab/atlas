import axios from 'axios';
import dotenv from 'dotenv';
import { postSignalsToAtlas, sourceUrlFrom, toIsoTimestamp } from './ingestClient.js';
import { heldSourceWindow } from './sourceWindow.js';
import { evaluateAdapterCliReceipt } from '../services/adapterReceiptAcceptance.js';

dotenv.config();

const COURTLISTENER_API_BASE_URL = process.env.COURTLISTENER_API_BASE_URL || 'https://www.courtlistener.com/api/rest/v4';
// Name history matters here: the legacy (pre-2026-05-09) adapter
// documented COURT_LISTENER_TOKEN, and the production environment
// carries the value under COURTLISTENER_API_TOKEN — a name this
// adapter did not read, so the stream ran with no Authorization
// header at all and CourtListener answered "Authentication
// credentials were not provided" (screenshot-verified 2026-10-31).
// Read the canonical name first, then the names that actually
// exist in the wild, so a misnamed variable degrades loudly in
// review instead of silently killing the stream.
const COURTLISTENER_API_KEY = process.env.COURTLISTENER_API_KEY || process.env.COURTLISTENER_API_TOKEN || process.env.COURT_LISTENER_TOKEN;

function authHeaders(token = COURTLISTENER_API_KEY) {
  return token ? { Authorization: `Token ${token}`, Accept: 'application/json' } : { Accept: 'application/json' };
}

// CourtListener answers auth failures with distinct bodies that decide
// the fix: "Authentication credentials were not provided" (no usable
// Authorization header reached it), "Invalid token." (a token arrived
// and was rejected), and "Invalid token header..." (malformed value).
// Axios's default error message discards that body, leaving only
// "Request failed with status code 401" — which hid which failure this
// was throughout the 2026-10-31 repair session. Surface it.
function courtListenerError(error, endpoint) {
  const status = error?.response?.status ?? null;
  const body = error?.response?.data;
  const detail = typeof body === 'string' ? body : body?.detail || body?.error || null;
  const wrapped = new Error(
    `courtlistener_request_failed endpoint=${endpoint}` +
    `${status ? ` status=${status}` : ''}` +
    `${detail ? ` detail=${String(detail).slice(0, 240)}` : ''}`
  );
  wrapped.cause = error;
  return wrapped;
}

function opinionSourceUrl(opinion) {
  const clusterId = opinion.cluster_id || opinion.cluster?.id;
  return sourceUrlFrom(
    opinion.absolute_url ? `https://www.courtlistener.com${opinion.absolute_url}` : null,
    opinion.cluster?.absolute_url ? `https://www.courtlistener.com${opinion.cluster.absolute_url}` : null,
    clusterId ? `https://www.courtlistener.com/opinion/${clusterId}/` : null,
    opinion.download_url,
  );
}

function jurisdictionFromOpinion(opinion, fallback = 'us_federal') {
  return (
    opinion.cluster?.docket?.court_id ||
    opinion.cluster?.docket?.court?.id ||
    opinion.court_id ||
    opinion.jurisdiction ||
    fallback
  );
}

export function normalizeCourtListenerOpinion(opinion, { jurisdiction = 'us_federal', signalType = 'new_court_opinion' } = {}) {
  const sourceUrl = opinionSourceUrl(opinion);
  const region = jurisdictionFromOpinion(opinion, jurisdiction);
  const courtName = opinion.cluster?.docket?.court?.full_name || opinion.cluster?.docket?.court || opinion.court || null;
  const title = opinion.cluster?.case_name || opinion.case_name || opinion.name || 'CourtListener opinion';

  return {
    signal_type: signalType,
    timestamp: toIsoTimestamp(opinion.date_created, opinion.cluster?.date_filed, opinion.date_filed),
    spacetime: {
      region,
      jurisdiction: region,
      court: courtName,
      date_filed: opinion.cluster?.date_filed || opinion.date_filed || null,
    },
    provenance: {
      channel: 'court_listener',
      source_system: 'court_listener',
      source_url: sourceUrl,
    },
    payload: {
      external_id: opinion.id,
      title,
      court: courtName,
      docket_number: opinion.cluster?.docket?.docket_number || opinion.docket_number || null,
      cluster_id: opinion.cluster_id || opinion.cluster?.id || null,
      source_url: sourceUrl,
      raw: opinion,
    },
  };
}

export function normalizeToCase(opinion, jurisdiction = 'us_federal') {
  return normalizeCourtListenerOpinion(opinion, { jurisdiction, signalType: 'court_activity' });
}

// CourtListener refuses REST v3 for new accounts (live log, 2026-12-22:
// "As a new user, you don't have permission to access V3 of the API. Please
// use V4 instead."). v4 pages by cursor: `next` is a full URL to follow.
export async function fetchOpinions(jurisdiction = 'us_federal', token = COURTLISTENER_API_KEY, nextUrl = null, createdSince = undefined) {
  const params = { format: 'json', order_by: '-date_created' };
  if (createdSince) params.date_created__gte = createdSince;
  if (jurisdiction && jurisdiction !== 'us_federal') params.cluster__docket__court__jurisdiction = jurisdiction;

  let response;
  try {
    response = nextUrl
      ? await axios.get(nextUrl, { headers: authHeaders(token), timeout: 20000 })
      : await axios.get(`${COURTLISTENER_API_BASE_URL}/opinions/`, { params, headers: authHeaders(token), timeout: 20000 });
  } catch (e) {
    throw courtListenerError(e, 'opinions');
  }

  if (!Array.isArray(response.data?.results) || !Object.hasOwn(response.data, 'next')) {
    throw new Error('courtlistener_unverifiable_pagination_response');
  }
  return {
    results: response.data.results,
    next: response.data.next,
  };
}

export async function fetchClusters(jurisdiction = 'us_federal', token = COURTLISTENER_API_KEY, page = 1, pageSize = 20) {
  const params = { format: 'json', page, page_size: pageSize };
  if (jurisdiction && jurisdiction !== 'us_federal') params.docket__court__jurisdiction = jurisdiction;

  let response;
  try {
    response = await axios.get(`${COURTLISTENER_API_BASE_URL}/clusters/`, {
      params,
      headers: authHeaders(token),
      timeout: 20000,
    });
  } catch (e) {
    throw courtListenerError(e, 'clusters');
  }

  return {
    results: response.data?.results || [],
    next: response.data?.next || null,
  };
}

export async function ingestCourtListenerSignals({ opinions, jurisdiction = 'us_federal', signalType = 'new_court_opinion', apiBaseUrl, token = COURTLISTENER_API_KEY, fetchPage = fetchOpinions, postSignals = postSignalsToAtlas } = {}) {
  if (opinions === undefined) return runIngestCourtListener(null, token, jurisdiction, fetchPage, postSignals, { signalType, apiBaseUrl });
  const sourceOpinions = opinions;
  const signals = sourceOpinions.map((opinion) => normalizeCourtListenerOpinion(opinion, { jurisdiction, signalType }));
  return postSignals({
    sourceId: 'court_listener',
    jurisdictionId: 'us_federal',
    moduleHint: 'judicial',
    signals,
    apiBaseUrl,
  });
}

// A run used to read the newest 20 opinions and, since more always exist,
// hold the whole window, so nothing was ever stored. Now: a dated window
// (opinions created since `createdSince`), every page followed; past the
// page cap the whole window is held rather than stored in part.
export const COURTLISTENER_LOOKBACK_DAYS = Number(process.env.COURTLISTENER_LOOKBACK_DAYS || 2);
export const COURTLISTENER_MAX_PAGES = Number(process.env.COURTLISTENER_MAX_PAGES || 150);
// CourtListener throttles this account at 5 requests a minute (live log,
// 2026-12-23: "Rate limit exceeded: 5/min"). Pause between pages so a run
// stays under it, and on a 429 wait the time the server names, once.
export const COURTLISTENER_PAGE_PAUSE_MS = Number(process.env.COURTLISTENER_PAGE_PAUSE_MS ?? 13000);

export function courtListenerRetryAfterMs(error) {
  const m = /status=429\b.*?available in (\d+) seconds/.exec(String(error?.message ?? ''));
  return m ? (Number(m[1]) + 2) * 1000 : null;
}

async function fetchPageThrottled(fetchPage, args, sleep) {
  try {
    return await fetchPage(...args);
  } catch (e) {
    const wait = courtListenerRetryAfterMs(e);
    if (wait === null) throw e;
    await sleep(wait);
    return fetchPage(...args);
  }
}

export async function runIngestCourtListener(_supabase = null, token = COURTLISTENER_API_KEY, jurisdiction = 'us_federal', fetchPage = fetchOpinions, postSignals = postSignalsToAtlas, { signalType = 'new_court_opinion', apiBaseUrl, createdSince, maxPages = COURTLISTENER_MAX_PAGES, now = new Date(), pauseMs = COURTLISTENER_PAGE_PAUSE_MS, sleep = (ms) => new Promise((r) => setTimeout(r, ms)) } = {}) {
  const since = createdSince ?? new Date(now.getTime() - COURTLISTENER_LOOKBACK_DAYS * 86400000).toISOString().slice(0, 10);
  const all = [];
  let nextUrl = null;
  for (let page = 1; ; page++) {
    const { results, next } = await fetchPageThrottled(fetchPage, [jurisdiction, token, nextUrl, since], sleep);
    if (!Array.isArray(results) || next === undefined) throw new Error('courtlistener_unverifiable_pagination_response');
    all.push(...results);
    if (next === null) break;
    if (page >= maxPages) return heldSourceWindow('court_listener', all.length);
    nextUrl = next;
    if (pauseMs > 0) await sleep(pauseMs);
  }
  // Forward the caller's options: a custom Atlas endpoint or signal type
  // must survive the live-fetch path (Codex P2 on PR #122).
  return ingestCourtListenerSignals({ opinions: all, jurisdiction, signalType, apiBaseUrl, postSignals });
}

function sampleOpinions() {
  return [
    {
      id: 'courtlistener-sample-1',
      cluster_id: 'sample-cluster-1',
      date_created: new Date().toISOString(),
      cluster: {
        id: 'sample-cluster-1',
        case_name: 'Sample v. Atlas',
        date_filed: new Date().toISOString().slice(0, 10),
        docket: { docket_number: '24-ATLAS', court_id: 'ca9', court: { full_name: 'United States Court of Appeals for the Ninth Circuit' } },
      },
      absolute_url: '/opinion/sample-cluster-1/sample-v-atlas/',
    },
  ];
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const useSample = process.argv.includes('--sample');
  const result = useSample
    ? await ingestCourtListenerSignals({ opinions: sampleOpinions() })
    : await runIngestCourtListener();
  const cli = evaluateAdapterCliReceipt(result);
  if (!cli.ok) process.exitCode = cli.exit_code;
  console.log(JSON.stringify({ ok: cli.ok, source: 'court_listener', mode: useSample ? 'sample' : 'live', result, error: cli.reason }, null, 2));
}
