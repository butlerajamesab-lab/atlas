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
