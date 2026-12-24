// Two real DOL OSHA_inspection rows for Washington, read from the live v4
// API on Dec 20, 2026 (activity 346939150, opened 2023-08-25 and closed;
// activity 349332098, opened 2026-12-11 and still open). Atlas's stored
// copy holds both; the payloads normalizeInspection builds from these rows
// match the stored payloads byte for byte (checked against the live table
// the same day), so a full-state draw re-posts them under the same identity.
import { assertCompleteAdapterReceipt } from '../src/services/adapterReceiptAcceptance.js';
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  ingestOshaStateHistory,
  normalizeInspection,
  oshaSourceDateHold,
  splitOshaInspections,
} from '../src/adapters/oshaInspectionsAdapter.js';

const CLOSED = {"activity_nr":346939150,"reporting_id":"1055310","state_flag":null,"estab_name":"WA317975749 - PRO TEK INC","site_address":"402 STATE STREET","site_city":"SEDRO WOOLLEY","site_state":"WA","site_zip":"98284","owner_type":"A","owner_code":null,"adv_notice":"N","safety_hlth":"S","sic_code":null,"naics_code":"811111","insp_type":"H","insp_scope":"A","why_no_insp":"I","union_status":"B","open_date":"2023-08-25T00:00:00","case_mod_date":"2026-12-16T00:00:00","close_conf_date":"2023-09-15T00:00:00","close_case_date":"2023-11-27T00:00:00","load_dt":"2026-12-17T11:55:08"};
const OPEN = {"activity_nr":349332098,"reporting_id":"1055340","state_flag":null,"estab_name":"WA317994072 - RIVERLINE POWER LLC","site_address":"MACARTHUR BLVD & MILLPLAIN BLV","site_city":"VANCOUVER","site_state":"WA","site_zip":"98661","owner_type":"A","owner_code":null,"adv_notice":"N","safety_hlth":"S","sic_code":null,"naics_code":"238210","insp_type":"I","insp_scope":"A","why_no_insp":"I","union_status":"B","open_date":"2026-12-11T00:00:00","case_mod_date":"2026-12-16T00:00:00","close_conf_date":null,"close_case_date":null,"load_dt":"2026-12-17T11:55:13"};

test('real dated inspections pass the source-date hold', () => {
  assert.equal(oshaSourceDateHold(CLOSED), null);
  assert.equal(oshaSourceDateHold(OPEN), null);
});

test('the same row with its open date removed, or set after DOL\'s load date, is held', () => {
  assert.equal(oshaSourceDateHold({ ...CLOSED, open_date: null }), 'source_date_missing');
  assert.equal(oshaSourceDateHold({ ...CLOSED, open_date: '2027-01-01T00:00:00' }), 'source_date_after_load');
  const { postable, held } = splitOshaInspections([{ ...OPEN, open_date: null }, CLOSED]);
  assert.deepEqual(postable.map((r) => r.activity_nr), [346939150]);
  assert.deepEqual(held.map((h) => [h.activity_nr, h.reason]), [[349332098, 'source_date_missing']]);
});

test('the closing date is the day the case closed, and the closing conference is its own field', () => {
  const s = normalizeInspection(CLOSED);
  assert.equal(s.timestamp, '2023-08-25T00:00:00.000Z');
  assert.equal(s.signal_type, 'workplace_safety_inspection');
  assert.equal(s.payload.close_date, '2023-11-27T00:00:00');
  assert.equal(s.payload.closing_conference_date, '2023-09-15T00:00:00');
  assert.ok(!normalizeInspection(OPEN).payload.close_date);
  assert.ok(!normalizeInspection(OPEN).payload.closing_conference_date);
});

test('the history draw pages to an empty page and posts every row in batches', async () => {
  const pages = [[CLOSED], [OPEN], []];
  const asked = [];
  const fetchPage = async ({ dataset, filter, limit, offset, sortBy, sort }) => {
    asked.push({ dataset, filter, offset, sortBy, sort, limit });
    return pages[asked.length - 1];
  };
  const posts = [];
  const result = await ingestOshaStateHistory({
    state: 'WA', fetchPage, batchSize: 1, post: async (body) => { posts.push(body); return { accepted: true }; },
  });
  assert.equal(result.rows_drawn, 2);
  assert.equal(result.pages, 2);
  assert.equal(result.signals_posted, 2);
  assert.equal(result.held_count, 0);
  assert.equal(posts.length, 2);
  assert.equal(posts[0].sourceId, 'osha_inspections');
  assert.equal(posts[0].jurisdictionId, 'us_state_WA');
  assert.deepEqual(asked.map((a) => a.offset), [0, 1, 2]);
  assert.deepEqual(asked[0].filter, { field: 'site_state', operator: 'eq', value: 'WA' });
  assert.equal(asked[0].sortBy, 'activity_nr');
  assert.equal(assertCompleteAdapterReceipt(result).accepted, true);
});

test('a refused batch makes the history receipt fail the runner check', async () => {
  const pages = [[CLOSED], [OPEN], []];
  let i = 0;
  const result = await ingestOshaStateHistory({
    fetchPage: async () => pages[i++], batchSize: 1,
    post: async () => (i === 1 ? { accepted: true } : { accepted: false, status: 'failed' }),
  });
  assert.equal(result.accepted, false);
  assert.throws(() => assertCompleteAdapterReceipt(result));
});

test('a dry run draws and builds but posts nothing', async () => {
  const pages = [[CLOSED, OPEN], []];
  let i = 0;
  const result = await ingestOshaStateHistory({
    fetchPage: async () => pages[i++], dryRun: true, post: async () => { throw new Error('must not post'); },
  });
  assert.equal(result.signals_built, 2);
  assert.equal(result.signals_posted, 0);
  assert.equal(result.dry_run, true);
});
