// Real DOL WHD rows from Atlas's stored copy (read Dec 20, 2026), cut to
// the fields the hold reads. Case 5095066 (Majestic Care of Fort Wayne,
// NAICS 623110) has both findings dates null; case 1766129 has findings
// end 3021-05-01 but was loaded by DOL on 2022-10-06; case 1481397 is an
// ordinary dated case.
import test from 'node:test';
import assert from 'node:assert/strict';

import { normalizeWhdCase, splitWhdRecords, whdSourceDateHold } from '../src/adapters/dolWhdAdapter.js';

const UNDATED = {
  case_id: 5095066, st_cd: 'IN', cty_nm: 'Westfield', zip_cd: '46074', naic_cd: '623110',
  legal_name: 'Majestic Care of Fort Wayne, LLC.', trade_nm: 'Majestic Care of Fort Wayne',
  findings_start_date: null, findings_end_date: null, load_dt: '2026-10-09T08:25:24',
  case_violtn_cnt: 0, bw_atp_amt: 0,
};
const AFTER_LOAD = {
  case_id: 1766129, st_cd: 'OH', cty_nm: 'Cleveland', zip_cd: '44105', naic_cd: '561612',
  legal_name: 'Citywide Security Services Inc.', trade_nm: 'Citywide Protective Services',
  findings_start_date: '2016-04-01T00:00:00', findings_end_date: '3021-05-01T00:00:00', load_dt: '2022-10-06T12:24:19',
  case_violtn_cnt: 50, bw_atp_amt: 58246,
};
const DATED = {
  case_id: 1481397, st_cd: 'WA', cty_nm: 'Spokane', zip_cd: '99206', naic_cd: '6231',
  legal_name: null, trade_nm: 'Gardens on University, The',
  findings_start_date: '2007-07-06T00:00:00', findings_end_date: '2007-07-06T00:00:00', load_dt: '2015-02-20T01:00:06',
  case_violtn_cnt: 0, bw_atp_amt: 0,
};

test('a case with no findings dates is held, not stamped with a fetch day', () => {
  assert.equal(whdSourceDateHold(UNDATED), 'source_date_missing');
});

test('a findings date after DOL\'s own load date is held (case 1766129, year 3021)', () => {
  assert.equal(whdSourceDateHold(AFTER_LOAD), 'source_date_after_load');
});

test('an ordinary dated case passes and normalizes exactly as before', () => {
  assert.equal(whdSourceDateHold(DATED), null);
  assert.equal(normalizeWhdCase(DATED).timestamp, '2007-07-06T00:00:00.000Z');
});

test('one undated row no longer fails the whole run: it is split out and listed', () => {
  const { postable, held } = splitWhdRecords([UNDATED, DATED, AFTER_LOAD]);
  assert.deepEqual(postable.map((r) => r.case_id), [1481397]);
  assert.deepEqual(held.map((h) => [h.case_id, h.reason]), [
    [5095066, 'source_date_missing'],
    [1766129, 'source_date_after_load'],
  ]);
  assert.throws(() => normalizeWhdCase(UNDATED), /atlas_source_timestamp_missing/);
});
