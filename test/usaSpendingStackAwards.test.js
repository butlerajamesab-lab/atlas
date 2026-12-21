import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  findUsasRecipients, fetchUsasAwardsForUei, normalizeUsasAward, usasAwardDateHold,
  ingestUsaSpendingStackAwards, USAS_AWARD_GROUPS, USAS_AWARDS_SOURCE_ID,
} from '../src/adapters/usaSpendingAdapter.js';

// Real USAspending API responses fetched 2026-12-21 (see the fixture's _note).
const FX = JSON.parse(readFileSync(new URL('./fixtures/usaspending-providence-wa.json', import.meta.url), 'utf8'));
const noSleep = async () => {};
const GRANT = FX.grant_awards.results[0];

test('recipients are kept only on an exact or punctuation-only name match, with a UEI', async () => {
  const got = await findUsasRecipients('PROVIDENCE HEALTH & SERVICES - WASHINGTON', {
    httpPost: async () => FX.recipient_search, sleep: noSleep,
  });
  assert.equal(got.read, 5);
  assert.equal(got.kept.length, 5);
  assert.ok(got.kept.every((r) => r.basis === 'exact_name' && r.uei));
  assert.equal(got.truncated, false);
});

test('other Providence entities (Oregon, Montana, the bare parent name) are not kept', async () => {
  const got = await findUsasRecipients('PROVIDENCE HEALTH & SERVICES - WASHINGTON', {
    httpPost: async () => FX.recipient_search_broad, sleep: noSleep,
  });
  const names = new Set(got.kept.map((r) => r.recipient_name));
  assert.deepEqual([...names], ['PROVIDENCE HEALTH & SERVICES-WASHINGTON']);
  assert.ok(got.kept.every((r) => r.basis === 'same_name_apart_from_punctuation'));
  for (const r of FX.recipient_search_broad.results) {
    if (/OREGON|MONTANA|FOUNDATION/.test(r.name) || r.name === 'PROVIDENCE HEALTH & SERVICES') {
      assert.ok(!got.kept.some((k) => k.recipient_name === r.name), r.name);
    }
  }
});

test('the award search asks each award group once per page, by UEI, from FY2008', async () => {
  const bodies = [];
  const got = await fetchUsasAwardsForUei('WB37MHU2NZD3', {
    httpPost: async (url, body) => { bodies.push(body); return body.filters.award_type_codes.includes('02') ? FX.grant_awards : { results: [], page_metadata: { hasNext: false } }; },
    sleep: noSleep, today: new Date('2026-12-21T00:00:00Z'), pauseMs: 0,
  });
  assert.equal(bodies.length, Object.keys(USAS_AWARD_GROUPS).length);
  assert.ok(bodies.every((b) => b.filters.recipient_search_text[0] === 'WB37MHU2NZD3'));
  assert.ok(bodies.every((b) => b.filters.time_period[0].start_date === '2007-10-01'));
  assert.equal(got.awards.length, 1);
  assert.equal(got.awards[0].group, 'grants');
  assert.equal(got.truncated, false);
});

test('an award record keeps the award as published and joins by UEI', () => {
  const s = normalizeUsasAward(GRANT, 'grants');
  assert.equal(s.signal_type, 'federal_award');
  assert.equal(s.payload.external_id, 'usas_ASST_NON_R34DK094016_075');
  assert.equal(s.payload.award_id, 'R34DK094016');
  assert.equal(s.payload.recipient_uei, 'WB37MHU2NZD3');
  assert.equal(s.payload.amount, 621355);
  assert.equal(s.payload.amount_field, 'Award Amount');
  assert.equal(s.payload.event_date, '2011-09-30');
  assert.equal(s.payload.awarding_sub_agency, 'National Institutes of Health');
  assert.equal(s.provenance.source_url, 'https://www.usaspending.gov/award/ASST_NON_R34DK094016_075');
  assert.ok(!('confidence' in s.provenance));
  assert.ok(!JSON.stringify(s).match(/score|severity|rank/i));
});

test('an award with no start date, or one dated more than a year after the fetch, is held', () => {
  const now = new Date('2026-12-21T00:00:00Z');
  assert.equal(usasAwardDateHold({ ...GRANT, 'Start Date': null }, { now }), 'source_date_missing');
  assert.equal(usasAwardDateHold({ ...GRANT, 'Start Date': 'not a date' }, { now }), 'source_date_invalid');
  assert.equal(usasAwardDateHold({ ...GRANT, 'Start Date': '3021-01-01' }, { now }), 'source_date_after_fetch');
  assert.equal(usasAwardDateHold(GRANT, { now }), null);
});

test('the queried stack name never enters the record, so re-runs keep the same identity', async () => {
  const posted = [];
  const run = (name) => ingestUsaSpendingStackAwards({
    names: [name], dryRun: false, now: new Date('2026-12-21T00:00:00Z'),
    findRecipients: async () => ({ kept: [{ uei: 'WB37MHU2NZD3', recipient_name: GRANT['Recipient Name'], basis: 'same_name_apart_from_punctuation' }], read: 1, truncated: false }),
    fetchAwards: async () => ({ awards: [{ group: 'grants', row: GRANT }], truncated: false }),
    post: async (signals) => { posted.push(signals); return { accepted: true, accepted_count: signals.length }; },
  });
  const a = await run('PROVIDENCE HEALTH & SERVICES - WASHINGTON');
  const b = await run('PROVIDENCE HEALTH & SERVICES-WASHINGTON');
  assert.equal(a.accepted, true);
  assert.equal(a.awards, 1);
  assert.equal(a.recipient_matches[0].label, 'shared_detail_not_identity');
  assert.equal(a.recipient_matches[0].queried_name, 'PROVIDENCE HEALTH & SERVICES - WASHINGTON');
  assert.equal(USAS_AWARDS_SOURCE_ID, 'usaspending_stack_awards');
  assert.ok(b.accepted);
  assert.deepEqual(posted[0], posted[1]);
  assert.ok(!JSON.stringify(posted[0]).includes('PROVIDENCE HEALTH & SERVICES - WASHINGTON'));
});

test('one UEI found under two stack names is read once, and awards are not duplicated', async () => {
  let fetches = 0;
  const got = await ingestUsaSpendingStackAwards({
    names: ['A', 'B'], dryRun: true,
    findRecipients: async () => ({ kept: [{ uei: 'WB37MHU2NZD3', recipient_name: 'X', basis: 'exact_name' }], read: 1, truncated: false }),
    fetchAwards: async () => { fetches += 1; return { awards: [{ group: 'grants', row: GRANT }, { group: 'grants', row: GRANT }], truncated: false }; },
  });
  assert.equal(fetches, 1);
  assert.equal(got.awards, 1);
  assert.equal(got.recipients_matched, 2);
  assert.deepEqual(got.record_ids, ['ASST_NON_R34DK094016_075']);
});
