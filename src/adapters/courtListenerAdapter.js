import axios from 'axios';
import dotenv from 'dotenv';
import { stated, notStated } from './notStated.js';
import { postSignalsToAtlas, sourceUrlFrom, toIsoTimestamp } from './ingestClient.js';
import { heldSourceWindow } from './sourceWindow.js';
import { evaluateAdapterCliReceipt } from '../services/adapterReceiptAcceptance.js';
import { withoutRequest } from './sourceFetchError.js';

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
  wrapped.cause = withoutRequest(error);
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
  // The opinions list gives the cluster as a link, not as a record, so the
  // case name, court, docket number and decision date are usually absent.
  const title = stated(opinion.cluster?.case_name, opinion.case_name, opinion.name);
  const docketNumber = stated(opinion.cluster?.docket?.docket_number, opinion.docket_number);
  const decisionDate = stated(opinion.cluster?.date_filed, opinion.date_filed);

  return {
    signal_type: signalType,
    timestamp: toIsoTimestamp(opinion.date_created, opinion.cluster?.date_filed, opinion.date_filed),
    spacetime: {
      region,
      jurisdiction: region,
      court: courtName,
      date_filed: decisionDate,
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
      docket_number: docketNumber,
      // The record's time is this date, not the day the court decided.
      date_added_to_courtlistener: opinion.date_created || null,
      cluster_id: opinion.cluster_id || opinion.cluster?.id || null,
      source_url: sourceUrl,
      raw: opinion,
    },
    not_stated_by_source: notStated({ title, court: courtName, docket_number: docketNumber, date_filed: decisionDate }),
  };
}

export function normalizeToCase(opinion, jurisdiction = 'us_federal') {
  return normalizeCourtListenerOpinion(opinion, { jurisdiction, signalType: 'court_activity' });
}

// CourtListener refuses REST v3 for new accounts (live log, 2026-12-22:
// "As a new user, you don't have permission to access V3 of the API. Please
// use V4 instead."). v4 pages by cursor: `next` is a full URL to follow.
export async function fetchOpinions(jurisdiction = 'us_federal', token = COURTLISTENER_API_KEY, nextUrl = null, createdSince = undefined, scopeParams = null) {
  const params = { format: 'json', order_by: '-date_created', ...(scopeParams || {}) };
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
    if (wait === null || wait > COURTLISTENER_MAX_RETRY_WAIT_MS) throw e;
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
  // Every page's shape was checked above, so this is the source's answer.
  if (all.length === 0) {
    return { accepted: true, status: 'source_empty', ingested_count: 0, records_seen: 0, nothing_new: `CourtListener answered: no opinion added since ${since} in the courts read` };
  }
  // Forward the caller's options: a custom Atlas endpoint or signal type
  // must survive the live-fetch path (Codex P2 on PR #122).
  return ingestCourtListenerSignals({ opinions: all, jurisdiction, signalType, apiBaseUrl, postSignals });
}

// ---------------------------------------------------------------------------
// Resumable runs (2026-12-23). The account is also capped at 50 requests an
// hour (live log 06:38 UTC: "Rate limit exceeded: 50/hour"), and two days of
// opinions from every court takes more pages than that, so a whole-window run
// was always held and stored nothing. A resumable run reads at most
// COURTLISTENER_PAGES_PER_HOUR pages in any rolling hour, stores what it read,
// and saves where it stopped (the provider's own `next` cursor URL) so the
// next run continues from there. When a window ends (`next` is null) the next
// window starts from the day the finished one started, so nothing between
// windows is skipped; repeats are absorbed by fingerprint idempotence.
// Decided by the coordinator 2026-12-23 06:59 UTC (Alexander's card withdrawn,
// reversible): keep every court, resume instead of narrowing or pausing.
// To reverse: point the scheduler back at runIngestCourtListener.
// The account is also capped at 125 requests a day (live log 2026-12-23
// 09:11 UTC: "Rate limit exceeded: 125/day").
// Once a day (2026-12-24): one run may read 40 pages, 800 opinions, inside
// both caps. The most these courts added on one day, Dec 21 to 24, was 196.
// Past 40 pages the run keeps what it read and its bookmark; the next day's
// run finishes that window first, then reads the new one.
export const COURTLISTENER_PAGES_PER_HOUR = Number(process.env.COURTLISTENER_PAGES_PER_HOUR || 40);

// Courts read (Alexander's card, 2026-12-23 09:49 UTC: "Courts we use, within
// the day"): federal appellate courts, which in CourtListener include the
// Supreme Court (jurisdiction F), then Washington's Supreme Court and Court of
// Appeals, then the two federal district courts in Washington. Each window
// reads every scope in this order; a window is complete only when the last
// scope has no more pages. `region` labels opinions whose court is not
// nested in the v4 response.
export const COURTLISTENER_SCOPES = [
  { key: 'federal_appellate', params: { cluster__docket__court__jurisdiction: 'F' }, region: 'us_federal' },
  { key: 'wash', params: { cluster__docket__court: 'wash' }, region: 'wash' },
  { key: 'washctapp', params: { cluster__docket__court: 'washctapp' }, region: 'washctapp' },
  { key: 'wawd', params: { cluster__docket__court: 'wawd' }, region: 'wawd' },
  { key: 'waed', params: { cluster__docket__court: 'waed' }, region: 'waed' },
];
// Pages per batch (2026-12-23). A run of 40 pages kept everything in memory
// until the end, so nothing was stored or logged for many minutes and a
// restart lost the whole run. Each batch now stores what it read and saves
// its position before the next batch starts.
export const COURTLISTENER_PAGES_PER_BATCH = Number(process.env.COURTLISTENER_PAGES_PER_BATCH || 10);
const HOUR_MS = 3600000;

// CourtListener reads a bare date as midnight in its own time zone, Pacific:
// asked for 2026-12-24, it left out four opinions added at 06:07 UTC that day.
// So the day a window starts from is the Pacific one. The hour before it is
// included too, for an opinion still being saved when that window was read.
const PACIFIC_DAY = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Los_Angeles', year: 'numeric', month: '2-digit', day: '2-digit' });
export function courtListenerDayFor(startedAt) {
  return PACIFIC_DAY.format(new Date(Date.parse(startedAt) - HOUR_MS));
}
// Noon Pacific or 1 PM: a stored start time that reads back as the same day.
const startOfWindowFrom = (day) => `${day}T20:00:00.000Z`;

export function courtListenerIsRejectedCursor(error) {
  return /status=(400|404)\b/.test(String(error?.message ?? ''));
}

export function courtListenerIsHourlyCap(error) {
  return /status=429\b.*\/hour/.test(String(error?.message ?? ''));
}

// Longest wait a run will sleep on a 429 (2026-12-23). The 08:10 and 08:48
// runs read their position, then logged nothing at all: a 429 whose wait is
// longer than the per-minute limit (not the hourly one) was slept on in
// silence. A longer wait now ends the run like the hourly cap, and logs why.
export const COURTLISTENER_MAX_RETRY_WAIT_MS = Number(process.env.COURTLISTENER_MAX_RETRY_WAIT_MS || 90000);

export function courtListenerIsLongCap(error) {
  const wait = courtListenerRetryAfterMs(error);
  return wait !== null && wait > COURTLISTENER_MAX_RETRY_WAIT_MS;
}

// resumeStore: { load(streamId) -> row|null, save(streamId, row) }.
// row = { window_since, window_started_at, next_url, scope, hour_started_at, requests_this_hour, pages_read, records_read }
export async function runResumableCourtListener({
  token = COURTLISTENER_API_KEY, jurisdiction = 'us_federal', fetchPage = fetchOpinions, postSignals = postSignalsToAtlas,
  signalType = 'new_court_opinion', apiBaseUrl, resumeStore, now = new Date(), pagesPerHour = COURTLISTENER_PAGES_PER_HOUR,
  pauseMs = COURTLISTENER_PAGE_PAUSE_MS, sleep = (ms) => new Promise((r) => setTimeout(r, ms)), streamId = 'court_listener',
  pagesPerBatch = Infinity, scopes = COURTLISTENER_SCOPES,
} = {}) {
  if (!resumeStore) throw new Error('courtlistener_resume_store_required');
  const prior = await resumeStore.load(streamId);
  const nowIso = now.toISOString();
  const inHour = prior?.hour_started_at && (now.getTime() - Date.parse(prior.hour_started_at)) < HOUR_MS;
  const hourStartedAt = inHour ? prior.hour_started_at : nowIso;
  let used = inHour ? Number(prior.requests_this_hour || 0) : 0;
  const hourBudget = Math.max(0, pagesPerHour - used);
  const budget = Math.min(hourBudget, pagesPerBatch);
  if (budget === 0) {
    return heldSourceWindow('court_listener', 0, 'hourly_request_budget_spent');
  }
  const priorStop = prior ? (prior.stopped_by ?? prior.last_stopped_by ?? null) : null;
  const priorScopeIndex = prior?.scope ? scopes.findIndex((x) => x.key === prior.scope) : 0;
  // A window is still open when a cursor is saved, or when a later scope is
  // next and the window has not been marked complete.
  let continuing = Boolean(prior?.next_url) ||
    Boolean(prior && priorStop !== 'window_complete' && priorScopeIndex > 0);
  let scopeIndex = continuing && priorScopeIndex >= 0 ? priorScopeIndex : 0;
  if (prior?.next_url && priorScopeIndex < 0) throw new Error(`courtlistener_unknown_saved_scope:${prior.scope}`);
  let cursorRejected = null;
  const windowSince = continuing
    ? prior.window_since
    : (prior?.window_started_at
      ? courtListenerDayFor(prior.window_started_at)
      : new Date(now.getTime() - COURTLISTENER_LOOKBACK_DAYS * 86400000).toISOString().slice(0, 10));
  const windowStartedAt = continuing ? prior.window_started_at : nowIso;
  let nextUrl = continuing ? prior.next_url : null;
  const byScope = new Map(); // region -> opinions read in this run
  let pages = 0;
  let stoppedBy = null;
  while (pages + (cursorRejected ? 1 : 0) < budget) {
    let page;
    try {
      page = await fetchPage(jurisdiction, token, nextUrl, windowSince, scopes[scopeIndex].params);
    } catch (e) {
      const wait = courtListenerRetryAfterMs(e);
      if (continuing && pages === 0 && !cursorRejected && courtListenerIsRejectedCursor(e)) {
        // The saved bookmark was refused. Restart this window from its own
        // start date (window_since is kept) and record that it happened.
        // Opinions read again are absorbed by fingerprint idempotence.
        cursorRejected = { rejected_url: nextUrl, error: String(e.message).slice(0, 240), restarted_from: windowSince };
        console.warn(`[courtlistener] saved cursor rejected; restarting window from ${windowSince}: ${cursorRejected.error}`);
        used += 1;
        nextUrl = null;
        continuing = false;
        continue;
      }
      if (courtListenerIsHourlyCap(e) || courtListenerIsLongCap(e) || wait === null) {
        if (courtListenerIsHourlyCap(e) || courtListenerIsLongCap(e)) {
          console.warn(`[courtlistener] stopped by the provider's limit: ${String(e.message).slice(0, 240)}`);
          stoppedBy = 'hourly_cap'; used = pagesPerHour; break;
        }
        throw e;
      }
      console.log(`[courtlistener] per-minute limit; waiting ${Math.round(wait / 1000)}s`);
      await sleep(wait);
      try {
        page = await fetchPage(jurisdiction, token, nextUrl, windowSince, scopes[scopeIndex].params);
      } catch (retryError) {
        if (!courtListenerIsHourlyCap(retryError) && !courtListenerIsLongCap(retryError)) throw retryError;
        console.warn(`[courtlistener] stopped by the provider's limit: ${String(retryError.message).slice(0, 240)}`);
        stoppedBy = 'hourly_cap'; used = pagesPerHour; break;
      }
    }
    pages += 1; used += 1;
    const { results, next } = page;
    if (!Array.isArray(results) || next === undefined) throw new Error('courtlistener_unverifiable_pagination_response');
    const region = scopes[scopeIndex].region;
    if (!byScope.has(region)) byScope.set(region, []);
    byScope.get(region).push(...results);
    nextUrl = next;
    console.log(`[courtlistener] page ${pages} of at most ${budget} read: scope=${scopes[scopeIndex].key} records=${results.length} more=${next ? 'yes' : 'no'} since=${windowSince}`);
    if (next === null) {
      if (scopeIndex === scopes.length - 1) { stoppedBy = 'window_complete'; break; }
      scopeIndex += 1; // same window, next court scope, from its first page
    }
    if (pages < budget && pauseMs > 0) await sleep(pauseMs);
  }
  if (!stoppedBy) stoppedBy = pages >= hourBudget ? 'hourly_budget' : 'batch_full';
  // Position to keep when nothing may move forward: the requests spent this
  // hour are still counted, but the window and cursor stay where they were.
  // An unstarted window keeps its intended lower bound (window_started_at is
  // set to it), so a run throttled on its first request skips no days.
  const keepPosition = () => ({
    window_since: prior ? prior.window_since : windowSince,
    // After a refused cursor, or for an unstarted window, the next run must
    // begin at this window's lower bound, so the start is set to it.
    window_started_at: prior && !cursorRejected ? prior.window_started_at : startOfWindowFrom(windowSince),
    next_url: prior && !cursorRejected ? (prior.next_url ?? null) : null,
    scope: prior && !cursorRejected ? (prior.scope ?? scopes[0].key) : scopes[cursorRejected && priorScopeIndex >= 0 ? priorScopeIndex : 0].key,
    hour_started_at: hourStartedAt,
    requests_this_hour: used,
    pages_read: prior ? Number(prior.pages_read || 0) : 0,
    records_read: prior ? Number(prior.records_read || 0) : 0,
    // Nothing moved forward, so the window is not complete even if this run
    // reached its end: label it so the next run reopens the saved scope.
    stopped_by: stoppedBy === 'window_complete' ? 'not_stored' : stoppedBy,
  });
  if (pages === 0) {
    const row = keepPosition();
    await resumeStore.save(streamId, row);
    return { ...heldSourceWindow('court_listener', 0, 'hourly_request_budget_spent'), resume_position: row };
  }
  const advanced = {
    window_since: windowSince,
    window_started_at: windowStartedAt,
    next_url: stoppedBy === 'window_complete' ? null : nextUrl,
    scope: stoppedBy === 'window_complete' ? scopes[0].key : scopes[scopeIndex].key,
    hour_started_at: hourStartedAt,
    requests_this_hour: used,
    pages_read: (continuing ? Number(prior.pages_read || 0) : 0) + pages,
    records_read: (continuing ? Number(prior.records_read || 0) : 0) + [...byScope.values()].reduce((n, a) => n + a.length, 0),
    stopped_by: stoppedBy,
  };
  // Store what was read before saving the position. The cursor moves only on
  // a complete receipt; a partial or failed write leaves it where it was.
  let result;
  try {
    const parts = [];
    for (const [region, opinions] of byScope) {
      if (opinions.length) parts.push(await ingestCourtListenerSignals({ opinions, jurisdiction: region, signalType, apiBaseUrl, postSignals }));
    }
    result = parts.length === 0
      // Every page's shape was checked above, so this is the source's answer.
      ? { accepted: true, status: 'source_empty', ingested_count: 0, records_seen: 0, nothing_new: `${pages} page(s) answered; no opinion added since ${windowSince} in the courts read` }
      : parts.length === 1 ? parts[0] : combineReceipts(parts);
  } catch (e) {
    await resumeStore.save(streamId, keepPosition());
    throw e;
  }
  const row = evaluateAdapterCliReceipt(result).ok ? advanced : keepPosition();
  await resumeStore.save(streamId, row);
  return { ...result, resume_position: row, ...(cursorRejected ? { cursor_rejected_restart: cursorRejected } : {}) };
}

// Several ingest receipts (one per court scope) as one: complete only if
// every part is complete; counts summed; the first incomplete part's state kept.
function combineReceipts(parts) {
  const bad = parts.find((r) => !evaluateAdapterCliReceipt(r).ok);
  const sum = (k) => parts.reduce((n, r) => n + Number(r[k] ?? 0), 0);
  return {
    ...(bad || parts[parts.length - 1]),
    ingested_count: sum('ingested_count'),
    replayed_count: sum('replayed_count'),
    records_seen: sum('records_seen'),
    parts: parts.length,
  };
}

// Live store: one row per stream in public.atlas_adapter_resume_position.
export function supabaseResumeStore(db) {
  return {
    async load(streamId) {
      const { data, error } = await db.from('atlas_adapter_resume_position').select('*').eq('stream_id', streamId).maybeSingle();
      if (error) throw new Error(`courtlistener_resume_load_failed: ${error.message}`);
      return data;
    },
    async save(streamId, row) {
      const { stopped_by, ...cols } = row;
      const { error } = await db.from('atlas_adapter_resume_position')
        .upsert({ stream_id: streamId, ...cols, last_stopped_by: stopped_by, updated_at: new Date().toISOString() }, { onConflict: 'stream_id' });
      if (error) throw new Error(`courtlistener_resume_save_failed: ${error.message}`);
    },
  };
}

// Scheduler entry point.
export async function runScheduledCourtListener(args = {}) {
  const { supabase } = await import('../lib/supabaseClient.js');
  return runCourtListenerInBatches({ ...args, resumeStore: supabaseResumeStore(supabase) });
}

// One scheduled run = batches of `pagesPerBatch` pages until the run's page
// budget is spent or everything added up to now is read: a window left open
// by an earlier run is finished first, then a new one is read. Every batch
// stores and saves its position before the next starts, so a restart loses at
// most one batch.
// Returns the batches' combined counts; a held first batch is returned as is.
export async function runCourtListenerInBatches({ pagesPerBatch = COURTLISTENER_PAGES_PER_BATCH, now, ...args } = {}) {
  const pagesPerHour = args.pagesPerHour ?? COURTLISTENER_PAGES_PER_HOUR;
  const maxBatches = Math.ceil(pagesPerHour / Math.max(1, pagesPerBatch)) + 2;
  const runStartedAt = (now ?? new Date()).getTime();
  // The setting on the server can override the default and can't be read from
  // outside, so each run prints the limit it is using.
  console.log(`[courtlistener] run started: at most ${pagesPerHour} pages this run, ${pagesPerBatch} pages a batch`);
  const done = [];
  const pauseMs = args.pauseMs ?? COURTLISTENER_PAGE_PAUSE_MS;
  const sleep = args.sleep ?? ((ms) => new Promise((r) => setTimeout(r, ms)));
  for (let i = 0; i < maxBatches; i += 1) {
    if (i > 0 && pauseMs > 0) await sleep(pauseMs); // keep the 5-a-minute pace across batches
    const result = await runResumableCourtListener({ ...args, pagesPerBatch, now: now ?? new Date() });
    if (!evaluateAdapterCliReceipt(result).ok) {
      // Only a hold for a spent hourly budget is a normal stop after stored
      // batches. Any other incomplete receipt (partial write, failed records)
      // is returned as it is, so the run is not recorded as complete.
      const budgetSpent = result.status === 'held' && result.source_hold?.reason === 'hourly_request_budget_spent';
      if (done.length === 0 || !budgetSpent) {
        return done.length === 0 ? result : { ...result, batches_stored_before: done.length };
      }
      break;
    }
    done.push(result);
    console.log(`[courtlistener] batch ${done.length} stored: ingested=${result.ingested_count ?? 0} stopped_by=${result.resume_position?.stopped_by}`);
    const { stopped_by: stoppedBy, window_started_at: windowStartedAt } = result.resume_position ?? {};
    const finishedOlderWindow = stoppedBy === 'window_complete' && Date.parse(windowStartedAt) < runStartedAt;
    if (stoppedBy !== 'batch_full' && !finishedOlderWindow) break;
  }
  const last = done[done.length - 1];
  const sum = (k) => done.reduce((n, r) => n + Number(r[k] ?? 0), 0);
  return {
    ...last,
    ingested_count: sum('ingested_count'),
    replayed_count: sum('replayed_count'),
    source_count: sum('source_count'),
    records_seen: sum('records_seen'),
    batches: done.map((r) => ({ ingested_count: r.ingested_count ?? 0, replayed_count: r.replayed_count ?? 0, stopped_by: r.resume_position?.stopped_by })),
  };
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
