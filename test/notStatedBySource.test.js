// A blank stays blank, and a real zero stays zero. The rows are the sources'
// own, saved Dec 24, 2026 (test/fixtures/source-rows-2026-12-24.json).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

import { stated, statedNumber, notStated } from '../src/adapters/notStated.js';
import { normalizeWaAgComplaint } from '../src/adapters/waAgConsumerComplaintsAdapter.js';
import { normalizeInspection } from '../src/adapters/oshaInspectionsAdapter.js';
import { normalizeWhdCase, buildWhdFindingsDeclaration } from '../src/adapters/dolWhdAdapter.js';
import { normalizeDocument } from '../src/adapters/regulationsGovAdapter.js';
import { normalizeFaraRegistrant } from '../src/adapters/faraForeignAgentsAdapter.js';
import { normalizeCourtListenerOpinion } from '../src/adapters/courtListenerAdapter.js';
import { normalizeCensusCounty } from '../src/adapters/censusAcsAdapter.js';

const ROWS = JSON.parse(readFileSync(new URL('./fixtures/source-rows-2026-12-24.json', import.meta.url), 'utf8'));

test('missing, empty and spaces-only are blank; zero and false are answers', () => {
  assert.equal(stated(undefined, null, '', '   '), null);
  assert.equal(stated('', 0), 0);
  assert.equal(stated('  ', false), false);
  assert.equal(stated('98632    '), '98632    ');
  assert.equal(statedNumber('0.00'), 0);
  assert.equal(statedNumber(0), 0);
  assert.equal(statedNumber(''), null);
  assert.equal(statedNumber('N/A'), null);
  assert.deepEqual(notStated({ a: 0, b: false, c: ' ', d: null, e: 'x' }), ['c', 'd']);
});

test('Washington complaint 745402 names no business, and none is invented', () => {
  const signal = normalizeWaAgComplaint(ROWS.wa_ag_no_business);
  assert.equal(signal.payload.business_name, null);
  assert.equal(signal.payload.business_city, 'Bothell');
  assert.ok(signal.not_stated_by_source.includes('business_name'));
});

test('Washington complaint 745400 gives its state as two spaces, and is not called Washington', () => {
  const signal = normalizeWaAgComplaint(ROWS.wa_ag_state_is_spaces);
  assert.equal(signal.payload.business_name, 'Avant LLC');
  assert.equal(signal.payload.business_state, null);
  assert.equal(signal.payload.business_zip, null);
  assert.deepEqual(signal.not_stated_by_source, ['business_street_1', 'business_city', 'business_state', 'business_zip']);
});

test('a complete Washington complaint is stored as printed', () => {
  const signal = normalizeWaAgComplaint(ROWS.wa_ag_complete);
  assert.equal(signal.payload.business_name, 'Dick Hannah Toyota');
  assert.equal(signal.payload.business_state, 'WA');
  assert.deepEqual(signal.not_stated_by_source, []);
});

test('an inspection list row claims no penalty, no severity and no closing date', () => {
  const { payload, not_stated_by_source: blank } = normalizeInspection(ROWS.osha_open);
  assert.equal(payload.total_penalty, null);
  assert.equal(payload.is_severe, null);
  assert.equal(payload.close_date, null);
  assert.equal(payload.closing_conference_date, '2026-12-18T00:00:00');
  assert.ok(blank.includes('total_penalty'));
});

test('wage case 5105477 keeps its real zero penalty and its missing legal name', () => {
  const signal = normalizeWhdCase(ROWS.whd_zero_penalty_and_no_legal_name);
  assert.equal(signal.signal_type, 'dol_whd_violation');
  assert.equal(signal.payload.case_violation_count, 700);
  assert.equal(signal.payload.civil_money_penalties_assd, 0);
  assert.equal(signal.payload.employer_legal_name, null);
  assert.equal(signal.payload.employer_trade_name, 'Illinois Wesleyan University');
  assert.deepEqual(signal.not_stated_by_source, ['employer_legal_name']);
});

test('only a stated 0 means "no violation found"; the same case with its count removed says so', () => {
  const row = ROWS.whd_zero_penalty_and_no_legal_name;
  assert.equal(normalizeWhdCase({ ...row, case_violtn_cnt: 0 }).signal_type, 'dol_whd_no_violation_found');
  const signal = normalizeWhdCase({ ...row, case_violtn_cnt: null });
  assert.equal(signal.signal_type, 'dol_whd_violation_count_not_stated');
  assert.equal(signal.payload.case_violation_count, null);
});

test('a wage declaration without a legal name is named by its case number', () => {
  const declaration = buildWhdFindingsDeclaration(ROWS.whd_zero_penalty_and_no_legal_name);
  assert.ok(declaration);
  assert.doesNotMatch(JSON.stringify(declaration), /Unknown|null — /);
  assert.match(JSON.stringify(declaration), /WHD case 5105477/);
});

test('a federal rule keeps withdrawn: false and has no comment count', () => {
  const signal = normalizeDocument(ROWS.regulation);
  assert.equal(signal.payload.withdrawn, false);
  assert.equal(signal.payload.comment_count, null);
  assert.ok(signal.not_stated_by_source.includes('comment_count'));
  assert.ok(!signal.not_stated_by_source.includes('withdrawn'));
});

test('a foreign agent row names no principal or country', () => {
  const signal = normalizeFaraRegistrant(ROWS.fara);
  assert.equal(signal.payload.foreign_principal, null);
  assert.equal(signal.payload.country, null);
  assert.deepEqual(signal.not_stated_by_source, ['foreign_principal', 'country']);
});

test('a court opinion without a case name gets no made-up title', () => {
  const signal = normalizeCourtListenerOpinion({ id: 1, date_created: '2026-12-23T00:00:00Z' });
  assert.equal(signal.payload.title, null);
  assert.equal(signal.payload.date_added_to_courtlistener, '2026-12-23T00:00:00Z');
  assert.ok(signal.not_stated_by_source.includes('title'));
});

test("the Census Bureau's no-estimate code is blank, and no rate is worked out from it", () => {
  const headers = ['NAME', 'B01003_001E', 'B17001_002E', 'B19013_001E', 'B25077_001E', 'B23025_005E', 'B23025_002E', 'state', 'county'];
  const { payload } = normalizeCensusCounty(['A county', '100', '0', '-666666666', null, null, '50', '53', '001'], headers, '2022');
  assert.equal(payload.median_household_income, null);
  assert.equal(payload.below_poverty, 0);
  // No rate without the number it is out of, which this answer doesn't hold.
  assert.equal(payload.poverty_rate, null);
  assert.equal(payload.unemployed, null);
  assert.equal(payload.unemployment_rate, null);
  assert.throws(() => normalizeCensusCounty(['x', '1', '1', '1', '1', '1', '1', null, '001'], headers), /census_row_without_geography/);
});
