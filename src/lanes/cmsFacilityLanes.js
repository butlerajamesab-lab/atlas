// CMS facility lanes (engine atlas.lanes.cms_facility 1.0.0).
//
// Three CMS lanes (health citations, fire-safety citations, penalties)
// meet on one official ID: the CMS Certification Number (CCN) every
// row of all three files carries. Nothing is matched by name or
// address. Input is only what the foundation gate admitted: one
// release, a real source date on or before as_of, a place in the USPS
// registry, a complete source key, duplicates counted once.
//
// Output is facts per facility, per state and for the country:
// counts the source supports, each with its definition written next
// to it. No scores, no ranks, no confidence, no "risk". Where a
// count uses an Atlas counting choice (for example "same tag at two
// or more survey dates"), the definition says it is an Atlas choice
// and what the law counts instead.

import { runGate } from '../foundation/gate.js';
import { sha256 } from '../substrate/canonical.js';
import { buildComplaintPenaltyPairs } from '../stack/linkedPairs.js';

export const FACILITY_LANES_ENGINE = Object.freeze({
  engine_id: 'atlas.lanes.cms_facility',
  engine_version: '1.0.0',
});

export const CMS_FACILITY_LANES = Object.freeze(['cms_health_deficiency', 'cms_fire_safety_deficiency', 'cms_penalty']);

// CMS scope/severity grid: G through L are "actual harm" or
// "immediate jeopardy"; J, K, L are immediate jeopardy (CMS State
// Operations Manual ch. 7 grid; the same letters the CMS data
// dictionary uses).
const HARM_OR_WORSE = new Set(['G', 'H', 'I', 'J', 'K', 'L']);
const IMMEDIATE_JEOPARDY = new Set(['J', 'K', 'L']);

export const COUNT_DEFINITIONS = Object.freeze({
  health_citations: 'rows admitted from the CMS health citations lane for this CCN',
  survey_dates: 'distinct survey dates among those citations (one CCN, one date = one survey event)',
  complaint_citations: "citations CMS marks Complaint Deficiency = 'Y'",
  harm_or_worse_citations: 'citations with scope/severity G, H, I, J, K or L (CMS: actual harm or immediate jeopardy)',
  immediate_jeopardy_citations: 'citations with scope/severity J, K or L',
  tags_at_2_or_more_survey_dates:
    'Atlas counting choice, not a legal test: deficiency prefix + tag number cited at 2 or more distinct survey dates. 42 CFR 488.414(b) counts repeated substandard quality of care, not repeated tags.',
  tags_at_3_or_more_survey_dates: 'same Atlas counting choice, at 3 or more distinct survey dates',
  tags_at_exactly_2_survey_dates: 'same Atlas counting choice, at exactly 2 distinct survey dates',
  fire_safety_citations: 'rows admitted from the CMS fire-safety citations lane for this CCN',
  penalty_rows: 'rows admitted from the CMS penalties lane for this CCN (fines and payment denials)',
  fines: "penalty rows with Penalty Type 'Fine'",
  fine_amount_recorded: "sum of Fine Amount on those rows, as the file records it ('recorded', not 'collected': the file does not say what was paid)",
  payment_denials: "penalty rows with Penalty Type 'Payment Denial'",
  complaint_then_penalty_pairs:
    'penalties with a complaint citation at the same CCN in the 365 days before (definition atlas.linked_pair.cms_complaint_then_penalty; which survey a penalty answers is not established)',
});

function blankHealth() {
  return {
    health_citations: 0,
    complaint_citations: 0,
    harm_or_worse_citations: 0,
    immediate_jeopardy_citations: 0,
    citations_by_severity: {},
  };
}

function sortedObject(obj) {
  return Object.fromEntries(Object.entries(obj).sort(([a], [b]) => a.localeCompare(b)));
}

// records: rows shaped like public.signal_events ({ stream_id, offset,
// signal_type, payload }) from any of the three CMS lanes. Other lanes
// are ignored here (the gate still reports them). Returns the gate
// summary (without its admitted/held lists), facility records, state
// and national totals, and the complaint -> penalty pair counts.
export function buildCmsFacilityLanes(records, { as_of: asOf, releases }) {
  const gate = runGate(records, { as_of: asOf, releases });
  const byRef = new Map();
  for (const record of records) byRef.set(`${record.stream_id}\u0000${record.offset}`, record);

  const facilities = new Map();
  const tagDates = new Map(); // ccn -> Map(tag -> Set(dates))
  const healthDates = new Map(); // ccn -> Set(dates)
  const fireDates = new Map();
  const pairInput = [];

  const facility = (ccn, place) => {
    if (!facilities.has(ccn)) {
      facilities.set(ccn, {
        ccn,
        state: place,
        states_seen: new Set(),
        name_as_listed: null,
        lanes_present: new Set(),
        health: blankHealth(),
        fire: { fire_safety_citations: 0 },
        penalty: { penalty_rows: 0, fines: 0, fine_amount_recorded: 0, payment_denials: 0, other_penalty_types: {} },
      });
    }
    const row = facilities.get(ccn);
    row.states_seen.add(place);
    return row;
  };

  for (const admitted of gate.admitted) {
    if (!CMS_FACILITY_LANES.includes(admitted.lane_id)) continue;
    const record = byRef.get(`${admitted.ref.stream_id}\u0000${admitted.ref.offset}`);
    const payload = record.payload;
    const ccn = admitted.joinable_ids.cms_certification_number_ccn;
    const row = facility(ccn, admitted.place);
    if (!row.name_as_listed && payload.provider_name) row.name_as_listed = payload.provider_name;
    row.lanes_present.add(admitted.lane_id);

    if (admitted.lane_id === 'cms_health_deficiency') {
      const h = row.health;
      h.health_citations += 1;
      const sev = String(payload.scope_severity_code ?? '').trim() || '(blank)';
      h.citations_by_severity[sev] = (h.citations_by_severity[sev] ?? 0) + 1;
      if (HARM_OR_WORSE.has(sev)) h.harm_or_worse_citations += 1;
      if (IMMEDIATE_JEOPARDY.has(sev)) h.immediate_jeopardy_citations += 1;
      if (String(payload.complaint_deficiency ?? '').trim() === 'Y') h.complaint_citations += 1;
      if (!healthDates.has(ccn)) healthDates.set(ccn, new Set());
      healthDates.get(ccn).add(admitted.source_date);
      const tag = `${String(payload.deficiency_prefix ?? '').trim()}${String(payload.deficiency_tag_number ?? '').trim()}`;
      if (!tagDates.has(ccn)) tagDates.set(ccn, new Map());
      const tags = tagDates.get(ccn);
      if (!tags.has(tag)) tags.set(tag, new Set());
      tags.get(tag).add(admitted.source_date);
      pairInput.push(record);
    } else if (admitted.lane_id === 'cms_fire_safety_deficiency') {
      row.fire.fire_safety_citations += 1;
      if (!fireDates.has(ccn)) fireDates.set(ccn, new Set());
      fireDates.get(ccn).add(admitted.source_date);
    } else {
      const p = row.penalty;
      p.penalty_rows += 1;
      const type = String(payload.penalty_type ?? '').trim();
      if (type === 'Fine') {
        p.fines += 1;
        p.fine_amount_recorded += Number(payload.fine_amount) || 0;
      } else if (type === 'Payment Denial') {
        p.payment_denials += 1;
      } else {
        p.other_penalty_types[type || '(blank)'] = (p.other_penalty_types[type || '(blank)'] ?? 0) + 1;
      }
      pairInput.push(record);
    }
  }

  const pairs = buildComplaintPenaltyPairs(pairInput, { asOf });
  const pairsByCcn = new Map();
  for (const pair of pairs.pairs) {
    const ccn = pair.entity.replace(/^cms_provider:/, '');
    pairsByCcn.set(ccn, (pairsByCcn.get(ccn) ?? 0) + 1);
  }

  const out = [];
  for (const row of [...facilities.values()].sort((a, b) => a.ccn.localeCompare(b.ccn))) {
    const tags = tagDates.get(row.ccn) ?? new Map();
    const counts = [...tags.values()].map((dates) => dates.size);
    const record = {
      ccn: row.ccn,
      state: row.state,
      states_seen: [...row.states_seen].sort(),
      name_as_listed: row.name_as_listed,
      lanes_present: CMS_FACILITY_LANES.filter((lane) => row.lanes_present.has(lane)),
      health: {
        ...row.health,
        citations_by_severity: sortedObject(row.health.citations_by_severity),
        survey_dates: healthDates.get(row.ccn)?.size ?? 0,
        tags_at_2_or_more_survey_dates: counts.filter((n) => n >= 2).length,
        tags_at_3_or_more_survey_dates: counts.filter((n) => n >= 3).length,
        tags_at_exactly_2_survey_dates: counts.filter((n) => n === 2).length,
      },
      fire: { ...row.fire, survey_dates: fireDates.get(row.ccn)?.size ?? 0 },
      penalty: {
        ...row.penalty,
        fine_amount_recorded: Math.round(row.penalty.fine_amount_recorded * 100) / 100,
        other_penalty_types: sortedObject(row.penalty.other_penalty_types),
      },
      complaint_then_penalty_pairs: pairsByCcn.get(row.ccn) ?? 0,
    };
    out.push({ ...record, facility_hash: sha256(record) });
  }

  const { admitted, held, ...gateSummary } = gate;
  return {
    engine: FACILITY_LANES_ENGINE,
    definitions: COUNT_DEFINITIONS,
    gate: gateSummary,
    pairs: { definition: pairs.definition, counts: pairs.counts, output_hash: pairs.output_hash },
    facilities: out,
    states: summarize(out, (f) => f.state),
    nation: summarize(out, () => 'ALL').ALL ?? null,
    facilities_hash: sha256(out.map((f) => f.facility_hash)),
  };
}

// Totals over facility records, grouped by key. Every number is a sum
// or a count of facilities; nothing is weighted.
export function summarize(facilities, keyOf) {
  const groups = {};
  for (const f of facilities) {
    const key = keyOf(f);
    const g = (groups[key] ??= {
      facilities: 0,
      facilities_in_all_three_lanes: 0,
      health_citations: 0,
      complaint_citations: 0,
      harm_or_worse_citations: 0,
      immediate_jeopardy_citations: 0,
      health_survey_events: 0,
      facilities_with_harm_or_worse: 0,
      facilities_with_tags_at_2_or_more: 0,
      tag_instances_at_2_or_more: 0,
      facilities_with_tags_at_3_or_more: 0,
      tag_instances_at_3_or_more: 0,
      fire_safety_citations: 0,
      penalty_rows: 0,
      fines: 0,
      payment_denials: 0,
      fine_amount_recorded: 0,
      facilities_fined: 0,
      facilities_with_payment_denial: 0,
      facilities_fined_without_harm_or_worse: 0,
      facilities_with_harm_or_worse_and_no_penalty: 0,
      complaint_then_penalty_pairs: 0,
      facilities_with_complaint_then_penalty: 0,
    });
    g.facilities += 1;
    if (f.lanes_present.length === CMS_FACILITY_LANES.length) g.facilities_in_all_three_lanes += 1;
    g.health_citations += f.health.health_citations;
    g.complaint_citations += f.health.complaint_citations;
    g.harm_or_worse_citations += f.health.harm_or_worse_citations;
    g.immediate_jeopardy_citations += f.health.immediate_jeopardy_citations;
    g.health_survey_events += f.health.survey_dates;
    const harm = f.health.harm_or_worse_citations > 0;
    if (harm) g.facilities_with_harm_or_worse += 1;
    if (f.health.tags_at_2_or_more_survey_dates > 0) g.facilities_with_tags_at_2_or_more += 1;
    g.tag_instances_at_2_or_more += f.health.tags_at_2_or_more_survey_dates;
    if (f.health.tags_at_3_or_more_survey_dates > 0) g.facilities_with_tags_at_3_or_more += 1;
    g.tag_instances_at_3_or_more += f.health.tags_at_3_or_more_survey_dates;
    g.fire_safety_citations += f.fire.fire_safety_citations;
    g.penalty_rows += f.penalty.penalty_rows;
    g.fines += f.penalty.fines;
    g.payment_denials += f.penalty.payment_denials;
    g.fine_amount_recorded += f.penalty.fine_amount_recorded;
    if (f.penalty.fines > 0) g.facilities_fined += 1;
    if (f.penalty.payment_denials > 0) g.facilities_with_payment_denial += 1;
    if (f.penalty.fines > 0 && !harm) g.facilities_fined_without_harm_or_worse += 1;
    if (harm && f.penalty.penalty_rows === 0) g.facilities_with_harm_or_worse_and_no_penalty += 1;
    g.complaint_then_penalty_pairs += f.complaint_then_penalty_pairs;
    if (f.complaint_then_penalty_pairs > 0) g.facilities_with_complaint_then_penalty += 1;
  }
  for (const g of Object.values(groups)) g.fine_amount_recorded = Math.round(g.fine_amount_recorded * 100) / 100;
  return sortedObject(groups);
}
