// Three real DOL OSHA_violation rows, read from the live v4 API on Dec 20,
// 2026: the citation items of WA inspection 346939150 (PRO TEK INC, opened
// 2023-08-25), issued 2023-10-06 with no penalty.
import { assertCompleteAdapterReceipt } from '../src/services/adapterReceiptAcceptance.js';
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  fetchCitationsForInspections,
  ingestOshaCitationHistory,
  normalizeCitation,
  oshaCitationDateHold,
} from '../src/adapters/oshaInspectionsAdapter.js';
import { LANES } from '../src/foundation/laneRegistry.js';

const base = {"activity_nr":346939150,"delete_flag":null,"viol_type":"O","issuance_date":"2023-10-06T00:00:00","abate_date":"2023-11-08T00:00:00","abate_complete":"2","current_penalty":0,"initial_penalty":0,"contest_date":null,"final_order_date":"2023-10-06T00:00:00","nr_instances":1,"nr_exposed":11,"rec":null,"gravity":null,"emphasis":null,"hazcat":null,"fta_insp_nr":null,"fta_issuance_date":null,"fta_penalty":0,"fta_contest_date":null,"fta_final_order_date":null,"hazsub1":null,"hazsub2":null,"hazsub3":null,"hazsub4":null,"hazsub5":null,"load_dt":"2026-12-17T11:59:34"};
const C1 = { ...base, citation_id: '01001', standard: '296-800-14005(1)' };
const C2 = { ...base, citation_id: '01002', standard: '296-800-16010' };
const C3 = { ...base, citation_id: '01003', standard: '296-800-13025(2)' };

test('a citation is dated by its issuance date and keeps every DOL field', () => {
  const s = normalizeCitation(C1, { state: 'WA' });
  assert.equal(s.signal_type, 'osha_citation');
  assert.equal(s.timestamp, '2023-10-06T00:00:00.000Z');
  assert.equal(s.payload.external_id, 'osha_citation_346939150_01001');
  assert.equal(s.payload.issuance_date, '2023-10-06T00:00:00');
  assert.equal(s.payload.state_of_inspection, 'WA');
  assert.equal(s.payload.deleted_by_dol, false);
  assert.deepEqual(s.payload.dol_row, C1);
  assert.equal('is_severe' in s.payload, false);
});

test("citation date holds: missing, or after DOL's load date", () => {
  assert.equal(oshaCitationDateHold(C1), null);
  assert.equal(oshaCitationDateHold({ ...C1, issuance_date: null }), 'source_date_missing');
  assert.equal(oshaCitationDateHold({ ...C1, issuance_date: '2027-01-01T00:00:00' }), 'source_date_after_load');
});

test('citations are drawn 100 inspections per request, each batch paged to empty, de-duplicated', async () => {
  const asked = [];
  const pagesByBatch = [[[C1, C2], [C3, C1], []], [[], []]];
  let batch = -1;
  const fetchPage = async ({ dataset, filter, offset }) => {
    if (offset === 0) batch += 1;
    asked.push({ dataset, n: filter.value.length, first: filter.value[0], offset });
    return pagesByBatch[batch][asked.filter((a) => a.first === filter.value[0]).length - 1];
  };
  const ids = Array.from({ length: 150 }, (_, i) => 346939150 + i);
  const rows = await fetchCitationsForInspections(ids, { fetchPage });
  assert.deepEqual(rows.map((r) => r.citation_id), ['01001', '01002', '01003']);
  assert.deepEqual(asked.filter((a) => a.offset === 0).map((a) => a.n), [100, 50]);
  assert.ok(asked.every((a) => a.dataset === 'violation'));
});

test('the citation history posts to its own stream', async () => {
  const pages = [[C1, C2, C3], []];
  let i = 0;
  const posts = [];
  const r = await ingestOshaCitationHistory({
    state: 'WA', activityNrs: [346939150], fetchPage: async () => pages[i++],
    post: async (body) => { posts.push(body); return { accepted: true }; },
  });
  assert.equal(r.signals_posted, 3);
  assert.equal(posts[0].sourceId, 'osha_violations');
  assert.equal(posts[0].jurisdictionId, 'us_state_WA');
  assert.equal(assertCompleteAdapterReceipt(r).accepted, true);
});

test('the foundation registry admits the citation stream with its date and place fields', () => {
  const lane = LANES.find((l) => l.lane_id === 'osha_citation');
  assert.ok(lane);
  assert.deepEqual(lane.streams, ['osha_violations']);
  const s = normalizeCitation(C1, { state: 'WA' });
  assert.ok(s.payload[lane.date_field]);
  assert.ok(s.payload[lane.place_field]);
});
