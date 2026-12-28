// FEC Schedule A receipts by organization name. Real FEC rows only:
// the NAIR LLC query as FEC returned it on 2026-12-21, and the Baker
// Tilly name pair from the filed v2 money file (record 4011520221388624239).
import { notReached } from '../src/services/pullOutcome.js';
import { assertCompleteAdapterReceipt } from '../src/services/adapterReceiptAcceptance.js';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  fecNameMatchBasis,
  filterFecRowsForName,
  normalizeFecReceipt,
  fecReceiptDateHold,
  fecNameSlice,
  fetchFecReceiptsForName,
  ingestFecOrgReceipts,
  readFecStackNames,
} from '../src/adapters/fecCampaignFinanceAdapter.js';

const fixture = JSON.parse(readFileSync(new URL('./fixtures/fec-schedule-a-nair-llc.json', import.meta.url), 'utf8'));
const rows = fixture.response.results;

test('name basis: exact, punctuation-only, other name', () => {
  assert.equal(fecNameMatchBasis('NAIR LLC', 'NAIR LLC'), 'exact_name');
  assert.equal(fecNameMatchBasis('BAKER TILLY US, LLP', 'BAKER TILLY US LLP'), 'same_name_apart_from_punctuation');
  assert.equal(fecNameMatchBasis('NAIR ASSOCIATES LLC', 'NAIR LLC'), null);
});

test('the NAIR LLC query keeps only the row filed as NAIR LLC', () => {
  const f = filterFecRowsForName(rows, 'NAIR LLC');
  assert.equal(f.kept.length, 1);
  assert.equal(String(f.kept[0].row.sub_id), '4012020261302797823');
  assert.equal(f.dropped_other_name, 1);
  assert.equal(f.dropped_individual, 0);
});

test('a row FEC marks as an individual is never kept, even on an exact name', () => {
  const asInd = { ...rows[0], entity_type: 'IND' };
  const f = filterFecRowsForName([asInd], 'NAIR LLC');
  assert.equal(f.kept.length, 0);
  assert.equal(f.dropped_individual, 1);
});

test('normalized receipt keeps what the filing says, no CMS owner, no score', () => {
  const s = normalizeFecReceipt(rows[0]);
  assert.equal(s.signal_type, 'fec_schedule_a_receipt');
  assert.equal(s.payload.record_id, '4012020261302797823');
  assert.equal(s.payload.event_date, '2025-08-21');
  assert.equal(s.payload.amount, 50000);
  assert.equal(s.payload.committee_id, 'C00892471');
  assert.equal(s.payload.fec_line, '17');
  assert.equal(s.payload.contributor_name, 'NAIR LLC');
  for (const k of Object.keys(s.payload)) assert.ok(!/cms|ccn|owner|match|confidence|score/i.test(k), k);
  assert.ok(!('confidence' in s.provenance));
});

test('date hold: missing, invalid, after FEC load date; real row passes', () => {
  assert.equal(fecReceiptDateHold(rows[0]), null);
  assert.equal(fecReceiptDateHold({ ...rows[0], contribution_receipt_date: null }), 'source_date_missing');
  assert.equal(fecReceiptDateHold({ ...rows[0], contribution_receipt_date: 'not a date' }), 'source_date_invalid');
  assert.equal(fecReceiptDateHold({ ...rows[0], contribution_receipt_date: '3025-08-21' }), 'source_date_after_load');
});

test('paging follows last_indexes and stops at the count', async () => {
  const calls = [];
  const pages = [
    { pagination: { count: 2, last_indexes: { last_index: 'a' } }, results: [rows[0]] },
    { pagination: { count: 2, last_indexes: { last_index: 'b' } }, results: [rows[1]] },
  ];
  const got = await fetchFecReceiptsForName('NAIR LLC', {
    httpGet: async (url, params) => { calls.push(params); return pages[calls.length - 1]; },
    sleep: async () => {},
  });
  assert.equal(got.rows.length, 2);
  assert.equal(got.truncated, false);
  assert.equal(calls[1].last_index, 'a');
  assert.deepEqual(calls[0].two_year_transaction_period, [2022, 2024, 2026]);
});

test('paging past the page cap is reported as truncated, not hidden', async () => {
  const got = await fetchFecReceiptsForName('NAIR LLC', {
    maxPages: 1,
    httpGet: async () => ({ pagination: { count: 5, last_indexes: { last_index: 'a' } }, results: [rows[0]] }),
    sleep: async () => {},
  });
  assert.equal(got.truncated, true);
});

test('ingest de-duplicates by FEC record id and posts only kept rows', async () => {
  let posted = null;
  const out = await ingestFecOrgReceipts({
    ...quick,
    names: ['NAIR LLC', 'NAIR LLC'],
    fetchForName: async () => ({ rows, count: 2, pages: 1, truncated: false }),
    post: async (signals) => { posted = signals; return { accepted: true }; },
  });
  assert.equal(out.receipts, 1);
  assert.equal(posted.length, 1);
  assert.equal(posted[0].payload.record_id, '4012020261302797823');
  assert.equal(assertCompleteAdapterReceipt(out).accepted, true);
});

// The FEC's answer to one request naming both, 2026-12-28: one row for each.
const two = JSON.parse(readFileSync(new URL('./fixtures/fec-schedule-a-two-names.json', import.meta.url), 'utf8'));
function savedPlace(row = null) {
  const saved = [];
  return { saved, load: async () => saved.at(-1) ?? row, save: async (id, { stopped_by, ...cols }) => { saved.push({ stream_id: id, ...cols, last_stopped_by: stopped_by }); } };
}
const quick = { pauseMs: 0, sleep: async () => {}, now: new Date('2026-12-28T09:00:00Z') };
const accepted = (signals) => ({ accepted: true, status: 'completed', ingested_count: signals.length, records_seen: signals.length });
// Eleven names in list order, so they take two requests.
const eleven = ['AAA LLC', 'BBB LLC', 'CCC LLC', 'DDD LLC', 'ENSIGN SERVICES, INC.', 'FFF LLC', 'GGG LLC', 'HHH LLC', 'III LLC', 'JJJ LLC', 'NAIR LLC'];
const answer = async (group) => {
  const kept = two.response.results.filter((row) => group.some((name) => fecNameMatchBasis(row.contributor_name, name)));
  return { rows: kept, count: kept.length, pages: 1, truncated: false };
};

test('ten names go in one request, each request is stored before the next, and the place is saved', async () => {
  const store = savedPlace();
  const steps = [];
  const out = await ingestFecOrgReceipts({
    ...quick, names: eleven, resumeStore: store,
    fetchForName: async (group) => { steps.push(`ask ${group.length}`); return answer(group); },
    post: async (signals) => { steps.push(`store ${signals.map((s) => s.payload.contributor_name)}`); return accepted(signals); },
  });
  assert.deepEqual(steps, ['ask 10', 'store ENSIGN SERVICES INC.', 'ask 1', 'store NAIR LLC']);
  assert.equal(out.ingested_count, 2);
  assert.deepEqual(store.saved.map((row) => [row.scope, row.last_stopped_by]), [['NAIR LLC', 'hourly_budget'], [null, 'window_complete']]);
});

test('a refusal for asking too fast keeps what was stored, and the next run continues there', async () => {
  const store = savedPlace();
  const refused = Object.assign(new Error('Request failed with status code 429'), { response: { status: 429 } });
  const first = await ingestFecOrgReceipts({
    ...quick, names: eleven, resumeStore: store, post: async (signals) => accepted(signals),
    fetchForName: async (group) => { if (group.includes('NAIR LLC')) throw refused; return answer(group); },
  });
  assert.equal(first.ingested_count, 1);
  assert.match(first.stopped_early, /too fast/);
  const asked = [];
  const second = await ingestFecOrgReceipts({
    ...quick, names: eleven, resumeStore: store, post: async (signals) => accepted(signals),
    fetchForName: async (group) => { asked.push(...group); return answer(group); },
  });
  assert.deepEqual(asked, ['NAIR LLC']);
  assert.equal(second.ingested_count, 1);
  // Refused on the very first request: nothing was read, so it is a failure.
  await assert.rejects(ingestFecOrgReceipts({ ...quick, names: eleven, resumeStore: savedPlace(), fetchForName: async () => { throw refused; } }), /429/);
});

test('the list is read again a week after the last reading began, not before', async () => {
  const done = { last_stopped_by: 'window_complete', window_started_at: '2026-12-28T09:00:00Z', scope: null, pages_read: 2, records_read: 2 };
  const early = await ingestFecOrgReceipts({ ...quick, now: new Date('2027-01-03T09:00:00Z'), names: eleven, resumeStore: savedPlace(done), fetchForName: async () => { throw new Error('must not ask'); } });
  assert.match(early.nothing_new, /the next begins 2027-01-04/);
  const store = savedPlace(done);
  await ingestFecOrgReceipts({ ...quick, now: new Date('2027-01-04T09:00:00Z'), names: eleven, resumeStore: store, fetchForName: answer, post: async (signals) => accepted(signals) });
  assert.equal(store.saved[0].window_started_at, '2027-01-04T09:00:00.000Z');
});

test('a group with too many pages is asked again in halves, so no name is cut off by another', async () => {
  const asked = [];
  const out = await ingestFecOrgReceipts({
    ...quick, names: eleven.slice(0, 10), post: async (signals) => accepted(signals),
    fetchForName: async (group) => { asked.push(group.length); return { ...await answer(group), truncated: group.length === 10 }; },
  });
  assert.deepEqual(asked, [10, 5, 5]);
  assert.deepEqual([out.receipts, out.names_truncated], [1, []]);
});

test('a run never passes its request limit, and leaves the unfinished group for the next run', async () => {
  const store = savedPlace();
  let made = 0;
  const out = await ingestFecOrgReceipts({
    ...quick, names: eleven, resumeStore: store, requestsPerRun: 5, post: async (signals) => accepted(signals),
    fetchForName: async (group, { maxPages }) => {
      const needs = group.includes('NAIR LLC') ? 7 : 1;
      const pages = Math.min(needs, maxPages);
      made += pages;
      return { ...await answer(group), pages, truncated: pages < needs };
    },
  });
  assert.equal(made, 5);
  assert.equal(out.ingested_count, 1);
  assert.equal(store.saved.at(-1).scope, 'NAIR LLC');
});

test('a group Atlas stored only in part is sent again', async () => {
  const store = savedPlace();
  await ingestFecOrgReceipts({
    ...quick, names: eleven, resumeStore: store, fetchForName: answer,
    post: async () => ({ accepted: true, status: 'partial', records_failed: 1 }),
  });
  assert.equal(store.saved.length, 0);
});

// On 2026-12-28 the FEC timed out (504) on the ten names from BANK OF AMERICA
// CORPORATION on, answered them five at a time, and refused the name "C" (422).
const failure = (status) => Object.assign(new Error(`Request failed with status code ${status}`), { response: { status } });

test('a group the FEC cannot answer is asked again in halves, then by period, and one bad name never stops the list', async () => {
  const asked = [];
  const out = await ingestFecOrgReceipts({
    ...quick, names: ['C', ...eleven.slice(4)], post: async (signals) => accepted(signals),
    fetchForName: async (group, { cycles }) => {
      asked.push([group.length, cycles.length]);
      if (group.includes('C')) throw failure(422);
      if (group.length > 4 || (group.includes('NAIR LLC') && cycles.length > 1)) throw failure(504);
      return answer(group);
    },
  });
  assert.equal(out.receipts, 2);
  assert.deepEqual(out.names_unanswered, [{ name: 'C', reason: 'too_short' }]);
  // The run record says so too: "completed" doesn't mean every name was answered.
  assert.deepEqual(notReached(out), { unanswered_count: 1, unanswered: [{ name: 'C', reason: 'too_short' }] });
  assert.equal(asked.filter(([names, periods]) => names === 1 && periods === 1).length, 3);
});

test('when the FEC answers nothing at all the run fails and the place stays', async () => {
  const store = savedPlace();
  await assert.rejects(ingestFecOrgReceipts({ ...quick, names: eleven, resumeStore: store, fetchForName: async () => { throw failure(503); } }), /fec_not_answering/);
  assert.equal(store.saved.length, 0);
});

test('the filer\'s own label is kept, and a blank one stays blank', () => {
  const [labelled] = two.response.results.filter((row) => row.receipt_type_full);
  assert.equal(normalizeFecReceipt(labelled).payload.filer_label, labelled.receipt_type_full);
  assert.equal(normalizeFecReceipt({ ...labelled, receipt_type_full: null }).payload.filer_label, null);
});

test('a run with no kept receipts is an accepted empty run, not a failure', async () => {
  const out = await ingestFecOrgReceipts({
    names: ['NAIR LLC'],
    fetchForName: async () => ({ rows: [rows[1]], count: 1, pages: 1, truncated: false }),
    post: async () => { throw new Error('must not post'); },
  });
  assert.equal(out.status, 'source_empty');
  assert.equal(assertCompleteAdapterReceipt(out).accepted, true);
});

test('the query list is the pinned national stack run, organizations only, and the slice rotates', () => {
  const ref = readFecStackNames();
  assert.equal(ref.source.link_set_hash, '43031ee75dcc8b35e0d09f601f0d74456d458fb7b4b5267fbfd77694d7336678');
  assert.equal(ref.name_count, ref.names.length);
  assert.deepEqual([...ref.names].sort(), ref.names);
  assert.ok(ref.names.includes('ENSIGN SERVICES INC'));
  const a = fecNameSlice(ref.names, { sliceSize: 1000, now: new Date('2026-12-21T00:00:00Z') });
  const b = fecNameSlice(ref.names, { sliceSize: 1000, now: new Date('2026-12-22T00:00:00Z') });
  assert.equal(a.names.length, 1000);
  assert.notEqual(a.start, b.start);
});
