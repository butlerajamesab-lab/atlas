import test from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { once } from 'node:events';
import { readFileSync } from 'node:fs';
import axios from 'axios';
import { notReached, pullOutcome, recordsFromSource } from '../src/services/pullOutcome.js';

// Node's test runner reads results from stdout, and this many log lines mixed
// into it can break its reader under load, so they go to stderr here.
console.log = console.error;

// What the two sources sent back on 2026-12-24, both with HTTP 200.
const SNAP_REFUSAL = { error: { code: 499, message: 'Token Required', messageCode: 'GWM_0003', details: ['Token Required'] } };
const BLS_REFUSAL = { status: 'REQUEST_NOT_PROCESSED', responseTime: 0, message: ['Request could not be serviced, as the daily threshold for total number of requests allocated to the user with registration key  has been reached.'], Results: {} };
const NOW = new Date('2026-12-23T12:00:00Z');
const fixture = (name) => JSON.parse(readFileSync(new URL(`./fixtures/${name}`, import.meta.url), 'utf8'));

// A stand-in for the database: every stream is active, holds five records, and
// each run record the scheduler writes is kept here to look at.
const receipts = [];
const db = createServer(async (req, res) => {
  let body = '';
  for await (const chunk of req) body += chunk;
  const { pathname, searchParams } = new URL(req.url, 'http://db');
  res.setHeader('content-type', 'application/json');
  if (pathname.endsWith('/atlas_action_receipt') && req.method === 'POST') { receipts.push(JSON.parse(body)); res.statusCode = 201; return res.end(); }
  if (pathname.endsWith('/streams')) return res.end(JSON.stringify({ stream_id: searchParams.get('stream_id')?.slice(3), status: 'active' }));
  if (req.method === 'HEAD') { res.setHeader('content-range', '0-4/5'); return res.end(); }
  return res.end('[]');
}).listen(0);
await once(db, 'listening');
db.unref();
Object.assign(process.env, {
  NODE_ENV: 'test', SUPABASE_URL: `http://127.0.0.1:${db.address().port}`, SUPABASE_SERVICE_ROLE_KEY: 'test-only', ATLAS_INGEST_TOKEN: 'test-only',
});
for (const key of ['OPENSTATES_API_KEY', 'REGULATIONS_GOV_API_KEY', 'HUD_API_KEY', 'DOL_API_KEY', 'FEC_API_KEY', 'COURTLISTENER_API_KEY', 'FAC_API_KEY', 'SAM_API_KEY']) process.env[key] ||= 'test-only';
globalThis.WebSocket ??= class {};

const { getSchedulerStatus, triggerAdapterNow } = await import('../src/services/scheduler.js');
const { ingestFecOrgReceipts } = await import('../src/adapters/fecCampaignFinanceAdapter.js');
const { ingestRegulationsDocketComments, fetchRegsComment } = await import('../src/adapters/regulationsGovAdapter.js');
const { ingestUsaSpendingStackAwards, findUsasRecipients } = await import('../src/adapters/usaSpendingAdapter.js');
const { ingestOpenStatesSignals } = await import('../src/adapters/openStatesAdapter.js');
const { runCourtListenerInBatches, runIngestCourtListener } = await import('../src/adapters/courtListenerAdapter.js');

// Every source answers "200 OK" with this body. The waits between a pull's own
// retries are skipped.
async function withAnswer(data, run) {
  const { get, post } = axios;
  const realSetTimeout = globalThis.setTimeout;
  globalThis.setTimeout = (fn, ms, ...args) => realSetTimeout(fn, ms >= 1000 ? 0 : ms, ...args);
  axios.get = async () => ({ status: 200, headers: {}, data });
  axios.post = axios.get;
  try { return await run(); } finally { Object.assign(axios, { get, post }); globalThis.setTimeout = realSetTimeout; }
}

for (const [name, body, reason] of [
  ['usda_snap', SNAP_REFUSAL, /499 Token Required/],
  ['bls_employment', BLS_REFUSAL, /REQUEST_NOT_PROCESSED: Request could not be serviced, as the daily threshold/],
]) {
  test(`${name}: a refusal sent with "200 OK" is recorded as a failure, with the source's reason`, async () => {
    const result = await withAnswer(body, () => triggerAdapterNow(name));
    assert.equal(result.status, 'error');
    assert.match(result.error, reason);
    const { outcome_status: recorded, result_json: { status } } = receipts.at(-1);
    assert.deepEqual([recorded, status], ['failed', 'error']);
  });
}

const running = getSchedulerStatus().adapters.filter((row) => !row.paused).map((row) => row.name);
for (const [label, body] of [['an empty object', {}], ['an empty list', []]]) {
  for (const name of running) {
    test(`${name}: "200 OK" with ${label} is recorded as a failure`, async () => {
      const result = await withAnswer(body, () => triggerAdapterNow(name));
      assert.equal(result.status, 'error', JSON.stringify(result));
      assert.equal(receipts.at(-1).outcome_status, 'failed');
    });
  }
}

test('a list that comes back well formed and empty is a failure for a pull that always expects records', async () => {
  const result = await withAnswer({ count: 0, total_pages: 0, results: [] }, () => triggerAdapterNow('regulations_gov'));
  assert.deepEqual([result.status, result.outcome], ['error', 'unexpectedly_zero']);
  assert.match(result.error, /the source sent no records, and this pull always expects some/);
});

test('records read again and already held are a success, as before', () => {
  assert.deepEqual(pullOutcome({ replayed_count: 5000, source_count: 5000 }, 0), { outcome: 'completed_no_change' });
  assert.deepEqual(pullOutcome({ ingested_count: 1 }, 1), { outcome: 'productive' });
});

test('records the source sent and none stored is a failure that says so', () => {
  assert.throws(() => pullOutcome({ accepted: true, held_count: 3, note: 'Every OSHA inspection returned was held for its source dates' }, 0), /held back 3\) and none was stored. Every OSHA/);
});

test('the records read are counted even when a pull names the count differently', () => {
  assert.equal(recordsFromSource({ source_count: 0, records_seen: 1, ingested_count: 1 }), 1);
  assert.equal(recordsFromSource({ filings_fetched: 25, records_seen: 0 }), 25);
  assert.equal(recordsFromSource({ ingested_count: 2, replayed_count: 3 }), 5);
  assert.equal(recordsFromSource({ accepted: true }), 0);
});

const mustNotPost = async () => { throw new Error('nothing to post'); };
const isNothingNew = (receipt, words) => {
  const { outcome, nothing_new: why } = pullOutcome(receipt, 0);
  assert.equal(outcome, 'completed_no_change');
  assert.match(why, words);
};

test('courts: every court answered and nothing was added, so nothing new is a success', async () => {
  let row = null;
  const resumeStore = { load: async () => row, save: async (_id, next) => { row = next; } };
  const receipt = await runCourtListenerInBatches({ resumeStore, now: NOW, pauseMs: 0, postSignals: mustNotPost, fetchPage: async () => ({ results: [], next: null }) });
  isNothingNew(receipt, /5 page\(s\) answered; no opinion added since/);
});

test('courts, run by hand: an answered empty window is a success; an answer without its list is an error', async () => {
  const run = (page) => runIngestCourtListener({}, 'test-only', 'us_federal', async () => page, mustNotPost, { now: NOW, pauseMs: 0 });
  isNothingNew(await run({ results: [], next: null }), /no opinion added since 2026-12-21/);
  await assert.rejects(run({}), /courtlistener_unverifiable_pagination_response/);
});

test('state bills: a verified empty window is a success, also when the source counts zero pages', async () => {
  const open = (maxPage) => ingestOpenStatesSignals({ jurisdiction: 'wa', pauseMs: 0, updatedSince: '2026-12-20', postSignals: mustNotPost,
    fetchPage: async () => ({ results: [], next: null, pagination: { page: 1, max_page: maxPage, total_items: 0 } }) });
  isNothingNew(await open(1), /no wa bill updated since 2026-12-20/);
});

test('campaign receipts: a real answer that holds only another name is a success; unread pages are not', async () => {
  const other = [fixture('fec-schedule-a-nair-llc.json').response.results[1]];
  const run = (truncated) => ingestFecOrgReceipts({ names: ['NAIR LLC'], fetchForName: async () => ({ rows: other, count: 1, pages: 1, truncated }), post: mustNotPost });
  isNothingNew(await run(false), /answered for 1 organization names/);
  const unread = await run(true);
  assert.throws(() => pullOutcome(unread, 0), /pull_stored_nothing/);
});

test('federal awards: names with no award are a success; an answer without its list is an error', async () => {
  isNothingNew(await ingestUsaSpendingStackAwards({ names: ['NAIR LLC'], now: NOW, findRecipients: async () => ({ kept: [], read: 0, truncated: false }), post: mustNotPost }), /answered for 1 organization names/);
  await assert.rejects(findUsasRecipients('NAIR LLC', { httpPost: async () => ({ detail: 'x' }) }), /usaspending_unexpected_response_shape: x/);
});

test('rule comments: comments read and none from an organization is a success; none found is not', async () => {
  const data = fixture('regs-gov-comments-cms-2023-0144.json');
  const all = Array.isArray(data) ? data : Object.values(data).flat();
  const personal = all.map((c) => c.data ?? c).find((c) => c?.id === 'CMS-2023-0144-0424');
  assert.ok(personal);
  const run = (fetchComment) => ingestRegulationsDocketComments({ ids: [personal.id], now: NOW, pauseMs: 0, fetchComment, post: mustNotPost });
  isNothingNew(await run(async () => personal), /1 of 1 comments read: none is filed by an organization/);
  const missing = await run(async () => null);
  assert.throws(() => pullOutcome(missing, 0), /pull_stored_nothing/);
  await assert.rejects(fetchRegsComment(personal.id, { httpGet: async () => ({}), sleep: async () => {} }), /came back without its record/);
});

test('a pull whose key is not set is recorded as not run, never as a failure or an empty success', async () => {
  delete process.env.FAC_API_KEY;
  receipts.length = 0;
  const result = await triggerAdapterNow('federal_audits');
  assert.deepEqual([result.status, result.outcome, result.missing_key], ['skipped', 'not_run_key_missing', 'FAC_API_KEY']);
  assert.equal(receipts.length, 1);
  assert.equal(receipts[0].outcome_status, 'skipped');
  assert.equal(receipts[0].result_json.missing_key, 'FAC_API_KEY');
});

test('a run that stopped early keeps why, and where the next one starts', () => {
  // As the campaign receipts pull stopped on Dec 28, 2026, after 894 of its 900 requests.
  const run = { ingested_count: 2537, names_unanswered: [], names_truncated: [], held_count: 0, next_name: 'FMR LLC', stopped_early: null };
  assert.deepEqual(notReached(run), { continues_from: 'FMR LLC' });
  assert.deepEqual(notReached({ ...run, stopped_early: 'the FEC refused a request for asking too fast' }), { stopped_early: 'the FEC refused a request for asking too fast', continues_from: 'FMR LLC' });
  assert.equal(notReached({ ingested_count: 39, source_count: 39 }), null);
});

test('the scheduler puts what was not reached in the run record', () => {
  const scheduler = readFileSync(new URL('../src/services/scheduler.js', import.meta.url), 'utf8');
  assert.match(scheduler, /const missing = notReached\(adapterResult\);/);
  assert.match(scheduler, /\.\.\.\(missing \? \{ not_reached: missing \} : \{\}\)/);
});
