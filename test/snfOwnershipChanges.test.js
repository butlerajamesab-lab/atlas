import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { readChowRecords, readChowNpis, readCmsText, gradeLane, readProviderInfo, gapsForRow } from '../scripts/build-snf-ownership-changes.mjs';
import { chowDate, chowHeaderIndex, CHOW_HEADERS } from '../src/adapters/cmsChowAdapter.js';
import { laneForStream } from '../src/foundation/laneRegistry.js';
import { runGate } from '../src/foundation/gate.js';
import { buildOwnershipChanges, saleWindows, quarterOf, shiftQuarter, joinCcn } from '../src/lanes/ownershipChanges.js';

// Real rows cut from CMS files (no invented text):
//   SNF_CHOW_2026.09.29.csv (sha256 8214fe65...): both rows holding a
//   0xA0 byte, the three newest Washington rows, the first
//   acquisition/merger row and the first row whose buyer and seller
//   CCN differ; SNF_CHOW_NPIs_2026.09.29.csv (sha256 8d3beacc...): its
//   first three rows. The before/after fixtures are the PBJ lane rows,
//   NH_HealthCitations_Nov2026 and NH_SurveyDates_Nov2026 rows for
//   CCN 505185 and for 505442 (a Washington home with no row in the
//   change-of-ownership file).
const fx = (name) => fileURLToPath(new URL(`./fixtures/snf-chow/${name}`, import.meta.url));
const AS_OF = '2026-12-24';

async function lane() {
  const { records, encoding } = await readChowRecords(fx('chow-2026.09.29-rows.csv'), { release: '2026-09-29' });
  const gate = runGate(records, { as_of: AS_OF });
  return { records, encoding, gate };
}

test('the lane is registered with its date, place, key and official-ID joins', () => {
  const l = laneForStream('cms_snf_chow_national');
  assert.equal(l.lane_id, 'cms_snf_ownership_change');
  assert.equal(l.date_field, 'effective_date');
  assert.deepEqual(l.key_fields, ['buyer_enrollment_id', 'seller_enrollment_id', 'effective_date']);
  for (const id of ['buyer_ccn', 'seller_ccn', 'buyer_associate_id', 'seller_associate_id']) assert.ok(l.joinable_ids.includes(id));
});

test('CMS dates read as written: MM/DD/YYYY becomes YYYY-MM-DD, anything else is left for the gate', () => {
  assert.equal(chowDate('06/01/2025'), '2025-06-01');
  assert.equal(chowDate('2025-06-01'), '2025-06-01');
  assert.equal(chowDate('June 2025'), 'June 2025');
});

test('a header CMS did not write fails loudly instead of being dropped', () => {
  const names = Object.keys(CHOW_HEADERS);
  assert.throws(() => chowHeaderIndex([...names, 'NEW COLUMN']), /cms_chow_header_mismatch/);
  assert.throws(() => chowHeaderIndex(names.slice(1)), /missing=ENROLLMENT ID - BUYER/);
});

test('the no-break space CMS left in two names is kept (file read as Latin-1, and the output says so)', async () => {
  const { records, encoding } = await lane();
  assert.match(encoding, /latin-1/);
  const md = records.find((r) => r.payload.buyer_ccn === '215224');
  assert.ok(md.payload.buyer_doing_business_as_name.includes('\u00a0'));
  assert.equal(readCmsText(fx('chow-npis-2026.09.29-rows.csv')).encoding, 'utf-8');
});

test('every fixture row passes the gate; Washington rows keep buyer, seller and both IDs', async () => {
  const { records, gate } = await lane();
  assert.equal(gate.admitted.length, records.length);
  assert.equal(gate.held.length, 0);
  const wa = records.filter((r) => r.payload.buyer_enrollment_state === 'WA').map((r) => r.payload);
  assert.deepEqual(wa.map((p) => p.buyer_ccn).sort(), ['505185', '505246', '505255']);
  for (const p of wa) {
    assert.equal(p.effective_date, '2025-06-01');
    assert.match(p.seller_associate_id, /^\d{10}$/);
    assert.match(p.buyer_associate_id, /^\d{10}$/);
  }
});

test('grading compares the builder with the key, item by item', async () => {
  const { records, gate } = await lane();
  const payloads = records.map((r) => r.payload);
  const key = { expected_counts: { rows: payloads.length, wa_rows_buyer_state: 3, rows_buyer_ccn_ne_seller_ccn: 1, type_counts: { 'ACQUISITION/MERGER': 1, 'CHANGE OF OWNERSHIP': 6 } } };
  const g = gradeLane(payloads, gate.held, {}, key);
  assert.equal(g.passed, g.of);
  const wrong = gradeLane(payloads, gate.held, {}, { expected_counts: { wa_rows_buyer_state: 4 } });
  assert.equal(wrong.passed, 0);
});

test('the extra-NPI file joins on enrollment ID', async () => {
  const { npis } = await readChowNpis(fx('chow-npis-2026.09.29-rows.csv'), { release: '2026-09-29' });
  assert.equal(npis.length, 3);
  assert.deepEqual(npis.map((n) => n.enrollment_id), ['O20041122000535', 'O20050112001172', 'O20050112001172']);
});

test('windows: the sale quarter is left out; four whole quarters either side', () => {
  assert.equal(quarterOf('2025-06-01'), '2025Q2');
  assert.equal(shiftQuarter('2025Q1', -1), '2024Q4');
  const w = saleWindows('2025-06-01');
  assert.deepEqual(w.before.quarters, ['2024Q2', '2024Q3', '2024Q4', '2025Q1']);
  assert.deepEqual(w.after.quarters, ['2025Q3', '2025Q4', '2026Q1', '2026Q2']);
  assert.equal(w.before.first_day, '2024-04-01');
  assert.equal(w.after.last_day, '2026-06-30');
});

function beforeAfterInputs() {
  const j = JSON.parse(readFileSync(fx('before-after-inputs.json'), 'utf8'));
  return { ...j, releaseHomes: new Map(j.releaseHomes) };
}

async function waSales() {
  const { records } = await lane();
  return records.map((r) => r.payload).filter((p) => p.buyer_ccn === '505185');
}

test('505185 (sold 2025-06-01): staffing and inspections before and after, with an unsold Washington home beside', async () => {
  const inputs = beforeAfterInputs();
  const v = buildOwnershipChanges({ sales: await waSales(), ...inputs });
  const r = v.rows[0];
  assert.equal(r.buyer_ccn, '505185');
  assert.equal(r.state, 'WA');
  const expected = JSON.parse(readFileSync(fx('before-after-expected-505185.json'), 'utf8'));
  assert.deepEqual(r.staffing, expected.staffing);
  assert.deepEqual(r.inspections, expected.inspections);
  assert.equal(r.staffing.comparison_before.homes, 1);
  assert.equal(r.inspections.comparison_before.homes, 1);
});

test('a comparison home whose own staffing window is incomplete is left out and counted, never pooled', async () => {
  const r = buildOwnershipChanges({ sales: await waSales(), ...beforeAfterInputs() }).rows[0];
  // 505442 has only 3 of the 4 after-window quarters in the real PBJ rows.
  assert.equal(r.staffing.comparison_after.status, 'no_comparison_rows');
  assert.equal(r.staffing.comparison_after.homes_left_out_incomplete, 1);
  assert.equal(r.staffing.comparison_after.total_nurse_hours_per_resident_day, undefined);
  assert.equal(r.staffing.comparison_before.homes_left_out_incomplete, 0);
});

test('the inspection comparison population comes from Provider Information, not from having a citation', async () => {
  const pi = await readProviderInfo(fx('provider-info-nov2026-rows.csv'));
  assert.deepEqual(pi.releases, ['2026-11-01']);
  assert.deepEqual([...pi.homes.entries()], [['345001', 'NC'], ['505185', 'WA'], ['505442', 'WA']]);
  // 345001 has survey rows but no health citation in the Nov 2026 release; it is still a home.
  const cites = new Set(beforeAfterInputs().citations.map((c) => c.ccn));
  assert.equal(cites.has('345001'), false);
  const r = buildOwnershipChanges({ sales: await waSales(), ...beforeAfterInputs(), releaseHomes: pi.homes }).rows[0];
  assert.equal(r.state_source, 'cms_release_provider_information');
  assert.equal(r.inspections.comparison_before.homes, 1);
});

test('a window the release does not cover says so; it is never shown as zero', async () => {
  const inputs = beforeAfterInputs();
  const sales = (await lane()).records.map((r) => r.payload).filter((p) => p.buyer_ccn === '435039');
  const r = buildOwnershipChanges({ sales, ...inputs }).rows[0];
  assert.equal(r.inspections.before.status, 'not_covered_by_this_release');
  assert.equal(r.inspections.before.health_citations, undefined);
  assert.equal(r.staffing.before.status, 'incomplete');
});

test('a home with a row in the change-of-ownership file is never in the comparison', async () => {
  const inputs = beforeAfterInputs();
  const sales = await waSales();
  const sold505442 = [...sales, { ...sales[0], buyer_ccn: '505442', seller_ccn: '505442', buyer_enrollment_id: 'X' }];
  const r = buildOwnershipChanges({ sales: sold505442, ...inputs }).rows.find((x) => x.buyer_ccn === '505185');
  assert.equal(r.staffing.comparison_before.status, 'no_comparison_rows');
  assert.equal(r.inspections.comparison_before.homes, 0);
});

test('same inputs give byte-identical output; no score, rank or causal wording', async () => {
  const inputs = beforeAfterInputs();
  const a = JSON.stringify(buildOwnershipChanges({ sales: await waSales(), ...inputs }));
  const b = JSON.stringify(buildOwnershipChanges({ sales: await waSales(), ...beforeAfterInputs() }));
  assert.equal(a, b);
  assert.doesNotMatch(a, /score|rank|confidence|priority|worst|caused by|due to|because of/i);
});

async function moreSales() {
  const { records } = await readChowRecords(fx('chow-2026.09.29-more-rows.csv'), { release: '2026-09-29' });
  return records.map((r) => r.payload);
}
function longerInputs() {
  const j = JSON.parse(readFileSync(fx('longer-ccn-inputs.json'), 'utf8'));
  return { ...j, releaseHomes: new Map(j.releaseHomes) };
}

test('a longer CCN in the change-of-ownership file joins by its first six characters, and the rule is on the row', async () => {
  assert.deepEqual(joinCcn('505417B', new Set(['505417'])), { ccn: '505417', rule: 'first_six_characters' });
  assert.deepEqual(joinCcn('505185', new Set(['505185'])), { ccn: '505185', rule: 'as_written' });
  assert.deepEqual(joinCcn('155857', new Set(['505417'])), { ccn: '155857', rule: 'not_found_in_these_files' });
  const sale = (await moreSales()).filter((p) => p.buyer_ccn === '505417B');
  const r = buildOwnershipChanges({ sales: sale, ...longerInputs(), zipChecks: new Map([['505417B', 'same_zip']]) }).rows[0];
  assert.equal(r.buyer_ccn, '505417B');
  assert.equal(r.joined_ccn, '505417');
  assert.equal(r.ccn_join, 'first_six_characters');
  assert.equal(r.longer_ccn_zip_check, 'same_zip');
  assert.equal(r.state, 'WA');
  // Sold 2024-10-01: staffing 2023Q4-2024Q3 and 2025Q1-2025Q4 from 505417's real PBJ rows.
  assert.equal(r.staffing.before.status, 'complete');
  assert.equal(r.staffing.after.status, 'complete');
});

test('the six-character home of a longer CCN is never in the unsold comparison', async () => {
  const sale = (await moreSales()).filter((p) => p.buyer_ccn === '505417B');
  const r = buildOwnershipChanges({ sales: sale, ...longerInputs() }).rows[0];
  assert.equal(r.staffing.comparison_before.status, 'no_comparison_rows');
  assert.equal(r.staffing.comparison_before.homes_left_out_incomplete, 0);
});

test('a home the release does not hold says so; it is never shown as covered with zeros', async () => {
  const sale = (await moreSales()).filter((p) => p.buyer_ccn === '155857');
  assert.equal(sale[0].effective_date, '2025-04-01');
  const r = buildOwnershipChanges({ sales: sale, ...longerInputs() }).rows[0];
  assert.equal(r.ccn_join, 'not_found_in_these_files');
  assert.equal(r.inspections.before.status, 'home_not_in_this_release');
  assert.equal(r.inspections.after.status, 'home_not_in_this_release');
  assert.equal(r.inspections.before.health_citations, undefined);
});

test('inspections are shown only when both windows are covered; never one side alone', async () => {
  const all = [...(await lane()).records.map((x) => x.payload), ...(await moreSales())];
  const v = buildOwnershipChanges({ sales: all, ...beforeAfterInputs() });
  for (const r of v.rows) {
    const b = r.inspections.before.status === 'not_covered_by_this_release';
    const a = r.inspections.after.status === 'not_covered_by_this_release';
    assert.equal(b, a, `${r.buyer_ccn} ${r.effective_date}`);
  }
  const r = v.rows.find((x) => x.buyer_ccn === '505417B');
  assert.equal(r.inspections.after.status, 'not_covered_by_this_release');
});

test('labels: owner IDs on both sides and other changes in the span are carried, not judged', async () => {
  const sales = await waSales();
  const key = `${sales[0].buyer_enrollment_id}|${sales[0].seller_enrollment_id}`;
  const r = buildOwnershipChanges({ sales, ...beforeAfterInputs(), labels: new Map([[key, { owner_ids_on_both_sides: ['0000000000'] }]]) }).rows[0];
  assert.deepEqual(r.labels.owner_ids_on_both_sides_5pct_or_more, ['0000000000']);
  assert.deepEqual(r.labels.other_ownership_changes_in_span_this_file, []);
});

test('the key\'s known gaps travel with each row that they touch', async () => {
  const key = JSON.parse(readFileSync(new URL('../docs/keys/owner-changes/SNF_OWNERSHIP_CHANGES_KEY_v0.4.1.json', import.meta.url), 'utf8'));
  assert.ok(key.known_gaps.length >= 6);
  const r = buildOwnershipChanges({ sales: await waSales(), ...beforeAfterInputs() }).rows[0];
  const ids = gapsForRow(r, key.known_gaps);
  // 505185, sold 2025-06-01 (2025Q2): inspections covered on both sides, so the shutdown applies.
  assert.ok(ids.includes('older_chow_releases_not_read'));
  assert.ok(ids.includes('other_change_label_current_file_only'));
  assert.ok(ids.includes('federal_shutdown_fall_2025'));
  assert.ok(!ids.includes('september_2026_surveys_incomplete'));
  assert.ok(!ids.includes('pbj_2020q1_thin'));
  const wa = key.known_gaps.find((g) => g.id === 'older_chow_releases_not_read').text;
  for (const c of ['505092', '505128', '505195', '505240']) assert.ok(wa.includes(c));
});
