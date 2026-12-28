import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fetchHudFmr } from '../src/adapters/hudHousingAdapter.js';

// HUD's own answer, read 2026-12-28.
const answer = JSON.parse(readFileSync(new URL('./fixtures/hud-fmr-wa-2026-12-28.json', import.meta.url), 'utf8'));
const hud = (change = {}) => async (path) => {
  const reply = { ...answer, ...change }[path];
  assert.ok(reply, `unexpected request: ${path}`);
  return structuredClone(reply);
};

test('every bedroom size is kept, under the fiscal year HUD names', async () => {
  const [king, yakima] = await fetchHudFmr('53', { get: hud() });
  const rents = ({ payload: p }) => [p.fmr_0br, p.fmr_1br, p.fmr_2br, p.fmr_3br, p.fmr_4br];
  assert.deepEqual(rents(yakima), [997, 1004, 1313, 1818, 2049]);
  assert.deepEqual(rents(king), [2091, 2180, 2549, 3324, 3954]);
  assert.equal(yakima.payload.fiscal_year, 2027);
  assert.equal(yakima.payload.external_id, 'hud_fmr_fy2027_5307799999');
  // Fiscal 2027 took force on October 1, 2026.
  assert.equal(yakima.timestamp, '2026-10-01T00:00:00.000Z');
});

test('ZIP code rents are kept where HUD publishes them, without the row that repeats the county', async () => {
  const [king, yakima] = await fetchHudFmr('53', { get: hud() });
  assert.deepEqual(king.payload.area_zip_rents, [
    { zip_code: '98001', fmr_0br: 2130, fmr_1br: 2220, fmr_2br: 2600, fmr_3br: 3390, fmr_4br: 4030 },
    { zip_code: '98002', fmr_0br: 1670, fmr_1br: 1740, fmr_2br: 2040, fmr_3br: 2660, fmr_4br: 3160 },
  ]);
  assert.equal(yakima.payload.area_zip_rents, null);
});

test('a renamed rent field or a missing year is an error, never a blank or a guess', async () => {
  const state = answer['statedata/WA'];
  const { 'Two-Bedroom': renamed, ...county } = state.counties[1];
  await assert.rejects(
    fetchHudFmr('53', { get: hud({ 'statedata/WA': { ...state, counties: [{ ...county, Two_Bedroom: renamed }] } }) }),
    /no Two-Bedroom rent for 5307799999/,
  );
  await assert.rejects(fetchHudFmr('53', { get: hud({ 'statedata/WA': { counties: state.counties } }) }), /names no fiscal year/);
});
