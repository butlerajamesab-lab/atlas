import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ingestCmsProviderInfoSignals, PROVIDER_FIELDS } from '../src/adapters/cmsNursingHomeAdapter.js';

// Four rows of Medicare's November 2026 file, as printed.
const { release, rows } = JSON.parse(readFileSync(new URL('./fixtures/cms-provider-info-nov2026.json', import.meta.url), 'utf8'));

// Answers the way Medicare's data service does: the state condition, the page
// and only the fields asked for.
function medicare(list = rows) {
  const asked = [];
  const httpGet = async (url) => {
    const q = new URL(url).searchParams;
    asked.push(q);
    const state = q.get('conditions[0][value]');
    const inScope = list.filter((row) => (q.get('conditions[0][operator]') === '=' ? row.state === state : row.state !== state));
    const fields = [...q.entries()].filter(([name]) => name.startsWith('properties')).map(([, field]) => field);
    const from = Number(q.get('offset'));
    return {
      count: inScope.length,
      results: inScope.slice(from, from + Number(q.get('limit'))).map((row) => Object.fromEntries(fields.map((field) => [field, row[field]]))),
    };
  };
  return { httpGet, asked };
}
async function run(options = {}, source = medicare()) {
  const stored = [];
  const post = async (batch) => {
    stored.push(...batch.signals.map((signal) => ({ ...signal, jurisdictionId: batch.jurisdictionId })));
    return { accepted: true, status: 'completed', ingested_count: batch.signals.length };
  };
  const receipt = await ingestCmsProviderInfoSignals({ httpGet: source.httpGet, countStored: async () => 0, post, sleep: async () => {}, ...options });
  return { receipt, stored, asked: source.asked };
}

test('homes outside Washington keep their phone, county and ownership-change mark', async () => {
  const { receipt, stored } = await run({ national: true });
  assert.equal(receipt.ingested_count, 2);
  assert.ok(stored.every((signal) => signal.jurisdictionId === 'us_federal'));
  const { payload } = stored.find((signal) => signal.payload.cms_certification_number_ccn === '015014');
  assert.equal(payload.telephone_number, '2058330146');
  assert.equal(payload.countyparish, 'Jefferson');
  assert.equal(payload.provider_changed_ownership_in_last_12_months, 'Y');
});

test('Washington is stored in its own stream, with the same fields', async () => {
  const [washington, others] = [await run(), await run({ national: true })];
  assert.deepEqual(washington.stored.map((signal) => signal.payload.state), ['WA', 'WA']);
  assert.ok(others.stored.every((signal) => signal.payload.state !== 'WA'));
  assert.deepEqual(Object.keys(washington.stored[0].payload), Object.keys(others.stored[0].payload));
  assert.equal(washington.stored.find((signal) => signal.payload.cms_certification_number_ccn === '505283').payload.telephone_number, '5097582523');
});

test('no star rating or Medicare score is asked for', () => {
  assert.deepEqual(PROVIDER_FIELDS.filter((field) => /_rating$|score|casemix|adjusted|high_performing/.test(field)), []);
});

test('a release that is fully stored is not read again; one that is partly stored is finished', async () => {
  const held = await run({ national: true, countStored: async (streamId, day) => {
    assert.deepEqual([streamId, day], ['cms_nh_provider_info_national', release]);
    return 2;
  } });
  assert.equal(held.asked.length, 1);
  assert.match(held.receipt.nothing_new, /2026-11-01 release is already stored for all 2 homes/);
  assert.equal((await run({ national: true, countStored: async () => 1 })).stored.length, 2);
});

test('a short read or a release that changes partway is an error', async () => {
  const twice = medicare([rows[1], rows[1]]);
  await assert.rejects(run({ national: true }, twice), /lists 2 homes and 1 were read/);
  const mixed = medicare([rows[1], { ...rows[2], processing_date: '2027-01-01' }]);
  await assert.rejects(run({ national: true }, mixed), /cms_nh_release_changed/);
});
