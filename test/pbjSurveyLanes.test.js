import test from 'node:test';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { readFileRecords } from '../scripts/build-cms-facility-lanes.mjs';
import { readProviderStates, readSurveyDateRecords, gatePbjFile } from '../scripts/build-pbj-survey-lanes.mjs';
import { canonicalPbjHeaders, pbjWorkDate } from '../src/adapters/cmsPbjAdapter.js';
import { buildSurveyEvents, SQC_TAGS } from '../src/lanes/surveyEvents.js';
import { finishPbjRows } from '../src/lanes/pbjStaffing.js';
import { laneForStream, LANE_REGISTRY_VERSION } from '../src/foundation/laneRegistry.js';

// Real rows cut from the CMS files (no invented text):
//   PBJ_dailynursestaffing_CY2026Q2.csv (all 91 days of CCN 505004),
//   the first two data rows of the 2017 Q1, 2017 Q2 and 2021 Q4 files,
//   NH_SurveyDates_Nov2026.csv (sha256 d3dc2d29...), NH_HealthCitations
//   Nov 2026 (sha256 3453fd86...) and NH_ProviderInfo Nov 2026
//   (sha256 7f7cbd6f...), rows for CCNs 145419, 505093 and 505442.
const fx = (name) => fileURLToPath(new URL(`./fixtures/pbj-survey/${name}`, import.meta.url));
const NOV = { cms_survey_event: '2026-11-01', cms_health_deficiency: '2026-11-01' };

async function surveyRun(releases = NOV) {
  const stateByCcn = await readProviderStates(fx('providers-nov2026.csv'));
  const records = [
    ...(await readSurveyDateRecords(fx('survey-dates-nov2026.csv'), { stateByCcn, stateSource: 'providers-nov2026.csv', sha: 'test' })),
    ...(await readFileRecords('health', fx('health-citations-nov2026.csv'))),
  ];
  return buildSurveyEvents(records, { as_of: '2026-12-18', releases });
}

test('both new lanes are registered with a declared date, place, key and CCN join', () => {
  assert.ok(['1.2.0', '1.3.0', '1.4.0', '1.5.0', '1.6.0', '1.7.0', '1.8.0', '1.9.0', '1.10.0'].includes(LANE_REGISTRY_VERSION));
  const pbj = laneForStream('cms_pbj_daily_nurse_staffing_national');
  assert.deepEqual(pbj.key_fields, ['cms_certification_number_ccn', 'work_date']);
  assert.deepEqual(pbj.joinable_ids, ['cms_certification_number_ccn']);
  const survey = laneForStream('cms_nh_survey_dates_national');
  assert.deepEqual(survey.key_fields, ['cms_certification_number_ccn', 'survey_date', 'type_of_survey']);
  assert.equal(survey.release_field, 'processing_date');
});

test('488.414 candidate: 145419 shows SQC on all three standard surveys, as the CMS files read', async () => {
  const r = await surveyRun();
  const h = r.homes.find((x) => x.ccn === '145419');
  assert.deepEqual(h.last_three_standard_surveys, ['2024-03-14', '2025-02-03', '2026-03-29']);
  assert.equal(h.sqc_each, 'YYY');
  assert.deepEqual(h.sqc_tags, { '2024-03-14': ['F607/F'], '2025-02-03': ['F565/F', 'F695/J'], '2026-03-29': ['F607/F'] });
  assert.equal(h.status, 'candidate');
});

test('a clean survey counts as a no: 505093 reads YYn (newest standard survey had no SQC citation)', async () => {
  const r = await surveyRun();
  const h = r.homes.find((x) => x.ccn === '505093');
  assert.equal(h.sqc_each, 'YYn');
  assert.equal(h.sqc_on_all_three, false);
  assert.deepEqual(h.sqc_tags['2026-06-01'], []);
  assert.deepEqual(r.by_state.WA.sqc_each_patterns, { YYn: 1, nnn: 1 });
});

test('505442 (an ordinary row): three standard surveys, none with SQC, and every survey type counted', async () => {
  const r = await surveyRun();
  const h = r.homes.find((x) => x.ccn === '505442');
  assert.equal(h.sqc_each, 'nnn');
  assert.deepEqual(h.surveys_by_type, { 'Fire Safety Standard': 3, 'Health Complaint': 1, 'Health Standard': 3 });
});

test('the tag list is the 48 asterisked CMS tags; F884 and F684 are not in it', () => {
  assert.equal(SQC_TAGS.length, 48);
  assert.ok(!SQC_TAGS.includes('F884'));
  assert.ok(!SQC_TAGS.includes('F684'));
});

test('with no release pinned nothing is admitted and nothing is checked', async () => {
  const r = await surveyRun({});
  assert.equal(r.gate.status, 'ran_nothing_admitted');
  assert.equal(r.homes.length, 0);
});

test('the same input gives the same run hash', async () => {
  assert.equal((await surveyRun()).run_hash, (await surveyRun()).run_hash);
});

test('PBJ 505004, 2026 Q2: 91 days, and hours per resident day equal CMS reported values', async () => {
  const acc = new Map();
  const receipt = await gatePbjFile(fx('pbj-2026Q2-505004.csv'), { asOf: '2026-12-18', acc });
  assert.equal(receipt.rows, 91);
  assert.equal(receipt.admitted, 91);
  assert.deepEqual(receipt.header_check.unknown_columns, []);
  const [row] = finishPbjRows(acc);
  assert.equal(row.quarter, '2026Q2');
  assert.equal(row.first_day, '2026-04-01');
  assert.equal(row.last_day, '2026-06-30');
  // CMS Provider Information Nov 2026 for 505004: Reported Total Nurse
  // Staffing HPRD 4.25694, RN 0.63902 (rounded here to 4 decimals).
  assert.equal(row.total_nurse_hours_per_resident_day, 4.2569);
  assert.equal(row.rn_hours_per_resident_day, 0.639);
  assert.equal(row.days_with_zero_rn_hours, 0);
});

test('PBJ header spellings from 2017 and 2021 all map; none is silently dropped', () => {
  const q1 = canonicalPbjHeaders(['provnum', 'provname', 'city', 'state', 'county_name', 'county_fips', 'cy_qtr', 'workdate', 'mdscensus', 'hrs_rn_donadmin', 'hrs_rndon_emp', 'hrs_rndon_ctr', 'hrs_rnadmin', 'hrs_rnadmin_emp', 'hrs_rnadmin_ctr', 'hrs_rn', 'hrs_rn_emp', 'hrs_rn_ctr', 'hrs_lpn_admin', 'hrs_lpnadmin_emp', 'hrs_lpnadmin_ctr', 'hrs_lpn', 'hrs_lpn_emp', 'hrs_lpn_ctr', 'hrs_cna', 'hrs_cna_emp', 'hrs_cna_ctr', 'hrs_na_trn', 'hrs_natrn_emp', 'hrs_natrn_ctr', 'hrs_medaide', 'hrs_medaide_emp', 'hrs_medaide_ctr']);
  assert.deepEqual(q1.unknown_columns, []);
  assert.equal(q1.index.hrs_rndon, 9);
  assert.throws(() => canonicalPbjHeaders(['provnum', 'state']), /cms_pbj_header_missing/);
  assert.equal(pbjWorkDate('20170101'), '2017-01-01');
  assert.equal(pbjWorkDate('2017/01/01'), '2017/01/01');
});

test('PBJ real file heads: 2017 Q2 carries two RN-DON columns (first wins, other reported), 2021 Q4 an incomplete flag', async () => {
  const acc = new Map();
  const q2 = await gatePbjFile(fx('pbj-2017Q2-head.csv'), { asOf: '2026-12-18', acc });
  assert.deepEqual(q2.header_check.duplicate_columns, ['hrs_rn_donadmin']);
  assert.deepEqual(q2.header_check.absent_fields, ['hrs_medaide_ctr']);
  assert.equal(q2.admitted, 2);
  const q4 = await gatePbjFile(fx('pbj-2021Q4-head.csv'), { asOf: '2026-12-18', acc: new Map() });
  assert.deepEqual(q4.header_check.unknown_columns, []);
  assert.equal(q4.admitted, 2);
  const q1 = await gatePbjFile(fx('pbj-2017Q1-head.csv'), { asOf: '2026-12-18', acc: new Map() });
  assert.equal(q1.admitted, 2);
});

test('the SQC check does not run when the citation release differs: no pattern, never a false "clean"', async () => {
  const r = await surveyRun({ cms_survey_event: '2026-11-01', cms_health_deficiency: '2026-10-01' });
  assert.equal(r.sqc_check.ran, false);
  assert.match(r.sqc_check.reason, /releases differ/);
  const h = r.homes.find((x) => x.ccn === '145419');
  assert.equal(h.sqc_each, null);
  assert.equal(h.sqc_on_all_three, false);
  assert.equal(r.national.homes_checked, 0);
  const unpinned = await surveyRun({ cms_survey_event: '2026-11-01' });
  assert.equal(unpinned.sqc_check.ran, false);
});

test('a PBJ day with blank cells is left out of every sum, never counted as zero RN hours', async () => {
  const { readFileSync, writeFileSync, mkdtempSync } = await import('node:fs');
  const { join } = await import('node:path');
  const { tmpdir } = await import('node:os');
  // Real 505004 rows; on the first data row the census and RN cells are
  // emptied to stand for a blank in the file (values removed, nothing added).
  const lines = readFileSync(fx('pbj-2026Q2-505004.csv'), 'utf8').trim().split('\n');
  const cells = lines[1].split(',');
  for (const i of [8, 9, 12, 15]) cells[i] = '';
  const dir = mkdtempSync(join(tmpdir(), 'pbj-'));
  const path = join(dir, 'blank.csv');
  writeFileSync(path, [lines[0], cells.join(','), lines[2]].join('\n'));
  const acc = new Map();
  await gatePbjFile(path, { asOf: '2026-12-18', acc });
  const [row] = finishPbjRows(acc);
  assert.equal(row.days_reported, 2);
  assert.equal(row.days_summed, 1);
  assert.equal(row.days_with_blank_cells, 1);
  assert.equal(row.days_with_zero_rn_hours, 0);
});
