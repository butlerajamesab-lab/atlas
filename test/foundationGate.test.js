// Foundation gate: real Atlas rows, plus the bad-input probes that
// Field Atlas's pipeline failed on 2026-12-10 (field-atlas-check in
// the project files). Probe rows are copies of real rows with ONE
// field changed, and each test says which.

import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runGate, checkRecord, sourceCalendarDate } from '../src/foundation/gate.js';
import { normalizePlace } from '../src/foundation/places.js';
import { LANES, NOT_ADMITTED } from '../src/foundation/laneRegistry.js';

const { rows } = JSON.parse(readFileSync(new URL('./fixtures/foundation/atlas-real-rows-2026-12-10.json', import.meta.url)));
const AS_OF = '2026-12-10';
const RELEASES = { cms_health_deficiency: '2026-10-01', cms_fire_safety_deficiency: '2026-10-01', cms_penalty: '2026-10-01' };
const clone = (x) => JSON.parse(JSON.stringify(x));
const byRef = (stream, offset) => rows.find((r) => r.stream_id === stream && r.offset === offset);
const heldReason = (result, stream, offset) => result.held.find((h) => h.ref.stream_id === stream && h.ref.offset === offset)?.held ?? null;

test('real rows: each lands where the evidence says it should', () => {
  const result = runGate(rows, { as_of: AS_OF, releases: RELEASES });
  assert.equal(result.status, 'ran');
  // Kline Galland F0689 appears in the Oct and Nov CMS releases. The run reads the
  // October release (the only one the national stream has), so the November copy is held.
  assert.equal(heldReason(result, 'cms_nh_health_deficiencies', '16981'), 'other_release');
  assert.ok(result.admitted.some((a) => a.ref.offset === '7413' && a.record_key === 'cms_health_deficiency|505442|2023-08-04|F|0689'));
  // The WHD row dated year 3021 is after as_of: held, not counted.
  assert.equal(heldReason(result, 'dol_whd_violations', '49989'), 'source_date_after_as_of');
  // The synthetic "Sample Atlas Financial Services" CFPB row has no complaint id or date.
  assert.equal(heldReason(result, 'cfpb_complaints', '0'), 'record_key_incomplete');
  // ProPublica is not an admitted lane (dates stamped at ingest).
  assert.equal(heldReason(result, 'pro_publica', '1778372879521223'), 'lane_not_admitted');
  // Chicago writes "Illinois" in its state field; the lane's declared place is IL.
  assert.ok(result.admitted.some((a) => a.lane_id === 'municipal_311_chicago' && a.place === 'IL'));
  // This early CFPB row (May 2026) was stored without the consumer's state:
  // held for no place, not assigned one. (54 CFPB rows lack the field.)
  assert.equal(heldReason(result, 'cfpb_complaints', '1778372879521173'), 'no_place');
  assert.equal(result.admitted_count + result.held_count, rows.length);
});

test('probe: same input twice, and in reverse order, gives the identical run hash', () => {
  const a = runGate(clone(rows), { as_of: AS_OF, releases: RELEASES });
  const b = runGate(clone(rows), { as_of: AS_OF, releases: RELEASES });
  const c = runGate(clone(rows).reverse(), { as_of: AS_OF, releases: RELEASES });
  assert.equal(a.run_hash, b.run_hash);
  assert.equal(a.run_hash, c.run_hash);
});

test('probe: a stream nobody registered is held, not accepted', () => {
  const row = clone(byRef('osha_inspections', '0'));
  row.stream_id = 'osha_inspections_unregistered_copy'; // changed: stream_id only
  const result = runGate([row], { as_of: AS_OF, releases: RELEASES });
  assert.equal(result.held[0].held, 'source_not_registered');
  assert.equal(result.status, 'ran_nothing_admitted');
});

test('probe: an event dated after the run date is held', () => {
  const row = clone(byRef('osha_inspections', '0'));
  row.payload.open_date = '2031-01-01T00:00:00'; // changed: open_date only
  assert.equal(runGate([row], { as_of: AS_OF, releases: RELEASES }).held[0].held, 'source_date_after_as_of');
});

test('probe: a place outside the national registry is held, never guessed', () => {
  const row = clone(byRef('osha_inspections', '0'));
  row.payload.state = 'ZZ'; // changed: state only
  assert.equal(runGate([row], { as_of: AS_OF, releases: RELEASES }).held[0].held, 'place_not_in_registry');
  for (const code of ['AE', 'AP', 'FM', 'Washington', '']) {
    assert.notEqual(normalizePlace(code).reason, null, code);
  }
  for (const [written, code] of [['WA', 'WA'], ['us_state_wa', 'WA'], ['us_state_WA', 'WA'], ['pr', 'PR'], ['DC', 'DC']]) {
    assert.equal(normalizePlace(written).place, code, written);
  }
});

test('probe: every record duplicated counts once', () => {
  const doubled = rows.concat(clone(rows).map((r) => ({ ...r, offset: String(BigInt(r.offset) + 10n ** 18n) })));
  const once = runGate(rows, { as_of: AS_OF, releases: RELEASES });
  const twice = runGate(doubled, { as_of: AS_OF, releases: RELEASES });
  assert.equal(twice.admitted_count, once.admitted_count);
});

test('probe: zero records says nothing ran, never success', () => {
  const result = runGate([], { as_of: AS_OF, releases: RELEASES });
  assert.equal(result.status, 'nothing_ran');
  assert.equal(result.admitted_count, 0);
});

test('a source date written with a time-zone offset keeps the calendar date the source wrote', () => {
  assert.equal(sourceCalendarDate('2026-05-09T12:00:00-05:00').date, '2026-05-09');
  assert.equal(sourceCalendarDate('2026-12-10T04:59:32.000Z').date, '2026-12-10');
  assert.equal(sourceCalendarDate('2019-01-28T00:00:00.000').date, '2019-01-28');
});

test('probe: missing date and impossible dates are held, never filled in', () => {
  const row = clone(byRef('osha_inspections', '0'));
  delete row.payload.open_date; // changed: open_date removed
  assert.equal(checkRecord(row, AS_OF).held, 'no_source_date');
  for (const bad of ['2026-02-30', '10/26/2026', '2026-13-01', 'not a date']) {
    assert.equal(sourceCalendarDate(bad).reason, 'source_date_invalid', bad);
  }
});

test('the gate never reads Atlas timestamps: changing them changes nothing', () => {
  const base = runGate(rows, { as_of: AS_OF, releases: RELEASES });
  const stamped = runGate(clone(rows).map((r) => ({ ...r, timestamp: '1999-01-01T00:00:00Z', ingested_at: '2030-01-01T00:00:00Z' })), { as_of: AS_OF, releases: RELEASES });
  assert.deepEqual(stamped.admitted, base.admitted);
});

test('as_of must be explicit; the gate never reads the clock', () => {
  assert.throws(() => runGate(rows, {}), /as_of/);
  assert.throws(() => runGate(rows, { as_of: 'today' }), /as_of/);
});

test('registry: no stream is both a lane and not admitted, and every lane names date, place and key', () => {
  const laneStreams = LANES.flatMap((l) => l.streams);
  assert.equal(new Set(laneStreams).size, laneStreams.length);
  for (const stream of laneStreams) assert.equal(NOT_ADMITTED[stream], undefined, stream);
  for (const lane of LANES) {
    assert.ok(lane.date_field && lane.date_meaning, lane.lane_id);
    // A lane names its place, or states in words why its source has
    // none (place_not_declared); its rows then serve time patterns only.
    assert.ok((lane.place_field || lane.place_constant || lane.place_not_declared?.length > 20) && lane.place_meaning, lane.lane_id);
    assert.ok(!(lane.place_not_declared && (lane.place_field || lane.place_constant)), `${lane.lane_id}: place declared both ways`);
    assert.ok(lane.key_fields.length > 0, lane.lane_id);
  }
});

test('CMS rows are refused unless the run names one release, so every state is read from the same file', () => {
  const result = runGate(rows, { as_of: AS_OF });
  assert.equal(heldReason(result, 'cms_nh_health_deficiencies', '7413'), 'release_not_selected');
  assert.equal(heldReason(result, 'cms_nh_penalties', '0'), 'release_not_selected');
  const nov = runGate(rows, { as_of: AS_OF, releases: { ...RELEASES, cms_health_deficiency: '2026-11-01' } });
  assert.equal(heldReason(nov, 'cms_nh_health_deficiencies', '7413'), 'other_release');
  assert.ok(nov.admitted.some((a) => a.ref.offset === '16981'));
  assert.ok(nov.admitted.some((a) => a.ref.offset === '16982'));
});

test('probe: two copies of one event within the same release count once', () => {
  const copy = { ...clone(byRef('cms_nh_health_deficiencies', '7413')), offset: '999999999' }; // changed: offset only
  const result = runGate([byRef('cms_nh_health_deficiencies', '7413'), copy], { as_of: AS_OF, releases: RELEASES });
  assert.equal(result.admitted_count, 1);
  assert.equal(result.held[0].held, 'duplicate');
});

test('real rows that the full-population count holds: blank places, repeat ingests, undated cases, foreign businesses', () => {
  const result = runGate(rows, { as_of: AS_OF, releases: RELEASES });
  // WA Attorney General rows whose business_state is two spaces.
  assert.equal(heldReason(result, 'wa_ag_consumer_complaints', '805'), 'no_place');
  // Complaint 729247 was ingested at offsets 0 and 10630; 729230 three times.
  assert.equal(heldReason(result, 'wa_ag_consumer_complaints', '10630'), 'duplicate');
  assert.equal(heldReason(result, 'wa_ag_consumer_complaints', '10276'), 'duplicate');
  assert.equal(heldReason(result, 'wa_ag_consumer_complaints', '11747'), 'duplicate');
  assert.ok(result.admitted.some((a) => a.ref.stream_id === 'wa_ag_consumer_complaints' && a.ref.offset === '22'));
  // Out-of-state business complained about in Washington: admitted under its own state.
  assert.ok(result.admitted.some((a) => a.ref.offset === '10270' && a.place === 'CA'));
  // Wage-and-hour cases with a blank findings_end_date (2,975 in the stream).
  assert.equal(heldReason(result, 'dol_whd_violations', '0'), 'no_source_date');
  // Oregon complaints about businesses in the UK, Ukraine and Cyprus: not a U.S. place.
  for (const offset of ['3033', '3223', '4937']) {
    assert.equal(heldReason(result, 'or_doj_consumer_complaints', offset), 'place_not_in_registry');
  }
});
