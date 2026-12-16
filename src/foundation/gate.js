// Foundation gate: every record passes here before any lane count,
// pattern or convergence uses it.
//
// One record is admitted only if all of these hold, checked in this
// order (the first failure is the hold reason):
//   1. its stream is a registered lane            source_not_registered | lane_not_admitted
//   1b. for release-based sources (CMS), it comes   release_not_selected | other_release
//      from the one release the run names
//   2. every declared key field is present         record_key_incomplete
//   3. it has a real source date (YYYY-MM-DD,      no_source_date | source_date_invalid
//      optionally followed by a time) on or        source_date_after_as_of
//      before the run's as_of date
//   4. its place is in the national registry       no_place | place_not_in_registry
//      (a lane that declares place_not_declared
//      has no official place for any row: its
//      rows are admitted with place null and the
//      lane's reason, so they serve patterns over
//      time only, never patterns by place)
//   5. it is the first record with its key         duplicate
//      (order: stream_id, then offset)
// Held records are kept in the result with their reason. Nothing is
// dropped without a trace, nothing is scored, and no number is typed
// in by hand.
//
// The run takes an explicit as_of date and never reads the clock, so
// the same records and the same as_of give the same result, byte for
// byte, in any input order. A run over zero records says
// "nothing_ran"; a run that admits nothing says so; neither is called
// a success.

import { sha256 } from '../substrate/canonical.js';
import { normalizePlace, PLACE_REGISTRY } from './places.js';
import { LANES, NOT_ADMITTED, LANE_REGISTRY_VERSION, laneForStream } from './laneRegistry.js';

export const GATE = Object.freeze({ gate_id: 'atlas.foundation.gate', gate_version: '1.0.0' });

export const HOLD_REASONS = Object.freeze([
  'source_not_registered', 'lane_not_admitted', 'release_not_selected', 'other_release', 'record_key_incomplete',
  'no_source_date', 'source_date_invalid', 'source_date_after_as_of',
  'no_place', 'place_not_in_registry', 'duplicate',
]);

// The calendar date exactly as the source wrote it. A time part is
// allowed but ignored, so no time zone can move an event to another
// day. Impossible dates (2026-02-30) are invalid, not rounded.
export function sourceCalendarDate(value) {
  if (value === null || value === undefined) return { date: null, reason: 'no_source_date' };
  const text = String(value).trim();
  if (!text) return { date: null, reason: 'no_source_date' };
  const match = /^(\d{4})-(\d{2})-(\d{2})(?:[T ][0-9:.]+(?:Z|[+-]\d{2}:?\d{2})?)?$/.exec(text);
  if (!match) return { date: null, reason: 'source_date_invalid' };
  const [year, month, day] = match.slice(1, 4).map(Number);
  const probe = new Date(Date.UTC(year, month - 1, day));
  if (probe.getUTCFullYear() !== year || probe.getUTCMonth() !== month - 1 || probe.getUTCDate() !== day) {
    return { date: null, reason: 'source_date_invalid' };
  }
  return { date: `${match[1]}-${match[2]}-${match[3]}`, reason: null };
}

function fieldText(payload, field) {
  const value = payload?.[field];
  if (value === null || value === undefined) return '';
  return String(value).trim();
}

function compareOffsets(left, right) {
  const a = BigInt(String(left));
  const b = BigInt(String(right));
  return a < b ? -1 : a > b ? 1 : 0;
}

function compareRefs(left, right) {
  return String(left.stream_id).localeCompare(String(right.stream_id)) || compareOffsets(left.offset, right.offset);
}

// Checks one record against its lane, without the duplicate check
// (which needs the whole population).
export function checkRecord(record, asOf, releases = {}) {
  const ref = { stream_id: String(record.stream_id), offset: String(record.offset) };
  const lane = laneForStream(ref.stream_id);
  if (!lane) {
    const notAdmitted = NOT_ADMITTED[ref.stream_id];
    return notAdmitted
      ? { ref, lane_id: null, held: 'lane_not_admitted', detail: notAdmitted }
      : { ref, lane_id: null, held: 'source_not_registered', detail: null };
  }
  const payload = record.payload ?? {};
  if (lane.release_field) {
    const wanted = releases[lane.lane_id];
    if (!wanted) return { ref, lane_id: lane.lane_id, held: 'release_not_selected', detail: lane.release_field };
    const release = fieldText(payload, lane.release_field);
    if (release !== wanted) return { ref, lane_id: lane.lane_id, held: 'other_release', detail: release || '(blank)' };
  }
  const mayBeBlank = new Set(lane.key_fields_may_be_blank ?? []);
  const keyParts = lane.key_fields.map((field) => fieldText(payload, field));
  const missing = lane.key_fields.filter((field, i) => !keyParts[i] && !mayBeBlank.has(field));
  if (missing.length || keyParts.every((part) => !part)) {
    return { ref, lane_id: lane.lane_id, held: 'record_key_incomplete', detail: missing.join(',') || 'all key fields blank' };
  }
  const { date, reason: dateReason } = sourceCalendarDate(payload[lane.date_field]);
  if (dateReason) return { ref, lane_id: lane.lane_id, held: dateReason, detail: lane.date_field };
  if (date > asOf) return { ref, lane_id: lane.lane_id, held: 'source_date_after_as_of', detail: date };
  if (lane.place_not_declared) {
    return {
      ref,
      lane_id: lane.lane_id,
      held: null,
      record_key: `${lane.lane_id}|${keyParts.join('|')}`,
      source_date: date,
      place: null,
      place_not_declared: lane.place_not_declared,
      joinable_ids: Object.fromEntries(lane.joinable_ids.map((field) => [field, fieldText(payload, field) || null])),
    };
  }
  const placeResult = lane.place_constant
    ? normalizePlace(lane.place_constant)
    : normalizePlace(payload[lane.place_field]);
  if (placeResult.reason) {
    return { ref, lane_id: lane.lane_id, held: placeResult.reason, detail: placeResult.as_written ?? lane.place_field ?? null };
  }
  return {
    ref,
    lane_id: lane.lane_id,
    held: null,
    record_key: `${lane.lane_id}|${keyParts.join('|')}`,
    source_date: date,
    place: placeResult.place,
    joinable_ids: Object.fromEntries(lane.joinable_ids.map((field) => [field, fieldText(payload, field) || null])),
  };
}

export function runGate(records, { as_of: asOf, releases = {} }) {
  const asOfCheck = sourceCalendarDate(asOf);
  if (!asOfCheck.date || asOfCheck.date !== String(asOf)) {
    throw new Error('runGate requires an explicit as_of date written YYYY-MM-DD');
  }
  if (!Array.isArray(records)) throw new Error('runGate requires an array of records');

  const ordered = records
    .map((record) => {
      if (record?.stream_id === undefined || record?.offset === undefined) {
        throw new Error('every record needs stream_id and offset (its Atlas address)');
      }
      return record;
    })
    .sort((a, b) => compareRefs(a, b));

  const seenKeys = new Map();
  const admitted = [];
  const held = [];
  for (const record of ordered) {
    const checked = checkRecord(record, asOf, releases);
    if (checked.held) { held.push(checked); continue; }
    const first = seenKeys.get(checked.record_key);
    if (first) {
      held.push({ ref: checked.ref, lane_id: checked.lane_id, held: 'duplicate', detail: `${first.stream_id}:${first.offset}` });
      continue;
    }
    seenKeys.set(checked.record_key, checked.ref);
    admitted.push(checked);
  }

  const byLane = {};
  const bump = (laneId, field, sub) => {
    const key = laneId ?? '(no lane)';
    byLane[key] ??= { admitted: 0, held: {} };
    if (field === 'admitted') {
      byLane[key].admitted += 1;
      if (sub) byLane[key].admitted_without_place = (byLane[key].admitted_without_place ?? 0) + 1;
    }
    else byLane[key].held[sub] = (byLane[key].held[sub] ?? 0) + 1;
  };
  for (const row of admitted) bump(row.lane_id, 'admitted', row.place_not_declared ? 'no_place' : null);
  for (const row of held) bump(row.lane_id, 'held', row.held);
  const laneSummary = Object.fromEntries(Object.keys(byLane).sort().map((k) => [k, {
    admitted: byLane[k].admitted,
    ...(byLane[k].admitted_without_place ? { admitted_without_place: byLane[k].admitted_without_place } : {}),
    held: Object.fromEntries(Object.entries(byLane[k].held).sort(([a], [b]) => a.localeCompare(b))),
  }]));

  const status = ordered.length === 0 ? 'nothing_ran' : admitted.length === 0 ? 'ran_nothing_admitted' : 'ran';
  const body = {
    gate: GATE,
    lane_registry_version: LANE_REGISTRY_VERSION,
    place_registry: { id: PLACE_REGISTRY.registry_id, version: PLACE_REGISTRY.registry_version },
    as_of: asOf,
    releases: Object.fromEntries(Object.entries(releases).sort(([a], [b]) => a.localeCompare(b))),
    status,
    records_in: ordered.length,
    admitted_count: admitted.length,
    held_count: held.length,
    lanes: laneSummary,
    input_hash: sha256(ordered.map((r) => ({ stream_id: String(r.stream_id), offset: String(r.offset), payload: r.payload ?? {} }))),
    admitted,
    held,
  };
  return { ...body, run_hash: sha256(body) };
}

export { LANES, NOT_ADMITTED };
