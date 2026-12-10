// Linked pair tests on real CMS records only: the Washington rows of
// NH_Penalties_Nov2026.csv and the Washington complaint-deficiency rows
// (plus every row for CCNs 505004, 505009, 505010) of
// NH_HealthCitations_Nov2026.csv. Expected counts were computed by a
// separate Python pass over the same files (see the fixtures README).
import assert from 'node:assert/strict';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { readCmsSignals } from '../scripts/build-company-stack.mjs';
import { buildComplaintPenaltyPairs, parseSourceDate, LINKED_PAIR_DEFINITION } from '../src/stack/linkedPairs.js';

const path = (name) => fileURLToPath(new URL(`./fixtures/company-stack/cms/${name}`, import.meta.url));

const events = (async () => [
  ...await readCmsSignals('health', path('wa_nh_health_citations_nov2026.csv')),
  ...await readCmsSignals('penalties', path('wa_nh_penalties_nov2026.csv')),
])();

test('Washington: 224 of 238 penalties follow a complaint finding at the same facility within the declared window', async () => {
  const result = buildComplaintPenaltyPairs(await events, { asOf: '2026-12-10' });
  assert.equal(result.counts.penalties_seen, 238);
  assert.equal(result.counts.complaint_deficiencies_seen, 2456);
  assert.equal(result.counts.pairs, 224);
  assert.equal(result.counts.penalties_without_complaint_in_window, 14);
  assert.equal(new Set(result.pairs.map((p) => p.entity)).size, 110);
  assert.equal(result.counts.held, 0);
});

test('a pair states what it does not establish, carries no score and is ordered in time', async () => {
  const { pairs } = buildComplaintPenaltyPairs(await events, { asOf: '2026-12-10' });
  for (const pair of pairs) {
    assert.equal(pair.proof_rung, 3);
    assert.equal(pair.wording, 'following');
    assert.ok(pair.not_established.length > 0);
    assert.equal(pair.window_basis, LINKED_PAIR_DEFINITION.window_basis);
    assert.ok(pair.complaint_survey.survey_date <= pair.penalty.penalty_date);
    assert.ok(pair.days_between >= 0 && pair.days_between <= 365);
    assert.ok(!('score' in pair) && !('confidence' in pair) && !('severity' in pair));
  }
});

test('non-complaint deficiencies never form a pair', async () => {
  const all = await events;
  const onlyStandard = all.filter((e) => e.signal_type !== 'cms_nursing_home_health_deficiency' || e.payload.complaint_deficiency !== 'Y');
  const result = buildComplaintPenaltyPairs(onlyStandard, { asOf: '2026-12-10' });
  assert.equal(result.counts.pairs, 0);
});

test('a penalty dated after as_of, or not a real calendar date, is held with a reason', async () => {
  const all = await events;
  const result = buildComplaintPenaltyPairs(all, { asOf: '2025-01-01' });
  assert.ok(result.holds.some((h) => h.reason === 'penalty_date_after_as_of'));
  assert.equal(result.counts.pairs + result.counts.penalties_without_complaint_in_window + result.holds.filter((h) => h.reason.startsWith('penalty')).length, 238);
  assert.equal(parseSourceDate('3021-05-01') !== null, true);
  assert.equal(parseSourceDate('2026-02-30'), null);
  assert.equal(parseSourceDate('02/06/2024'), null);
});

test('same input gives the same output hash', async () => {
  const all = await events;
  const a = buildComplaintPenaltyPairs(all, { asOf: '2026-12-10' });
  const b = buildComplaintPenaltyPairs([...all].reverse(), { asOf: '2026-12-10' });
  assert.equal(a.output_hash, b.output_hash);
});

test('every event reference names the exact file it came from', async () => {
  const { pairs } = buildComplaintPenaltyPairs(await events, { asOf: '2026-12-10' });
  const penaltyStream = 'file:penalties:281ca74fa1c49c85e7157acbc94e546d2ac48c7325c247f79458c1a113780f0e';
  const citationStream = 'file:health:0cc5deec379a5fc1365bfdeb44e017718c7a98f7f4122e567ab1b740f4c3d7a9';
  for (const pair of pairs) {
    assert.equal(pair.penalty.ref.stream_id, penaltyStream);
    for (const ref of pair.complaint_survey.deficiency_refs) assert.equal(ref.stream_id, citationStream);
  }
});
