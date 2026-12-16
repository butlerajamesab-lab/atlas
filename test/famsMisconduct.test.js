// FAMS misconduct lane, graded against the answer key written before
// the lane code (docs/keys/tsa-fams-misconduct-2002-2012.key.json,
// commit bb7cdd4). Real data only: the committed extract of the TSA
// release. Totals over the whole file are rebuilt from admitted rows
// plus the held rows the report shows beside them.

import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { buildFamsLane, famsRecords, OVERSIGHT, PINNED_SOURCE_SHA256 } from '../src/lanes/famsMisconduct.js';
import { runGate } from '../src/foundation/gate.js';

const key = JSON.parse(readFileSync(new URL('../docs/keys/tsa-fams-misconduct-2002-2012.key.json', import.meta.url)));
const extract = JSON.parse(readFileSync(new URL('../docs/lanes/tsa-fams-misconduct-2002-2012.rows.json', import.meta.url)));
const AS_OF = '2026-12-16';
const report = buildFamsLane(extract, { as_of: AS_OF });
const held = report.gate.held_rows;
const fold = (v) => (v === null || v === undefined ? '' : String(v).trim().toUpperCase());

test('the extract is the pinned TSA release, and every row is accounted for', () => {
  assert.equal(extract.source.sha256, key.frozen_inputs_sha256['FAMS Misconduct Database.xlsx']);
  assert.equal(extract.source.sha256, PINNED_SOURCE_SHA256);
  assert.equal(report.gate.records_in, key.expected_totals.rows);
  assert.equal(report.gate.admitted + report.gate.held, key.expected_totals.rows);
});

test('gate: no row gets a state; blank-office rows are held and shown', () => {
  assert.equal(report.gate.lanes.tsa_fams_misconduct_case.admitted_without_place, key.expected_gate.admitted_without_place);
  assert.equal(report.gate.lanes.tsa_fams_misconduct_case.held.record_key_incomplete, key.expected_gate.held_record_key_incomplete);
  const gate = runGate(famsRecords(extract), { as_of: AS_OF });
  assert.equal(gate.admitted.filter((a) => a.place !== null).length, key.expected_gate.admitted_with_a_state);
  assert.ok(gate.admitted.every((a) => typeof a.place_not_declared === 'string' && a.place_not_declared.length > 0));
  assert.equal(held.length, key.expected_totals.rows_with_blank_office);
  assert.ok(held.every((h) => h.detail === 'field_office' && fold(h.as_written.field_office) === ''));
});

test('dates, keys and the year column match the key', () => {
  const allDates = [report.totals.first_date_opened, report.totals.last_date_opened, ...held.map((h) => h.as_written.date_case_opened)].sort();
  assert.equal(allDates[0], key.expected_totals.first_date_opened);
  assert.equal(allDates[allDates.length - 1], key.expected_totals.last_date_opened);
  assert.equal(report.totals.year_column_disagrees_with_date, key.expected_totals.year_column_disagrees_with_date);
  assert.equal(report.gate.lanes.tsa_fams_misconduct_case.held.duplicate ?? 0, key.expected_totals.duplicate_keys_record_office_date);
});

test('cases by year (admitted + held) match the key', () => {
  const byYear = { ...report.cases_by_year };
  for (const h of held) byYear[h.as_written.date_case_opened.slice(0, 4)] = (byYear[h.as_written.date_case_opened.slice(0, 4)] ?? 0) + 1;
  assert.deepEqual(byYear, key.expected_cases_by_year);
});

test('office counts are case-folded, match the key, and carry no rate', () => {
  assert.deepEqual(report.cases_by_field_office.counts, key.expected_office_counts_after_case_fold);
  assert.ok(!('WfO' in report.cases_by_field_office.counts), 'office counted apart without case folding');
  assert.ok(report.cases_by_field_office.spellings_as_written.WFO['WfO '] > 0, 'the as-written spelling WfO is kept beside the folded count');
  const text = JSON.stringify(report.cases_by_field_office);
  assert.ok(!/rate|share|percent|rank/i.test(text.replace('these counts are not rates', '')));
});

test('outcomes for criminal arrest and criminal conduct match the key', () => {
  for (const [name, expected] of Object.entries(key.expected_allegation_outcomes_after_case_fold)) {
    const row = report.allegations.find((a) => a.folded === name.toUpperCase());
    const heldHere = held.filter((h) => fold(h.as_written.allegation) === name.toUpperCase());
    assert.equal(row.cases + heldHere.length, expected.total, name);
    const { total, ...outcomes } = expected;
    const got = { ...row.outcomes };
    for (const h of heldHere) { const g = fold(h.as_written.final_disposition).startsWith('SUSPENSION') ? 'SUSPENSION' : fold(h.as_written.final_disposition); got[g] = (got[g] ?? 0) + 1; }
    assert.deepEqual(Object.fromEntries(Object.entries(got).sort()), Object.fromEntries(Object.entries(outcomes).sort()), name);
  }
});

test('victim and death rows are labeled, not dropped', () => {
  const victim = report.allegations.find((a) => a.folded === 'VICTIM CASE');
  const death = report.allegations.find((a) => a.folded === 'DEATH');
  const heldCount = (n) => held.filter((h) => fold(h.as_written.allegation) === n).length;
  assert.equal(victim.cases + heldCount('VICTIM CASE'), key.expected_totals.victim_case_rows);
  assert.equal(death.cases + heldCount('DEATH'), key.expected_totals.death_rows);
  assert.ok(victim.not_misconduct_by_own_wording && death.not_misconduct_by_own_wording);
});

test('penalty-table window: no comparison before Sep 2011, counts match the key', () => {
  const heldBefore = held.filter((h) => h.as_written.date_case_opened < '2011-09-01').length;
  assert.equal(report.penalty_table_window.cases_opened_before_2011_09_01 + heldBefore, key.expected_totals.cases_opened_before_2011_09_01);
  assert.match(report.penalty_table_window.rule, /No case opened before 2011-09-01 is compared against a penalty table/);
  assert.ok(!JSON.stringify(report.findings).includes('exceeds the table'), 'no table comparison may appear');
});

test('two-domain finding: oversight quote and record side match the key', () => {
  const finding = report.findings.find((f) => f.finding_id === 'atlas.fams.single_allegation_record');
  assert.deepEqual(finding.domains, ['oversight_finding', 'agency_record']);
  assert.ok(finding.oversight.quote.text.includes(key.expected_two_domain_finding.oversight_side_quote));
  assert.equal(finding.oversight.quote.page, key.expected_two_domain_finding.oversight_page);
  assert.deepEqual(finding.record.allegation_columns_in_release, ['Allegation ']);
  assert.equal(finding.record.rows_with_exactly_one_allegation, finding.record.admitted_rows);
  assert.ok(finding.unproven.length >= 3);
  assert.equal(OVERSIGHT.source_sha256, '9c3a1f10c8ab69a54f884d4e89c3f83a7ce9130dedcc07fec005b6d66b4dfde1');
});

test('record pattern: criminal conduct outcomes stated as counts, labeled one domain', () => {
  const finding = report.findings.find((f) => f.finding_id === 'atlas.fams.criminal_conduct_outcomes');
  assert.equal(finding.label, 'one domain: record pattern');
  assert.equal(finding.record.ended_in_no_further_action_or_counsel, 45);
  assert.equal(finding.record.cases, 58);
});

test('no names, no scores, and the run is byte-identical', () => {
  const again = buildFamsLane(JSON.parse(JSON.stringify(extract)), { as_of: AS_OF });
  assert.equal(again.run_hash, report.run_hash);
  const text = JSON.stringify(report);
  assert.ok(!/"(score|confidence|severity|rank|priority)"/i.test(text));
});

test('a changed extract is refused, not run', () => {
  const tampered = { ...extract, source: { ...extract.source, sha256: '0'.repeat(64) } };
  assert.throws(() => buildFamsLane(tampered, { as_of: AS_OF }), /pinned release/);
});
