import test from 'node:test';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { inspect } from 'node:util';
import axios from 'axios';
import { fetchFederalAudits, heldReports, ingestFederalAudits, normalizeFederalAudit, reportsNoLongerPublic } from '../src/adapters/federalAuditAdapter.js';
import { LANES } from '../src/foundation/laneRegistry.js';
import { pullOutcome } from '../src/services/pullOutcome.js';

// Two Washington audits as the Clearinghouse returned them.
const source = JSON.parse(readFileSync(new URL('./fixtures/fac-washington-audits.json', import.meta.url), 'utf8'));
const [greatRivers, peninsula] = source.general;

function clearinghouse({ reports = source.general, tables = source, asked = [] } = {}) {
  return async (url) => {
    const { pathname, searchParams } = new URL(url);
    const table = pathname.slice(1);
    asked.push({ table, select: searchParams.get('select') });
    if (table === 'general') return reports;
    const ids = searchParams.get('report_id').slice(4, -1).split(',');
    return tables[table].filter((row) => ids.includes(row.report_id));
  };
}
const read = (options) => fetchFederalAudits({ state: 'WA', since: '2023-10-01', httpGet: clearinghouse(options) });

test('each audit carries its IDs, awards, payers and findings as printed', async () => {
  const { signals } = await read();
  const { payload, timestamp, provenance } = signals[0];
  assert.equal(payload.report_id, greatRivers.report_id);
  assert.deepEqual([payload.auditee_ein, payload.auditee_uei], ['475546352', 'JM7LVKFAZ2Q7']);
  assert.match(timestamp, /^2025-04-23/);
  assert.equal(provenance.source_url, 'https://app.fac.gov/dissemination/summary/2018-06-GSAFAC-0000363059');
  assert.equal(payload.awards.reduce((sum, award) => sum + award.amount_expended, 0), payload.total_amount_expended);
  assert.equal(payload.awards[1].program_number, '93.959');
  assert.deepEqual(payload.awards[1].received_through, [{ name: 'WA DSHS', id: '1669-58046' }]);
  assert.equal(payload.awards[0].opinion, null, 'an award with no opinion printed stays blank');
  assert.deepEqual(payload.findings.map((finding) => [finding.reference_number, finding.is_questioned_costs, finding.awards]), [['2018-002', 'Y', ['AWARD-00002']]]);
});

test('no contact person is asked for, and one typed into a payer name is not kept', async () => {
  const asked = [];
  const { signals } = await read({ asked });
  for (const { select } of asked) assert.doesNotMatch(select, /contact|email|phone|certify/);
  const payers = signals[1].payload.awards.flatMap((award) => award.received_through.map((payer) => payer.name));
  assert.ok(payers.includes('Washington State Department of Commerce') && payers.includes('Community Frameworks'));
  assert.doesNotMatch(JSON.stringify(signals), /@|, Name/);
});

test('words that mean "no ID" are not stored as one', () => {
  const [award] = source.federal_awards;
  const { payload, not_stated_by_source: blank } = normalizeFederalAudit({ ...greatRivers, auditee_uei: 'GSA_MIGRATION' }, {
    federal_awards: [{ ...award, additional_award_identification: 'N/A' }],
    passthrough: [{ award_reference: award.award_reference, passthrough_id: 'na', passthrough_name: 'WA DSHS' }],
  });
  assert.deepEqual([payload.auditee_uei, payload.awards[0].award_id], [null, null]);
  assert.deepEqual(payload.awards[0].received_through, [{ name: 'WA DSHS', id: null }]);
  assert.deepEqual(blank, ['auditee_uei']);
});

test('a finding on several awards is one finding', () => {
  const [row] = source.findings;
  const { payload } = normalizeFederalAudit(greatRivers, { findings: [row, { ...row, award_reference: 'AWARD-00001' }] });
  assert.deepEqual(payload.findings.map((finding) => finding.awards), [['AWARD-00002', 'AWARD-00001']]);
});

test('a report kept off the public site is counted and not stored', async () => {
  const asked = [];
  const { signals, notPublic } = await read({ reports: [greatRivers, { ...peninsula, is_public: false }], asked });
  assert.deepEqual([signals.length, notPublic], [1, 1]);
});

test('an answer that is refused, short or cut off is an error', async () => {
  await assert.rejects(read({ tables: { ...source, federal_awards: [] } }), /no awards were returned/);
  await assert.rejects(fetchFederalAudits({ state: 'WA', since: '2023-10-01', httpGet: async () => ({ error: { code: 'OVER_RATE_LIMIT' } }) }), /not a list/);
  // An answer at the cap is asked again in halves, down to one report.
  const asked = [];
  const answer = clearinghouse({ asked });
  const capped = async (url) => {
    const rows = await answer(url);
    return new URL(url).pathname === '/federal_awards' && url.includes(',2024-06') ? Array(20000).fill(rows[0]) : rows;
  };
  const { signals } = await fetchFederalAudits({ state: 'WA', since: '2023-10-01', httpGet: capped });
  assert.equal(asked.filter(({ table }) => table === 'federal_awards').length, 3);
  assert.equal(signals.reduce((sum, signal) => sum + signal.payload.awards.length, 0), source.federal_awards.length);
});

test('everything is read once a week, and a part-stored reading is read again', async () => {
  const saved = [];
  const since = [];
  const run = (day, status) => ingestFederalAudits({
    now: new Date(`${day}T09:00:00Z`), read: async (question) => { since.push(question.since); return { signals: [normalizeFederalAudit(greatRivers)], notPublic: 0 }; },
    resumeStore: { load: async () => saved.at(-1) ?? null, save: async (_id, row) => { saved.push(row); } },
    post: async () => ({ accepted: true, status, ingested_count: 1, records_failed: status === 'partial' ? 1 : 0 }),
  });
  await run('2026-12-28', 'partial');
  for (const day of ['2026-12-29', '2026-12-30', '2027-01-05']) await run(day, 'completed');
  assert.deepEqual(since, ['2023-10-01', '2023-10-01', '2026-11-30', '2023-10-01']);
});

test('a month with no new public audit is nothing new, and an empty whole list is a failure', async () => {
  const saved = [];
  const run = (last) => ingestFederalAudits({
    now: new Date('2026-12-28T09:00:00Z'), read: async () => ({ signals: [], notPublic: 2 }),
    resumeStore: { load: async () => last, save: async (_id, row) => { saved.push(row); } },
    post: async () => ({ accepted: true, status: 'completed', ingested_count: 0 }),
  });
  const daily = await run({ scope: 'WA', window_since: '2023-10-01', window_started_at: '2026-12-27T09:00:00Z' });
  assert.match(pullOutcome(daily).nothing_new, /since 2026-11-28/);
  assert.throws(() => pullOutcome({ ...daily, nothing_new: undefined }));
  await assert.rejects(run(null), /whole list came back empty/);
  assert.deepEqual(saved, [], 'an empty whole list is asked for again the next day');
});

test('a report its owner takes off the public site is replaced by its number and the day', async () => {
  const id = peninsula.report_id;
  // One held and one never held are now kept off the site.
  const hidden = [{ report_id: id, is_public: false }, { report_id: '2024-06-GSAFAC-0000000000', is_public: false }];
  const answer = async (url) => {
    assert.match(url, /auditee_state=eq\.WA&is_public=eq\.false&select=report_id,is_public&/);
    return hidden;
  };
  const check = (held, day, httpGet = answer) => reportsNoLongerPublic({ state: 'WA', held, now: new Date(`${day}T09:00:00Z`), httpGet });
  const first = await check(new Map([[greatRivers.report_id, null], [id, null]]), '2027-01-04');
  assert.deepEqual(first.map((signal) => signal.payload), [{ external_id: id, not_public_seen_on: '2027-01-04' }]);
  // The next day it is the same record again, so nothing new is stored.
  assert.deepEqual(await check(new Map([[id, '2027-01-04']]), '2027-01-05'), first);
  assert.deepEqual(await check(new Map([[greatRivers.report_id, null]]), '2027-01-05'), []);
  // An answer that ignored the question would hide public reports.
  await assert.rejects(check(new Map([[id, null]]), '2027-01-05', async () => [{ report_id: id, is_public: true }]), /not what was asked for/);

  let posted;
  const receipt = await ingestFederalAudits({
    now: new Date('2027-01-04T09:00:00Z'), read: async () => ({ signals: [normalizeFederalAudit(greatRivers)], notPublic: 2 }),
    readHeld: async () => new Map([[id, null]]), readNoLongerPublic: (question) => reportsNoLongerPublic({ ...question, httpGet: answer }),
    post: async ({ signals }) => { posted = signals; return { accepted: true, status: 'completed', ingested_count: signals.length }; },
  });
  assert.deepEqual(posted.map((signal) => signal.payload.external_id), [greatRivers.report_id, id]);
  assert.equal(receipt.no_longer_public, 1);
  assert.ok(!JSON.stringify([posted, receipt]).includes('0000000000'), 'a report never held is not named');
});

test('every held report number is read, page by page, with the day it left the site', async () => {
  const rows = [...Array(1000).keys()].map((n) => ({ report_id: `r${n}`, seen_on: null }));
  rows.push({ report_id: 'r7', seen_on: '2027-01-04' }, { report_id: 'r7', seen_on: null });
  const query = { select: () => query, eq: () => query, order: () => query, range: async (from, to) => ({ data: rows.slice(from, to + 1), error: null }) };
  const held = await heldReports({ from: () => query });
  assert.deepEqual([held.size, held.get('r7'), held.get('r8')], [1000, '2027-01-04', null]);
});

test('the weekly reading of one state does not stand for another', async () => {
  const since = [];
  await ingestFederalAudits({
    state: 'OR', now: new Date('2026-12-28T09:00:00Z'), read: async (question) => { since.push(question.since); return { signals: [normalizeFederalAudit(greatRivers)], notPublic: 0 }; },
    resumeStore: { load: async () => ({ scope: 'WA', window_since: '2023-10-01', window_started_at: '2026-12-27T09:00:00Z' }), save: async () => {} },
    post: async () => ({ accepted: true, status: 'completed', ingested_count: 1 }),
  });
  assert.deepEqual(since, ['2023-10-01']);
});

test('the lane reads fields the record has', async () => {
  const lane = LANES.find((entry) => entry.lane_id === 'federal_single_audit');
  const { payload } = (await read()).signals[0];
  for (const field of [lane.date_field, lane.place_field, ...lane.key_fields, ...lane.joinable_ids]) assert.ok(field in payload, field);
});

test('a refused request never shows the key', async (t) => {
  const key = 'a-key-that-must-not-show';
  const received = [];
  const server = createServer((request, response) => {
    received.push(request.headers['x-api-key']);
    response.writeHead(429).end('{"error":{"code":"OVER_RATE_LIMIT"}}');
  }).listen(0, '127.0.0.1');
  await once(server, 'listening');
  const toServer = axios.interceptors.request.use((config) => ({ ...config, url: `http://127.0.0.1:${server.address().port}/general`, proxy: false }));
  const before = process.env.FAC_API_KEY;
  process.env.FAC_API_KEY = key;
  t.after(() => {
    axios.interceptors.request.eject(toServer);
    server.close();
    if (before === undefined) delete process.env.FAC_API_KEY; else process.env.FAC_API_KEY = before;
  });
  const error = await fetchFederalAudits({ state: 'WA', since: '2023-10-01' }).then(() => null, (thrown) => thrown);
  assert.deepEqual(received, [key]);
  assert.match(error.message, /federal_audits: 429: /);
  assert.ok(!inspect(error, { depth: null, showHidden: true }).includes(key));
});
