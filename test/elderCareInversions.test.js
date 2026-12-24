import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runGate } from '../src/foundation/gate.js';
import { findInversions, inversionInputsFromGate, addMonths, INVERSION_DEFINITIONS, assertCountUnit, COUNT_UNITS } from '../src/lanes/elderCareInversions.js';

const fx = JSON.parse(readFileSync(new URL('./fixtures/foundation/cms-nov2026-inversion-rows.json', import.meta.url), 'utf8'));
const RELEASES = { cms_health_deficiency: '2026-11-01', cms_penalty: '2026-11-01' };

function run(health = fx.health, pens = fx.penalties) {
  const records = [...health, ...pens];
  const gate = runGate(records, { as_of: '2026-12-10', releases: RELEASES });
  const { citations, penalties } = inversionInputsFromGate(records, gate);
  const providers = new Map(Object.entries(fx.providers));
  return findInversions({ providers, citations, penalties, releaseDate: '2026-11-01' });
}
const finding = (r, id) => r.findings.find((f) => f.definition_id === `atlas.inversion.${id}`);
const ccns = (f) => f.items.map((i) => i.ccn);

test('calendar months: 15 months after a date, clamped to month end', () => {
  assert.equal(addMonths('2025-07-23', 15), '2026-10-23');
  assert.equal(addMonths('2024-11-30', 15), '2026-02-28');
  assert.equal(addMonths('2026-11-01', -36), '2023-11-01');
});

test('a home whose last standard survey is from 2019 is overdue, with the days stated', () => {
  const f = finding(run(), 'standard_survey_overdue');
  const al = f.items.find((i) => i.ccn === '015433');
  assert.equal(al.last_standard_survey, '2019-10-03');
  assert.equal(al.fifteen_months_after, '2021-01-03');
  assert.ok(al.days_past_due_at_newest_survey_in_release > 2000);
});

test('15-month gap between the last two standard surveys is found (505004: 2025-03-27 to 2026-07-02)', () => {
  const item = finding(run(), 'standard_survey_gap_over_15_months').items.find((i) => i.ccn === '505004');
  assert.deepEqual([item.previous_standard_survey, item.last_standard_survey, item.days_between], ['2025-03-27', '2026-07-02', 462]);
});

test('five-star home with an immediate-jeopardy citation in a rated cycle (045201)', () => {
  assert.ok(ccns(finding(run(), 'top_rating_with_immediate_jeopardy')).includes('045201'));
});

test('same category at consecutive standard surveys, then a lower fine (505017), with both fines referenced', () => {
  const item = finding(run(), 'repeat_grouping_then_lower_fine').items.find((i) => i.ccn === '505017');
  assert.ok(item.later_fine.fine_amount < item.earlier_fine.fine_amount);
  assert.ok(item.categories_cited_at_both.length > 0);
  assert.ok(item.earlier_fine.ref.stream_id && item.later_fine.ref.stream_id);
});

test('harm-level citation in window with no penalty on record (505126), and it disappears once a penalty exists', () => {
  assert.ok(ccns(finding(run(), 'harm_without_penalty_in_window')).includes('505126'));
  const withPenalty = [...fx.penalties, { ...fx.penalties[0], offset: 999999, payload: { ...fx.penalties[0].payload, cms_certification_number_ccn: '505126', fine_id: 'x' } }];
  assert.equal(ccns(finding(run(fx.health, withPenalty), 'harm_without_penalty_in_window')).includes('505126'), false);
});

test('every finding carries its domains and an unproven list; law findings quote their regulation', () => {
  for (const f of run().findings) {
    assert.ok(f.domains.length >= 1);
    assert.ok(Array.isArray(f.unproven) && f.unproven.length >= 1, f.definition_id);
    if (f.domains.includes('law_text')) assert.ok(f.law.cite && f.law.quote.length && f.law.source_url);
  }
  assert.equal(Object.keys(INVERSION_DEFINITIONS).length, run().findings.length);
});

test('a single-domain finding is shown, not dropped', () => {
  const single = run().findings.filter((f) => f.domains.length === 1 && f.count > 0);
  assert.ok(single.length >= 2);
});

test('no score, rank or confidence field', () => {
  const t = JSON.stringify(run()).toLowerCase();
  for (const w of ['score', 'confidence', '"rank', 'risk']) assert.equal(t.includes(w), false, w);
});

test('same input, any order: same findings hash', () => {
  const a = run();
  const b = run([...fx.health].reverse(), [...fx.penalties].reverse());
  assert.equal(a.findings_hash, b.findings_hash);
});

test('count is distinct homes; survey pairs are stated as items, never as the count', () => {
  for (const f of run().findings) {
    const key = f.count_unit === 'jurisdictions' ? 'state' : 'ccn';
    assert.equal(f.count, new Set(f.items.map((i) => i[key])).size, f.definition_id);
    assert.equal(Object.values(f.by_state).reduce((a, b) => a + b, 0), f.count, f.definition_id);
    assert.equal(f.item_count, f.items.length);
  }
  assert.equal(finding(run(), 'repeat_grouping_then_lower_fine').item_unit, 'survey_pairs');
});

test('the build check fails a finding that counts pairs as homes', () => {
  const pairs = [{ ccn: '505017', state: 'WA' }, { ccn: '505017', state: 'WA' }];
  const bad = { definition_id: 'atlas.inversion.x', count: 2, count_unit: 'homes', item_count: 2, item_unit: 'homes', by_state: { WA: 2 }, items: pairs };
  assert.throws(() => assertCountUnit(bad, COUNT_UNITS.default), /count_unit_mismatch/);
  const good = { ...bad, count: 1, item_unit: 'survey_pairs', by_state: { WA: 1 } };
  assert.doesNotThrow(() => assertCountUnit(good, COUNT_UNITS.repeat_grouping_then_lower_fine));
});

test('immediate jeopardy: the clause carries its own condition, and no removal date is claimed', () => {
  const f = finding(run(), 'immediate_jeopardy_still_certified');
  assert.ok(f.count > 0);
  assert.ok(f.law.quote.some((q) => q.endsWith('if the immediate jeopardy has not been removed.')));
  assert.match(f.label, /removal dates not checked/);
  assert.match(f.label, /only if the jeopardy has not been removed/);
  assert.doesNotMatch(f.label, /still certified/);
  assert.ok(f.unproven.some((u) => u.startsWith('whether and when the jeopardy was removed')));
});
