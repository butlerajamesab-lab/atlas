import test from 'node:test';
import assert from 'node:assert/strict';
import { fetchCensusCounties, normalizeCensusCounty } from '../src/adapters/censusAcsAdapter.js';

// Yakima County as Atlas stored it from the Census Bureau's 2018-2022 release.
const headers = ['NAME', 'B01003_001E', 'B17001_002E', 'B19013_001E', 'B25077_001E', 'B23025_005E', 'B23025_002E', 'state', 'county'];
const yakima = ['Yakima County, Washington', '256143', '39239', '64910', '254700', '8499', '117489', '53', '077'];
const notOut = Object.assign(new Error('Request failed with status code 404'), { response: { status: 404 } });
const now = new Date('2026-12-28T09:00:00Z');

test('asks for the newest release first, and takes the one before when it is not out yet', async () => {
  const asked = [];
  const [signal] = await fetchCensusCounties('53', { now, httpGet: async (url) => {
    asked.push(url.match(/data\/(\d{4})\//)[1]);
    if (asked.length === 1) throw notOut;
    return { data: [headers, yakima] };
  } });
  assert.deepEqual(asked, ['2025', '2024']);
  assert.equal(signal.payload.acs_year, '2024');
  assert.equal(signal.payload.external_id, 'census_acs_2024_53077');
  assert.equal(signal.payload.population, 256143);
});

test('a refusal, or a page that is not a table, is an error and never an older year', async () => {
  let asked = 0;
  await assert.rejects(fetchCensusCounties('53', { now, httpGet: async () => { asked += 1; throw new Error('Request failed with status code 500'); } }), /census_acs: .*500/);
  await assert.rejects(fetchCensusCounties('53', { now, httpGet: async () => { asked += 1; return { data: '<html>Missing Key</html>' }; } }), /not a table of counties/);
  assert.equal(asked, 2);
  await assert.rejects(fetchCensusCounties('53', { now, httpGet: async () => { throw notOut; } }), /no five-year release found for 2023 to 2025/);
});

// The two bases are round numbers near the real ones: this row was stored without them.
test("rates use the Bureau's own bases, not everyone living there", () => {
  const { payload } = normalizeCensusCounty([...yakima, '250000', '110000'], [...headers, 'B17001_001E', 'B23025_003E'], '2022');
  assert.equal(payload.poverty_rate, 15.7);
  assert.equal(payload.unemployment_rate, 7.73);
});
