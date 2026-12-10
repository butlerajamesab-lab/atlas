// Company-stack rollup of facility lanes (atlas.lanes.stack_rollup 1.0.0).
//
// Takes facility records from the CMS facility lanes and the map of
// controlling parties built from declared company-stack links (CMS
// SNF enrollments and owners: ownership and control roles only;
// GLEIF consolidation when supplied). For each party it states, as
// sums over the facilities it is declared to own or control:
// facilities, states, and the same record facts the facility lanes
// carry. A party's numbers are only the facilities' numbers added up;
// nothing is weighted, ranked by severity or scored.
//
// A facility can sit under several parties (a chain, its parent, the
// people who control it); each party's sums include it. Totals across
// parties are therefore never added together.

import { sha256 } from '../substrate/canonical.js';

export const STACK_ROLLUP_ENGINE = Object.freeze({
  engine_id: 'atlas.lanes.stack_rollup',
  engine_version: '1.0.0',
});

// facilities: output of buildCmsFacilityLanes().facilities
// controllers: Map<partyNode, Set<'cms_provider:<CCN>'>>
// partyInfo: (node) => { party_kind, name_as_listed } (display only)
export function rollUpParties(facilities, controllers, partyInfo = () => ({})) {
  const byNode = new Map(facilities.map((f) => [`cms_provider:${f.ccn}`, f]));
  const rows = [];
  for (const [party, set] of controllers) {
    const declared = [...set].sort();
    const withRecords = declared.map((node) => byNode.get(node)).filter(Boolean);
    const states = new Set();
    const statesWithHarm = new Set();
    const sums = {
      facilities_declared: declared.length,
      facilities_with_cms_records: withRecords.length,
      facilities_with_harm_or_worse: 0,
      facilities_with_tags_at_3_or_more: 0,
      facilities_fined: 0,
      facilities_with_payment_denial: 0,
      facilities_with_complaint_then_penalty: 0,
      health_citations: 0,
      complaint_citations: 0,
      harm_or_worse_citations: 0,
      immediate_jeopardy_citations: 0,
      fines: 0,
      fine_amount_recorded: 0,
      complaint_then_penalty_pairs: 0,
    };
    for (const f of withRecords) {
      states.add(f.state);
      const harm = f.health.harm_or_worse_citations > 0;
      if (harm) { sums.facilities_with_harm_or_worse += 1; statesWithHarm.add(f.state); }
      if (f.health.tags_at_3_or_more_survey_dates > 0) sums.facilities_with_tags_at_3_or_more += 1;
      if (f.penalty.fines > 0) sums.facilities_fined += 1;
      if (f.penalty.payment_denials > 0) sums.facilities_with_payment_denial += 1;
      if (f.complaint_then_penalty_pairs > 0) sums.facilities_with_complaint_then_penalty += 1;
      sums.health_citations += f.health.health_citations;
      sums.complaint_citations += f.health.complaint_citations;
      sums.harm_or_worse_citations += f.health.harm_or_worse_citations;
      sums.immediate_jeopardy_citations += f.health.immediate_jeopardy_citations;
      sums.fines += f.penalty.fines;
      sums.fine_amount_recorded += f.penalty.fine_amount_recorded;
      sums.complaint_then_penalty_pairs += f.complaint_then_penalty_pairs;
    }
    sums.fine_amount_recorded = Math.round(sums.fine_amount_recorded * 100) / 100;
    const info = partyInfo(party) ?? {};
    const row = {
      party,
      party_kind: info.party_kind ?? null,
      name_as_listed: info.name_as_listed ?? null,
      states: [...states].sort(),
      states_with_harm_or_worse: [...statesWithHarm].sort(),
      ...sums,
      facility_ccns: withRecords.map((f) => f.ccn),
    };
    rows.push({ ...row, party_hash: sha256(row) });
  }
  rows.sort((a, b) => a.party.localeCompare(b.party));
  return { engine: STACK_ROLLUP_ENGINE, parties: rows, rollup_hash: sha256(rows.map((r) => r.party_hash)) };
}
