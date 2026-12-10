// Linked pairs, proof-ladder rung 3: two different sources, one
// proven entity, source dates in order.
//
// Linked-pair definition atlas.linked_pair.cms_complaint_then_penalty 1.0.0
//   For each CMS nursing-home penalty, look at the same facility
//   (exact canonical_entity_id cms_provider:<CCN>, which both CMS
//   files carry) for health deficiencies CMS marks as complaint
//   deficiencies (complaint_deficiency = 'Y') with a survey date on or
//   before the penalty date and inside the declared window. If any
//   exist, the penalty and the most recent such survey form a pair.
//
// What a pair says: "a complaint-driven finding at this facility came
//   N days before this penalty". What it does NOT say, and the pair
//   carries this in not_established: which survey the penalty answers.
//   CMS's penalty file does not name the survey behind the fine.
//
// The window (365 days) is an Atlas choice, labelled as one on every
// pair, not a legal period. No scores. Dates are only accepted as
// YYYY-MM-DD real calendar dates; anything else, or a date after the
// run's as_of date, is held with a reason, never guessed.

import { sha256 } from '../substrate/canonical.js';

export const LINKED_PAIR_DEFINITION = Object.freeze({
  definition_id: 'atlas.linked_pair.cms_complaint_then_penalty',
  definition_version: '1.0.0',
  window_days: 365,
  window_basis: 'atlas_declared_window_not_a_legal_period',
});

const DAY_MS = 86400000;

export function parseSourceDate(value) {
  const text = String(value ?? '').trim();
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);
  if (!match) return null;
  const [year, month, day] = match.slice(1).map(Number);
  const ms = Date.UTC(year, month - 1, day);
  const back = new Date(ms);
  if (back.getUTCFullYear() !== year || back.getUTCMonth() !== month - 1 || back.getUTCDate() !== day) return null;
  return ms;
}

function ref(event) {
  return {
    stream_id: event.stream_id,
    offset: event.offset,
    event_identity_hash: event.event_identity_hash ?? null,
  };
}

// events: rows shaped like public.signal_events (stream_id, offset,
// event_identity_hash, signal_type, payload). asOf: 'YYYY-MM-DD'.
export function buildComplaintPenaltyPairs(events, { asOf, windowDays = LINKED_PAIR_DEFINITION.window_days } = {}) {
  const asOfMs = parseSourceDate(asOf);
  if (asOfMs === null) throw new Error('linked_pairs_as_of_required: YYYY-MM-DD');
  const complaintsByEntity = new Map();
  const penalties = [];
  const holds = [];
  const counts = {
    complaint_deficiencies_seen: 0,
    penalties_seen: 0,
    pairs: 0,
    penalties_without_complaint_in_window: 0,
    held: 0,
  };
  const hold = (reason, event, detail = {}) => {
    holds.push({ reason, ref: ref(event), ...detail });
  };

  for (const event of events) {
    const payload = event.payload || {};
    const entity = payload.canonical_entity_id;
    if (event.signal_type === 'cms_nursing_home_health_deficiency') {
      if (payload.complaint_deficiency !== 'Y') continue;
      counts.complaint_deficiencies_seen += 1;
      const ms = parseSourceDate(payload.survey_date);
      if (!entity) { hold('complaint_deficiency_without_entity', event); continue; }
      if (ms === null) { hold('complaint_deficiency_date_not_a_calendar_date', event, { value: payload.survey_date ?? null }); continue; }
      if (ms > asOfMs) { hold('complaint_deficiency_date_after_as_of', event, { value: payload.survey_date }); continue; }
      if (!complaintsByEntity.has(entity)) complaintsByEntity.set(entity, []);
      complaintsByEntity.get(entity).push({ ms, date: payload.survey_date, event });
    } else if (event.signal_type === 'cms_nursing_home_penalty') {
      counts.penalties_seen += 1;
      const ms = parseSourceDate(payload.penalty_date);
      if (!entity) { hold('penalty_without_entity', event); continue; }
      if (ms === null) { hold('penalty_date_not_a_calendar_date', event, { value: payload.penalty_date ?? null }); continue; }
      if (ms > asOfMs) { hold('penalty_date_after_as_of', event, { value: payload.penalty_date }); continue; }
      penalties.push({ ms, entity, event });
    }
  }
  for (const list of complaintsByEntity.values()) {
    list.sort((a, b) => a.ms - b.ms || String(a.event.stream_id).localeCompare(String(b.event.stream_id)) || Number(a.event.offset) - Number(b.event.offset));
  }

  const pairs = [];
  for (const penalty of penalties) {
    const earliest = penalty.ms - windowDays * DAY_MS;
    const inWindow = (complaintsByEntity.get(penalty.entity) || []).filter((c) => c.ms <= penalty.ms && c.ms >= earliest);
    if (!inWindow.length) { counts.penalties_without_complaint_in_window += 1; continue; }
    const latestMs = inWindow[inWindow.length - 1].ms;
    const onLatest = inWindow.filter((c) => c.ms === latestMs);
    const p = penalty.event.payload;
    const body = {
      definition_id: LINKED_PAIR_DEFINITION.definition_id,
      definition_version: LINKED_PAIR_DEFINITION.definition_version,
      proof_rung: 3,
      entity: penalty.entity,
      penalty: {
        ref: ref(penalty.event),
        penalty_date: p.penalty_date,
        penalty_type: p.penalty_type ?? null,
        fine_amount: p.fine_amount ?? null,
        fine_id: p.fine_id ?? null,
      },
      complaint_survey: {
        survey_date: onLatest[0].date,
        deficiency_refs: onLatest.map((c) => ref(c.event)),
        deficiency_tags: [...new Set(onLatest.map((c) => c.event.payload.deficiency_tag).filter(Boolean))].sort(),
      },
      days_between: Math.round((penalty.ms - latestMs) / DAY_MS),
      complaint_deficiencies_in_window: inWindow.length,
      window_days: windowDays,
      window_basis: LINKED_PAIR_DEFINITION.window_basis,
      wording: 'following',
      not_established: ['which survey the penalty answers (the CMS penalty file does not name it)'],
    };
    pairs.push({ ...body, pair_hash: sha256(body) });
  }
  pairs.sort((a, b) => a.entity.localeCompare(b.entity) || a.penalty.penalty_date.localeCompare(b.penalty.penalty_date) || a.pair_hash.localeCompare(b.pair_hash));
  counts.pairs = pairs.length;
  counts.held = holds.length;
  return { definition: LINKED_PAIR_DEFINITION, as_of: asOf, counts, pairs, holds, output_hash: sha256(pairs.map((pair) => pair.pair_hash)) };
}
