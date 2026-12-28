import test from 'node:test';
import assert from 'node:assert/strict';
import { ingestBlsSignals, normalizeBlsSeries, WA_SERIES } from '../src/adapters/blsEmploymentAdapter.js';

// The Seattle area's rate for January 2023, as Atlas stored it from BLS.
const january = { year: '2023', period: 'M01', periodName: 'January', value: '4.0', footnotes: [{}] };
const bls = (missing = []) => {
  const asked = [];
  return { asked, httpPost: async (_url, body) => {
    asked.push(body);
    return { data: { status: 'REQUEST_SUCCEEDED', message: [], Results: { series: body.seriesid.map((seriesID) => ({ seriesID, data: missing.includes(seriesID) ? [] : [january] })).reverse() } } };
  } };
};

test('asks for the state, the Seattle area and all 39 counties, 25 at a time, up to this year', async () => {
  const source = bls();
  let sent;
  const receipt = await ingestBlsSignals({ httpPost: source.httpPost, post: async ({ signals }) => { sent = signals; return { accepted: true }; } });
  assert.deepEqual(source.asked.map((body) => body.seriesid.length), [25, 17]);
  assert.ok(source.asked.every((body) => body.endyear === String(new Date().getUTCFullYear())));
  assert.equal(receipt.source_count, 42);
  assert.equal(new Set(sent.map((signal) => signal.spacetime.county_fips).filter(Boolean)).size, 39);
  // The answer comes back in another order; each figure keeps its own series.
  for (const { payload } of sent) assert.equal(WA_SERIES[payload.series_name], payload.series_id);
});

test('a series that returns nothing fails the run, after the rest is stored', async () => {
  let stored = 0;
  await assert.rejects(ingestBlsSignals({ httpPost: bls(['LAUCN530330000000003']).httpPost, post: async ({ signals }) => { stored = signals.length; return { accepted: true }; } }), /no figures for LAUCN530330000000003/);
  assert.equal(stored, 41);
});

test('a month without a figure stays blank, a preliminary one is marked, and the yearly average is not a month', () => {
  const signals = normalizeBlsSeries('LAUCN530330000000003', 'County_53033_unemployment', [
    january, { ...january, value: '-' }, { ...january, footnotes: [{ code: 'P', text: 'Preliminary.' }] }, { ...january, period: 'M13', periodName: 'Annual' },
  ]);
  assert.deepEqual(signals.map(({ payload }) => [payload.value, payload.preliminary]), [[4, false], [null, false], [4, true]]);
  assert.deepEqual(signals[1].not_stated_by_source, ['value']);
  assert.equal(signals[0].spacetime.region, 'us_county_53033');
});
