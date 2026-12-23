import assert from 'node:assert/strict';
import test from 'node:test';
import { runIngestCourtListener, ingestCourtListenerSignals } from '../src/adapters/courtListenerAdapter.js';
import { runIngestOpenStatesWA, ingestOpenStatesSignals } from '../src/adapters/openStatesAdapter.js';
import { assertCompleteAdapterReceipt } from '../src/services/adapterReceiptAcceptance.js';

// The fixture shapes are grounded in the November 1 Atlas read-only inventory of
// archived upstream raw JSON. Values here are fabricated for isolation; they do
// not certify a byte-exact upstream response or consume source API credits.
const courtOpinion = {
  id: 10203, cluster_id: 20304,
  date_created: '2026-10-28T12:30:00Z', absolute_url: '/opinion/20304/example-v-example/',
  cluster: { case_name: 'Example v. Example', docket: { docket_number: '25-test', court_id: 'ca9' } },
};
const openBill = {
  id: 'ocd-bill/example-1', identifier: 'SB 1111', title: 'Example bill',
  updated_at: '2026-10-29T00:00:00Z', latest_action_date: '2026-10-28',
  session: '2025-2026', jurisdiction: { id: 'ocd-jurisdiction/country:us/state:wa/government' },
  openstates_url: 'https://openstates.org/wa/bills/2025-2026/SB1111/',
};

test('CourtListener follows every cursor page of the dated window, then stores once', async () => {
  const calls = []; let emitted;
  const second = { ...courtOpinion, id: 10204 };
  const result = await runIngestCourtListener(null, 'fixture-token', 'us_federal',
    async (_j, _t, nextUrl, since) => { calls.push([nextUrl, since]);
      return nextUrl ? {results:[second], next:null} : {results:[courtOpinion], next:'https://www.courtlistener.com/api/rest/v4/opinions/?cursor=more'}; },
    async (input) => { emitted = input; return {accepted:true,status:'completed',ingested_count:2,records_failed:0}; },
    { now: new Date('2026-12-22T12:00:00Z'), pauseMs: 0 });
  assert.deepEqual(calls, [[null,'2026-12-20'],['https://www.courtlistener.com/api/rest/v4/opinions/?cursor=more','2026-12-20']]);
  assert.equal(emitted.signals.length, 2);
  assert.equal(result.status, 'completed');
});

test('CourtListener holds the whole window past the page cap without posting', async () => {
  let writes = 0;
  const result = await runIngestCourtListener(null, 'fixture-token', 'us_federal',
    async () => ({results: [courtOpinion], next: 'https://www.courtlistener.com/api/rest/v4/opinions/?cursor=more'}),
    async () => { writes++; throw new Error('unexpected Atlas write'); },
    { maxPages: 3, pauseMs: 0 });
  assert.equal(writes, 0);
  assert.equal(result.accepted, false);
  assert.equal(result.source_hold.reason, 'source_window_incomplete');
  assert.throws(() => assertCompleteAdapterReceipt(result), /atlas_adapter_missing_receipt/);
});

test('CourtListener preserves dated opinion fields when provider declares end of window', async () => {
  let emitted;
  const result = await runIngestCourtListener(null, 'fixture-token', 'us_federal',
    async () => ({results: [courtOpinion], next: null}),
    async (input) => { emitted = input; return {accepted:true,status:'completed',ingested_count:1,records_failed:0}; });
  assert.equal(result.status, 'completed');
  assert.equal(emitted.sourceId, 'court_listener');
  assert.equal(emitted.signals[0].payload.external_id, 10203);
  assert.equal(emitted.signals[0].timestamp, '2026-10-28T12:30:00.000Z');
  assert.equal(emitted.signals[0].provenance.source_url, 'https://www.courtlistener.com/opinion/20304/example-v-example/');
});

test('CourtListener live-fetch path preserves caller signal type and Atlas endpoint', async () => {
  // Codex P2 on PR #122: when opinions are omitted, the delegation used
  // to drop apiBaseUrl and signalType, silently reverting both to
  // defaults after the pagination check.
  let emitted;
  const result = await ingestCourtListenerSignals({
    jurisdiction: 'us_federal', signalType: 'custom_opinion_type', apiBaseUrl: 'https://atlas.example.test',
    token: 'fixture-token',
    fetchPage: async () => ({ results: [courtOpinion], next: null }),
    postSignals: async (input) => { emitted = input; return { accepted: true, status: 'completed', ingested_count: 1, records_failed: 0 }; },
  });
  assert.equal(result.status, 'completed');
  assert.equal(emitted.apiBaseUrl, 'https://atlas.example.test');
  assert.equal(emitted.signals[0].signal_type, 'custom_opinion_type');
});

test('OpenStates reads every page of the window before storing (no partial window)', async () => {
  process.env.OPENSTATES_PAGE_PAUSE_MS = '0';
  const pages = [];
  let emitted;
  const second = { ...openBill, id: 'ocd-bill/example-2' };
  const result = await runIngestOpenStatesWA(null, 'fixture-key',
    async (_j, _k, _s, page, _n, since) => { pages.push([page, since]);
      return page === 1 ? {results:[openBill],next:2,pagination:{page:1,max_page:2}}
                        : {results:[second],next:null,pagination:{page:2,max_page:2}}; },
    async (input) => { emitted = input; return {accepted:true,status:'completed',ingested_count:2,records_failed:0}; });
  assert.deepEqual(pages.map((p) => p[0]), [1, 2]);
  assert.match(pages[0][1], /^\d{4}-\d{2}-\d{2}$/);
  assert.equal(emitted.signals.length, 2);
  assert.equal(result.status, 'completed');
});

test('OpenStates holds the whole window when it runs past the page cap', async () => {
  process.env.OPENSTATES_PAGE_PAUSE_MS = '0';
  let writes = 0;
  const result = await ingestOpenStatesSignals({ jurisdiction: 'wa', apiKey: 'fixture-key', maxPages: 2,
    fetchPage: async (_j, _k, _s, page) => ({results:[openBill],next:page+1,pagination:{page,max_page:9}}),
    postSignals: async () => { writes++; throw new Error('unexpected Atlas write'); } });
  assert.equal(writes, 0);
  assert.equal(result.source_hold.reason, 'source_window_incomplete');
  assert.throws(() => assertCompleteAdapterReceipt(result), /atlas_adapter_missing_receipt/);
});

test('OpenStates preserves source bill identity and date on complete response', async () => {
  let emitted;
  const result = await runIngestOpenStatesWA(null, 'fixture-key',
    async () => ({results:[openBill], next:null, pagination:{page:1,max_page:1}}),
    async input => {emitted=input;return {accepted:true,status:'completed',ingested_count:1,records_failed:0};});
  assert.equal(result.status,'completed');
  assert.equal(emitted.sourceId,'open_states');
  assert.equal(emitted.signals[0].payload.external_id,'ocd-bill/example-1');
  assert.equal(emitted.signals[0].timestamp,'2026-10-29T00:00:00.000Z');
  assert.equal(emitted.signals[0].provenance.source_url,openBill.openstates_url);
});

test('CourtListener pauses between pages and waits out a 429 once, then fails a second 429', async () => {
  const slept = []; let n = 0; let emitted;
  const throttled = new Error('courtlistener_request_failed endpoint=opinions status=429 detail=Request was throttled. Rate limit exceeded: 5/min. Expected available in 55 seconds.');
  const result = await runIngestCourtListener(null, 'fixture-token', 'us_federal',
    async (_j, _t, nextUrl) => { n++; if (n === 2) throw throttled;
      return nextUrl ? {results:[{ ...courtOpinion, id: 10205 }], next:null} : {results:[courtOpinion], next:'https://www.courtlistener.com/api/rest/v4/opinions/?cursor=more'}; },
    async (input) => { emitted = input; return {accepted:true,status:'completed',ingested_count:2,records_failed:0}; },
    { pauseMs: 13000, sleep: async (ms) => { slept.push(ms); } });
  assert.deepEqual(slept, [13000, 57000]);
  assert.equal(emitted.signals.length, 2);
  assert.equal(result.status, 'completed');
  await assert.rejects(runIngestCourtListener(null, 'fixture-token', 'us_federal',
    async () => { throw throttled; }, async () => { throw new Error('unexpected Atlas write'); },
    { pauseMs: 0, sleep: async () => {} }), /status=429/);
});

test('OpenStates retries one request timeout, and fails on a second', async () => {
  let n = 0; let emitted;
  const timeout = new Error('timeout of 20000ms exceeded');
  const result = await ingestOpenStatesSignals({ jurisdiction: 'wa', apiKey: 'fixture-key', updatedSince: '2026-12-20', pauseMs: 0, sleep: async () => {},
    fetchPage: async () => { n++; if (n === 1) throw timeout; return {results:[openBill], next:null}; },
    postSignals: async (input) => { emitted = input; return {accepted:true,status:'completed',ingested_count:1,records_failed:0}; } });
  assert.equal(n, 2);
  assert.equal(emitted.signals.length, 1);
  assert.equal(result.status, 'completed');
  await assert.rejects(ingestOpenStatesSignals({ jurisdiction: 'wa', apiKey: 'fixture-key', updatedSince: '2026-12-20', pauseMs: 0, sleep: async () => {},
    fetchPage: async () => { throw timeout; }, postSignals: async () => { throw new Error('unexpected Atlas write'); } }), /timeout of 20000ms/);
});

// Resumable runs (2026-12-23): 50 requests an hour cap.
import { runResumableCourtListener } from '../src/adapters/courtListenerAdapter.js';

// Single-scope runs for the window and cursor tests; scopes have their own tests.
const ONE = [{ key: 'all', params: {}, region: 'us_federal' }];

function memoryStore(initial = null) {
  let row = initial;
  return { saved: [], async load() { return row; }, async save(_id, r) { row = r; this.saved.push(r); }, get row() { return row; } };
}
const page = (id, next) => ({ results: [{ ...courtOpinion, id }], next });
const more = (n) => `https://www.courtlistener.com/api/rest/v4/opinions/?cursor=c${n}`;

test('Resumable CourtListener reads at most the hourly budget, stores it, and saves the cursor', async () => {
  const store = memoryStore();
  const calls = []; let posted = null;
  const result = await runResumableCourtListener({ scopes: ONE,
    token: 'fixture-token', resumeStore: store, pagesPerHour: 3, pauseMs: 0, now: new Date('2026-12-23T07:00:00Z'),
    fetchPage: async (_j, _t, nextUrl, since) => { calls.push([nextUrl, since]); return page(calls.length, more(calls.length)); },
    postSignals: async (p) => { posted = p; return { accepted: true, status: 'completed', ingested_count: p.signals.length }; },
  });
  assert.equal(calls.length, 3);
  assert.deepEqual(calls[0], [null, '2026-12-21']);
  assert.equal(posted.signals.length, 3);
  assert.equal(store.row.next_url, more(3));
  assert.equal(store.row.requests_this_hour, 3);
  assert.equal(store.row.window_since, '2026-12-21');
  assert.equal(result.resume_position.stopped_by, 'hourly_budget');
});

test('Resumable CourtListener continues from the saved cursor and holds when the hour is spent', async () => {
  const store = memoryStore({ window_since: '2026-12-21', window_started_at: '2026-12-23T07:00:00.000Z', next_url: more(3),
    hour_started_at: '2026-12-23T07:00:00.000Z', requests_this_hour: 3, pages_read: 3, records_read: 3 });
  let fetched = 0;
  const held = await runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 3, pauseMs: 0, now: new Date('2026-12-23T07:30:00Z'),
    fetchPage: async () => { fetched++; return page(9, null); }, postSignals: async () => { throw new Error('must not post'); } });
  assert.equal(fetched, 0);
  assert.equal(held.accepted, false);
  const calls = [];
  const done = await runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 3, pauseMs: 0, now: new Date('2026-12-23T08:01:00Z'),
    fetchPage: async (_j, _t, nextUrl, since) => { calls.push([nextUrl, since]); return page(4, null); },
    postSignals: async (p) => ({ accepted: true, status: 'completed', ingested_count: p.signals.length }) });
  assert.deepEqual(calls, [[more(3), '2026-12-21']]);
  assert.equal(store.row.next_url, null);
  assert.equal(store.row.pages_read, 4);
  assert.equal(done.resume_position.stopped_by, 'window_complete');
});

test('Resumable CourtListener starts the next window from the day the finished one started', async () => {
  const store = memoryStore({ window_since: '2026-12-21', window_started_at: '2026-12-23T07:00:00.000Z', next_url: null,
    hour_started_at: '2026-12-23T07:00:00.000Z', requests_this_hour: 1, pages_read: 4, records_read: 4 });
  const calls = [];
  const result = await runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 3, pauseMs: 0, now: new Date('2026-12-23T09:00:00Z'),
    fetchPage: async (_j, _t, nextUrl, since) => { calls.push([nextUrl, since]); return { results: [], next: null }; },
    postSignals: async () => { throw new Error('must not post'); } });
  assert.deepEqual(calls, [[null, '2026-12-23']]);
  assert.equal(result.accepted, true);
  assert.equal(result.status, 'source_empty');
  assert.equal(store.row.window_started_at, '2026-12-23T09:00:00.000Z');
});

test('Resumable CourtListener stops cleanly on the hourly cap and keeps what it read', async () => {
  const store = memoryStore();
  let n = 0; let posted = 0;
  const cap = new Error('courtlistener_request_failed endpoint=opinions status=429 detail=Request was throttled. Rate limit exceeded: 50/hour. Expected available in 1 second.');
  const result = await runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 40, pauseMs: 0, now: new Date('2026-12-23T07:00:00Z'),
    fetchPage: async () => { n++; if (n === 3) throw cap; return page(n, more(n)); },
    postSignals: async (p) => { posted = p.signals.length; return { accepted: true, status: 'completed', ingested_count: posted }; } });
  assert.equal(posted, 2);
  assert.equal(store.row.next_url, more(2));
  assert.equal(store.row.requests_this_hour, 40);
  assert.equal(result.resume_position.stopped_by, 'hourly_cap');
});

test('Resumable CourtListener does not move the cursor when storing fails, but counts the requests', async () => {
  const store = memoryStore();
  await assert.rejects(runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 2, pauseMs: 0, now: new Date('2026-12-23T07:00:00Z'),
    fetchPage: async () => page(1, more(1)), postSignals: async () => { throw new Error('atlas down'); } }), /atlas down/);
  assert.equal(store.row.next_url, null);
  assert.equal(store.row.window_since, '2026-12-21');
  assert.equal(store.row.window_started_at, '2026-12-21T00:00:00.000Z');
  assert.equal(store.row.requests_this_hour, 2);
});

test('Resumable CourtListener keeps an unread window when its first request hits the hourly cap', async () => {
  const store = memoryStore();
  const cap = new Error('courtlistener_request_failed endpoint=opinions status=429 detail=Rate limit exceeded: 50/hour.');
  const held = await runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 40, pauseMs: 0, now: new Date('2026-12-23T07:00:00Z'),
    fetchPage: async () => { throw cap; }, postSignals: async () => { throw new Error('must not post'); } });
  assert.equal(held.accepted, false);
  assert.equal(store.row.next_url, null);
  assert.equal(store.row.window_started_at, '2026-12-21T00:00:00.000Z');
  const calls = [];
  await runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 40, pauseMs: 0, now: new Date('2026-12-23T08:05:00Z'),
    fetchPage: async (_j, _t, nextUrl, since) => { calls.push([nextUrl, since]); return { results: [], next: null }; },
    postSignals: async () => { throw new Error('must not post'); } });
  assert.deepEqual(calls, [[null, '2026-12-21']]);
});

test('Resumable CourtListener keeps the cursor on a partial receipt', async () => {
  const store = memoryStore({ window_since: '2026-12-21', window_started_at: '2026-12-23T07:00:00.000Z', next_url: more(3),
    hour_started_at: '2026-12-23T06:00:00.000Z', requests_this_hour: 40, pages_read: 3, records_read: 3 });
  const result = await runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 2, pauseMs: 0, now: new Date('2026-12-23T07:30:00Z'),
    fetchPage: async (_j, _t, nextUrl) => page(7, nextUrl === more(3) ? more(4) : more(5)),
    postSignals: async () => ({ accepted: true, status: 'partial', ingested_count: 1, records_failed: 1 }) });
  assert.equal(result.status, 'partial');
  assert.equal(store.row.next_url, more(3));
  assert.equal(store.row.pages_read, 3);
  assert.equal(store.row.requests_this_hour, 2);
});

test('Resumable CourtListener keeps what it read when a minute-limit retry hits the hourly cap', async () => {
  const store = memoryStore();
  const minute = new Error('courtlistener_request_failed endpoint=opinions status=429 detail=Request was throttled. Expected available in 2 seconds.');
  const hour = new Error('courtlistener_request_failed endpoint=opinions status=429 detail=Rate limit exceeded: 50/hour.');
  let n = 0; let posted = 0;
  const result = await runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 40, pauseMs: 0, sleep: async () => {}, now: new Date('2026-12-23T07:00:00Z'),
    fetchPage: async () => { n++; if (n === 1) return page(1, more(1)); if (n === 2) throw minute; throw hour; },
    postSignals: async (p) => { posted = p.signals.length; return { accepted: true, status: 'completed', ingested_count: posted }; } });
  assert.equal(posted, 1);
  assert.equal(store.row.next_url, more(1));
  assert.equal(store.row.requests_this_hour, 40);
  assert.equal(result.resume_position.stopped_by, 'hourly_cap');
});

test('Resumable CourtListener restarts the window from its own start date when the saved cursor is rejected', async () => {
  const store = memoryStore({ window_since: '2026-12-21', window_started_at: '2026-12-23T07:00:00.000Z', next_url: more(9),
    hour_started_at: '2026-12-23T07:00:00.000Z', requests_this_hour: 40, pages_read: 9, records_read: 9 });
  const bad = new Error('courtlistener_request_failed endpoint=opinions status=404 detail=Invalid cursor');
  const calls = [];
  const result = await runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 3, pauseMs: 0, now: new Date('2026-12-23T08:05:00Z'),
    fetchPage: async (_j, _t, nextUrl, since) => { calls.push([nextUrl, since]); if (nextUrl === more(9)) throw bad; return page(calls.length, calls.length < 3 ? more(20 + calls.length) : null); },
    postSignals: async (p) => ({ accepted: true, status: 'completed', ingested_count: p.signals.length }) });
  assert.deepEqual(calls[0], [more(9), '2026-12-21']);
  assert.deepEqual(calls[1], [null, '2026-12-21']);
  assert.equal(calls.length, 3);
  assert.equal(result.cursor_rejected_restart.restarted_from, '2026-12-21');
  assert.equal(result.cursor_rejected_restart.rejected_url, more(9));
  assert.equal(store.row.window_since, '2026-12-21');
  assert.equal(store.row.next_url, null);
  assert.equal(store.row.last_stopped_by ?? store.row.stopped_by, 'window_complete');
  assert.equal(store.row.pages_read, 2);
  assert.equal(store.row.requests_this_hour, 3);
});

test('Resumable CourtListener does not keep a rejected cursor when storing fails after the restart', async () => {
  const store = memoryStore({ window_since: '2026-12-21', window_started_at: '2026-12-23T07:00:00.000Z', next_url: more(9),
    hour_started_at: '2026-12-23T07:00:00.000Z', requests_this_hour: 40, pages_read: 9, records_read: 9 });
  const bad = new Error('courtlistener_request_failed endpoint=opinions status=404 detail=Invalid cursor');
  await assert.rejects(runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 3, pauseMs: 0, now: new Date('2026-12-23T08:05:00Z'),
    fetchPage: async (_j, _t, nextUrl) => { if (nextUrl === more(9)) throw bad; return page(1, null); },
    postSignals: async () => { throw new Error('atlas down'); } }), /atlas down/);
  assert.equal(store.row.next_url, null);
  assert.equal(store.row.window_since, '2026-12-21');
  assert.equal(store.row.window_started_at, '2026-12-21T00:00:00.000Z');
  const calls = [];
  await runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 3, pauseMs: 0, now: new Date('2026-12-23T09:10:00Z'),
    fetchPage: async (_j, _t, nextUrl, since) => { calls.push([nextUrl, since]); return { results: [], next: null }; },
    postSignals: async () => { throw new Error('must not post'); } });
  assert.deepEqual(calls, [[null, '2026-12-21']]);
});

test('Resumable CourtListener keeps the lower bound when the refused cursor used the last request of the hour', async () => {
  const store = memoryStore({ window_since: '2026-12-21', window_started_at: '2026-12-23T07:00:00.000Z', next_url: more(9),
    hour_started_at: '2026-12-23T07:30:00.000Z', requests_this_hour: 2, pages_read: 9, records_read: 9 });
  const bad = new Error('courtlistener_request_failed endpoint=opinions status=404 detail=Invalid cursor');
  const held = await runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 3, pauseMs: 0, now: new Date('2026-12-23T08:00:00Z'),
    fetchPage: async () => { throw bad; }, postSignals: async () => { throw new Error('must not post'); } });
  assert.equal(held.accepted, false);
  assert.equal(store.row.next_url, null);
  assert.equal(store.row.window_started_at, '2026-12-21T00:00:00.000Z');
  assert.equal(store.row.requests_this_hour, 3);
});

test('Resumable CourtListener still fails loudly on a 404 when it was not continuing from a cursor', async () => {
  const store = memoryStore();
  const bad = new Error('courtlistener_request_failed endpoint=opinions status=404 detail=Not found');
  await assert.rejects(runResumableCourtListener({ scopes: ONE, resumeStore: store, pagesPerHour: 3, pauseMs: 0, now: new Date('2026-12-23T08:05:00Z'),
    fetchPage: async () => { throw bad; }, postSignals: async () => { throw new Error('must not post'); } }), /status=404/);
});

import { runCourtListenerInBatches } from '../src/adapters/courtListenerAdapter.js';

test('CourtListener batches: each batch stores and saves its cursor before the next starts', async () => {
  const store = memoryStore();
  const calls = []; const posts = [];
  const result = await runCourtListenerInBatches({ scopes: ONE,
    token: 'fixture-token', resumeStore: store, pagesPerHour: 5, pagesPerBatch: 2, pauseMs: 0, now: new Date('2026-12-23T07:00:00Z'),
    fetchPage: async (_j, _t, nextUrl) => { calls.push(nextUrl); return page(calls.length, more(calls.length)); },
    postSignals: async (p) => { posts.push({ n: p.signals.length, savedBefore: store.saved.length }); return { accepted: true, status: 'completed', ingested_count: p.signals.length }; },
  });
  // 5 pages in batches of 2, 2, 1; the third batch ends on the hourly budget.
  assert.deepEqual(posts.map((p) => p.n), [2, 2, 1]);
  assert.deepEqual(posts.map((p) => p.savedBefore), [0, 1, 2]);
  assert.deepEqual(calls, [null, more(1), more(2), more(3), more(4)]);
  assert.equal(store.row.next_url, more(5));
  assert.equal(store.row.requests_this_hour, 5);
  assert.equal(result.ingested_count, 5);
  assert.deepEqual(result.batches.map((b) => b.stopped_by), ['batch_full', 'batch_full', 'hourly_budget']);
  assert.doesNotThrow(() => assertCompleteAdapterReceipt(result));
});

test('CourtListener batches: a failed second batch keeps the first batch stored and its cursor saved', async () => {
  const store = memoryStore();
  let n = 0; let posts = 0;
  await assert.rejects(runCourtListenerInBatches({ scopes: ONE,
    token: 'fixture-token', resumeStore: store, pagesPerHour: 6, pagesPerBatch: 2, pauseMs: 0, now: new Date('2026-12-23T07:00:00Z'),
    fetchPage: async () => { n += 1; return page(n, more(n)); },
    postSignals: async (p) => { posts += 1; if (posts === 2) throw new Error('atlas_ingest_down'); return { accepted: true, status: 'completed', ingested_count: p.signals.length }; },
  }), /atlas_ingest_down/);
  assert.equal(store.row.next_url, more(2));
  assert.equal(store.row.pages_read, 2);
  assert.equal(store.row.requests_this_hour, 4);
});

test('CourtListener batches: the window ends inside a batch and the run stops there', async () => {
  const store = memoryStore();
  let n = 0;
  const result = await runCourtListenerInBatches({ scopes: ONE,
    token: 'fixture-token', resumeStore: store, pagesPerHour: 40, pagesPerBatch: 2, pauseMs: 0, now: new Date('2026-12-23T07:00:00Z'),
    fetchPage: async () => { n += 1; return page(n, n === 3 ? null : more(n)); },
    postSignals: async (p) => ({ accepted: true, status: 'completed', ingested_count: p.signals.length }),
  });
  assert.equal(n, 3);
  assert.equal(store.row.next_url, null);
  assert.equal(result.resume_position.stopped_by, 'window_complete');
  assert.equal(result.ingested_count, 3);
});

test('CourtListener batches: a spent hour returns the held receipt unchanged', async () => {
  const store = memoryStore({ window_since: '2026-12-21', window_started_at: '2026-12-23T07:00:00.000Z', next_url: more(3),
    hour_started_at: '2026-12-23T07:00:00.000Z', requests_this_hour: 40, pages_read: 40, records_read: 40 });
  const result = await runCourtListenerInBatches({ scopes: ONE, resumeStore: store, pagesPerHour: 40, pagesPerBatch: 10, pauseMs: 0, now: new Date('2026-12-23T07:30:00Z'),
    fetchPage: async () => { throw new Error('must not fetch'); }, postSignals: async () => { throw new Error('must not post'); } });
  assert.throws(() => assertCompleteAdapterReceipt(result));
});

test('CourtListener batches: a partial receipt in a later batch is returned, not turned into success', async () => {
  const store = memoryStore();
  let n = 0; let posts = 0;
  const result = await runCourtListenerInBatches({ scopes: ONE,
    token: 'fixture-token', resumeStore: store, pagesPerHour: 6, pagesPerBatch: 2, pauseMs: 0, now: new Date('2026-12-23T07:00:00Z'),
    fetchPage: async () => { n += 1; return page(n, more(n)); },
    postSignals: async (p) => { posts += 1; return posts === 2
      ? { accepted: true, status: 'completed', partial_completion: true, records_failed: 1, ingested_count: 1 }
      : { accepted: true, status: 'completed', ingested_count: p.signals.length }; },
  });
  assert.throws(() => assertCompleteAdapterReceipt(result));
  assert.equal(result.records_failed, 1);
  assert.equal(result.batches_stored_before, 1);
  assert.equal(store.row.next_url, more(2)); // cursor kept after the first batch
  assert.equal(posts, 2);
});

test('Resumable CourtListener: a 429 asking for a long wait stops the run instead of sleeping on it', async () => {
  const store = memoryStore();
  const slept = []; let posted = null; let calls = 0;
  const result = await runResumableCourtListener({ scopes: ONE,
    token: 'fixture-token', resumeStore: store, pagesPerHour: 40, pauseMs: 0, sleep: async (ms) => { slept.push(ms); },
    now: new Date('2026-12-23T07:00:00Z'),
    fetchPage: async () => { calls += 1; if (calls === 1) return page(1, more(1));
      throw new Error('courtlistener_request_failed endpoint=opinions status=429 detail=Request was throttled. Rate limit exceeded: 5000/day. Expected available in 41000 seconds.'); },
    postSignals: async (p) => { posted = p; return { accepted: true, status: 'completed', ingested_count: p.signals.length }; },
  });
  assert.deepEqual(slept, []);
  assert.equal(calls, 2);
  assert.equal(posted.signals.length, 1); // the page read before the limit is stored
  assert.equal(store.row.next_url, more(1));
  assert.equal(result.resume_position.stopped_by, 'hourly_cap');
  assert.equal(store.row.requests_this_hour, 40);
});

test('Resumable CourtListener: a per-minute 429 still waits and retries once', async () => {
  const store = memoryStore();
  const slept = []; let calls = 0;
  await runResumableCourtListener({ scopes: ONE,
    token: 'fixture-token', resumeStore: store, pagesPerHour: 2, pauseMs: 0, sleep: async (ms) => { slept.push(ms); },
    now: new Date('2026-12-23T07:00:00Z'),
    fetchPage: async () => { calls += 1; if (calls === 1) throw new Error('courtlistener_request_failed endpoint=opinions status=429 detail=Request was throttled. Rate limit exceeded: 5/min. Expected available in 55 seconds.');
      return page(calls, more(calls)); },
    postSignals: async (p) => ({ accepted: true, status: 'completed', ingested_count: p.signals.length }),
  });
  assert.deepEqual(slept, [57000]);
  assert.equal(store.row.pages_read, 2);
});

import { COURTLISTENER_SCOPES, COURTLISTENER_PAGES_PER_HOUR } from '../src/adapters/courtListenerAdapter.js';

test('CourtListener courts: federal appellate (Supreme Court included), then Washington courts; at most 5 an hour', () => {
  assert.deepEqual(COURTLISTENER_SCOPES.map((x) => x.key), ['federal_appellate', 'wash', 'washctapp', 'wawd', 'waed']);
  assert.deepEqual(COURTLISTENER_SCOPES[0].params, { cluster__docket__court__jurisdiction: 'F' });
  assert.equal(COURTLISTENER_PAGES_PER_HOUR * 24 <= 125, true);
});

// v4 opinions carry the cluster as a link, so the court is not nested: the scope's label is used.
const flatPage = (id, next) => ({ results: [{ id, date_created: '2026-12-22T10:00:00Z', absolute_url: `/opinion/${id}/x/` }], next });
const TWO = [{ key: 'a', params: { cluster__docket__court__jurisdiction: 'F' }, region: 'us_federal' }, { key: 'b', params: { cluster__docket__court: 'wash' }, region: 'wash' }];

test('CourtListener scopes: a finished scope moves to the next in the same window, each labeled with its own court', async () => {
  const store = memoryStore();
  const calls = []; const posts = [];
  const result = await runResumableCourtListener({ scopes: TWO, token: 'fixture-token', resumeStore: store, pagesPerHour: 5, pauseMs: 0, now: new Date('2026-12-23T07:00:00Z'),
    fetchPage: async (_j, _t, nextUrl, since, params) => { calls.push([nextUrl, since, params]);
      if (calls.length === 1) return flatPage(1, more(1));
      if (calls.length === 2) return flatPage(2, null);
      return flatPage(3, more(3)); },
    postSignals: async (p) => { posts.push(p.signals.map((x) => x.spacetime.region)); return { accepted: true, status: 'completed', ingested_count: p.signals.length }; },
  });
  assert.deepEqual(calls.map((c) => c[2]), [TWO[0].params, TWO[0].params, TWO[1].params, TWO[1].params, TWO[1].params]);
  assert.equal(calls[2][0], null); // second scope starts from its first page
  assert.equal(calls[2][1], '2026-12-21'); // same window
  assert.deepEqual(posts, [['us_federal', 'us_federal'], ['wash', 'wash', 'wash']]);
  assert.equal(store.row.scope, 'b');
  assert.equal(result.resume_position.stopped_by, 'hourly_budget');
  assert.doesNotThrow(() => assertCompleteAdapterReceipt(result));
});

test('CourtListener scopes: a window opened on a later scope continues there, and finishing the last scope completes the window', async () => {
  const store = memoryStore({ window_since: '2026-12-21', window_started_at: '2026-12-23T07:00:00.000Z', next_url: null, scope: 'b',
    hour_started_at: '2026-12-23T06:00:00.000Z', requests_this_hour: 5, pages_read: 5, records_read: 5, stopped_by: 'hourly_budget' });
  const calls = [];
  const result = await runResumableCourtListener({ scopes: TWO, token: 'fixture-token', resumeStore: store, pagesPerHour: 5, pauseMs: 0, now: new Date('2026-12-23T08:00:00Z'),
    fetchPage: async (_j, _t, nextUrl, since, params) => { calls.push([nextUrl, since, params]); return page(9, null); },
    postSignals: async (p) => ({ accepted: true, status: 'completed', ingested_count: p.signals.length }) });
  assert.deepEqual(calls, [[null, '2026-12-21', TWO[1].params]]);
  assert.equal(result.resume_position.stopped_by, 'window_complete');
  assert.equal(store.row.scope, 'a');
  assert.equal(store.row.next_url, null);
  assert.equal(store.row.window_started_at, '2026-12-23T07:00:00.000Z');
  assert.equal(store.row.pages_read, 6);
});

test('CourtListener scopes: after a complete window the next starts at the first scope from the finished window start day', async () => {
  const store = memoryStore({ window_since: '2026-12-21', window_started_at: '2026-12-23T07:00:00.000Z', next_url: null, scope: 'a',
    hour_started_at: '2026-12-23T06:00:00.000Z', requests_this_hour: 5, pages_read: 6, records_read: 6, stopped_by: 'window_complete' });
  const calls = [];
  await runResumableCourtListener({ scopes: TWO, token: 'fixture-token', resumeStore: store, pagesPerHour: 1, pauseMs: 0, now: new Date('2026-12-23T09:00:00Z'),
    fetchPage: async (_j, _t, nextUrl, since, params) => { calls.push([nextUrl, since, params]); return page(1, more(1)); },
    postSignals: async (p) => ({ accepted: true, status: 'completed', ingested_count: p.signals.length }) });
  assert.deepEqual(calls, [[null, '2026-12-23', TWO[0].params]]);
  assert.equal(store.row.pages_read, 1);
});

test('CourtListener scopes: a held run keeps the saved scope and cursor', async () => {
  const store = memoryStore({ window_since: '2026-12-21', window_started_at: '2026-12-23T07:00:00.000Z', next_url: more(4), scope: 'b',
    hour_started_at: '2026-12-23T07:30:00.000Z', requests_this_hour: 0, pages_read: 3, records_read: 3, stopped_by: 'hourly_budget' });
  await runResumableCourtListener({ scopes: TWO, token: 'fixture-token', resumeStore: store, pagesPerHour: 5, pauseMs: 0, now: new Date('2026-12-23T07:40:00Z'),
    fetchPage: async () => { throw new Error('courtlistener_request_failed endpoint=opinions status=429 detail=Request was throttled. Rate limit exceeded: 125/day. Expected available in 9000 seconds.'); },
    postSignals: async () => { throw new Error('must not post'); } });
  assert.equal(store.row.scope, 'b');
  assert.equal(store.row.next_url, more(4));
  assert.equal(store.row.window_since, '2026-12-21');
});

test('CourtListener scopes: a partial store on the last scope keeps the window open at its saved scope and lower bound', async () => {
  const store = memoryStore({ window_since: '2026-12-21', window_started_at: '2026-12-23T07:00:00.000Z', next_url: null, scope: 'b',
    hour_started_at: '2026-12-23T06:00:00.000Z', requests_this_hour: 5, pages_read: 5, records_read: 5, stopped_by: 'hourly_budget' });
  const r1 = await runResumableCourtListener({ scopes: TWO, token: 'fixture-token', resumeStore: store, pagesPerHour: 5, pauseMs: 0, now: new Date('2026-12-23T08:00:00Z'),
    fetchPage: async () => flatPage(9, null),
    postSignals: async () => ({ accepted: true, status: 'completed', partial_completion: true, records_failed: 1, ingested_count: 0 }) });
  assert.throws(() => assertCompleteAdapterReceipt(r1));
  assert.equal(store.row.scope, 'b');
  assert.notEqual(store.row.stopped_by, 'window_complete');
  const calls = [];
  await runResumableCourtListener({ scopes: TWO, token: 'fixture-token', resumeStore: store, pagesPerHour: 5, pauseMs: 0, now: new Date('2026-12-23T09:30:00Z'),
    fetchPage: async (_j, _t, nextUrl, since, params) => { calls.push([nextUrl, since, params]); return flatPage(9, null); },
    postSignals: async (p) => ({ accepted: true, status: 'completed', ingested_count: p.signals.length }) });
  assert.deepEqual(calls, [[null, '2026-12-21', TWO[1].params]]);
});
