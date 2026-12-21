// FEC Schedule A receipts by organization name. Real FEC rows only:
// the NAIR LLC query as FEC returned it on 2026-12-21, and the Baker
// Tilly name pair from the filed v2 money file (record 4011520221388624239).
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
    names: ['NAIR LLC', 'NAIR LLC'],
    fetchForName: async () => ({ rows, count: 2, pages: 1, truncated: false }),
    post: async (signals) => { posted = signals; return { accepted: true }; },
  });
  assert.equal(out.receipts, 1);
  assert.equal(posted.length, 1);
  assert.equal(posted[0].payload.record_id, '4012020261302797823');
  assert.equal(assertCompleteAdapterReceipt(out).accepted, true);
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
