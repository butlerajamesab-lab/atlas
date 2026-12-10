import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { buildCmsFacilityLanes, COUNT_DEFINITIONS } from '../src/lanes/cmsFacilityLanes.js';

const fixture = JSON.parse(readFileSync(new URL('./fixtures/foundation/cms-nov2026-real-rows.json', import.meta.url), 'utf8'));
const NOV = {
  cms_health_deficiency: '2026-11-01',
  cms_fire_safety_deficiency: '2026-11-01',
  cms_penalty: '2026-11-01',
};
const run = (records, releases = NOV) => buildCmsFacilityLanes(records, { as_of: '2026-12-10', releases });
const all = () => [
  ...fixture.kg_health, ...fixture.kg_fire, ...fixture.bremerton_penalties,
  ...fixture.bremerton_complaint_citations, ...fixture.same_name_penalties.rows,
];

test('Kline Galland (505442) reads as the 2567 reports read: 35 citations, none at harm, 9 tags at exactly two surveys', () => {
  const result = run(fixture.kg_health);
  const kg = result.facilities.find((f) => f.ccn === '505442');
  assert.equal(kg.health.health_citations, 35);
  assert.equal(kg.health.harm_or_worse_citations, 0);
  assert.deepEqual(kg.health.citations_by_severity, { D: 21, E: 13, F: 1 });
  assert.equal(kg.health.tags_at_exactly_2_survey_dates, 9);
  assert.equal(kg.health.tags_at_3_or_more_survey_dates, 0);
});

test('the same citations stored again from another release are held, never counted twice (the 70-citation trap)', () => {
  const october = fixture.kg_health.map((r, i) => ({
    ...r, stream_id: 'cms_nh_health_deficiencies', offset: 900000 + i, payload: { ...r.payload, processing_date: '2026-10-01' },
  }));
  const result = run([...fixture.kg_health, ...october]);
  assert.equal(result.facilities[0].health.health_citations, 35);
  assert.equal(result.gate.lanes.cms_health_deficiency.held.other_release, 35);
});

test('a run with no release pinned admits no CMS row', () => {
  const result = run(fixture.kg_health, {});
  assert.equal(result.facilities.length, 0);
  assert.equal(result.gate.status, 'ran_nothing_admitted');
  assert.equal(result.gate.lanes.cms_health_deficiency.held.release_not_selected, 35);
});

test('lanes meet only on CCN: two homes with one listed name stay two facilities', () => {
  const result = run(fixture.same_name_penalties.rows);
  const ccns = result.facilities.map((f) => f.ccn);
  assert.deepEqual(ccns, ['255206', '265844']);
  assert.ok(result.facilities.every((f) => f.name_as_listed === fixture.same_name_penalties.name));
});

test('three lanes meet on one CCN and the complaint -> penalty pair is counted at that facility', () => {
  const result = run(all());
  const kg = result.facilities.find((f) => f.ccn === '505442');
  assert.deepEqual(kg.lanes_present, ['cms_health_deficiency', 'cms_fire_safety_deficiency']);
  assert.equal(kg.fire.fire_safety_citations, 31);
  const bt = result.facilities.find((f) => f.ccn === '505123');
  assert.deepEqual(bt.lanes_present, ['cms_health_deficiency', 'cms_penalty']);
  assert.equal(bt.penalty.penalty_rows, 3);
  assert.ok(bt.complaint_then_penalty_pairs > 0);
  assert.equal(result.pairs.counts.pairs, bt.complaint_then_penalty_pairs);
});

test('same input in any order gives the same facilities hash and gate run hash', () => {
  const a = run(all());
  const b = run(all().reverse());
  assert.equal(a.facilities_hash, b.facilities_hash);
  assert.equal(a.gate.run_hash, b.gate.run_hash);
});

test('no score, rank or confidence field anywhere in the output', () => {
  const text = JSON.stringify(run(all()));
  for (const word of ['score', 'confidence', 'rank', 'risk', 'severity_weight']) {
    assert.equal(text.toLowerCase().includes(`"${word}`), false, word);
  }
});

test('every count the facility record carries has a written definition', () => {
  const f = run(all()).facilities.find((x) => x.ccn === '505123');
  const fields = [
    ...Object.keys(f.health).filter((k) => k !== 'citations_by_severity'),
    ...Object.keys(f.fire),
    ...Object.keys(f.penalty).filter((k) => k !== 'other_penalty_types'),
    'complaint_then_penalty_pairs',
  ];
  for (const field of fields) assert.ok(COUNT_DEFINITIONS[field], field);
});

test('an empty run says nothing ran', () => {
  const result = run([]);
  assert.equal(result.gate.status, 'nothing_ran');
  assert.equal(result.nation, null);
});

test('stack rollup: a party sums only facilities it is declared to own or control; a facility counts under each of its parties', async () => {
  const { rollUpParties } = await import('../src/lanes/stackRollup.js');
  const facilities = run(all()).facilities;
  const controllers = new Map([
    ['cms_affiliation:297', new Set(['cms_provider:505123', 'cms_provider:999999'])],
    ['cms_associate:3870002991', new Set(['cms_provider:505123'])],
  ]);
  const out = rollUpParties(facilities, controllers);
  const chain = out.parties.find((p) => p.party === 'cms_affiliation:297');
  const bt = facilities.find((f) => f.ccn === '505123');
  assert.equal(chain.facilities_declared, 2);
  assert.equal(chain.facilities_with_cms_records, 1);
  assert.deepEqual(chain.facility_ccns, ['505123']);
  assert.equal(chain.fines, bt.penalty.fines);
  const owner = out.parties.find((p) => p.party === 'cms_associate:3870002991');
  assert.equal(owner.complaint_then_penalty_pairs, bt.complaint_then_penalty_pairs);
  assert.equal(JSON.stringify(out).toLowerCase().includes('"score'), false);
});
