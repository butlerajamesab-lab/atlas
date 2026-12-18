// CMS survey events and the 42 CFR 488.414 candidate check
// (engine atlas.lanes.cms_survey_events 1.0.0).
//
// The Inspection Dates file lists every survey CMS holds for a home,
// including surveys that found nothing. That is what the health
// citations file cannot give: a clean survey leaves no citation row.
// So survey counts and "consecutive standard surveys" are read from
// this lane, and citations are joined to a survey by CCN and date.
//
// The 488.414 check (status "candidate", never a finding by itself):
//   42 CFR 488.414(a): a facility found to have provided substandard
//   quality of care (SQC) "on the last three consecutive standard
//   surveys" gets denial of payment for new admissions and State
//   monitoring. 488.417(b)(2) says the same for the denial.
//   42 CFR 488.301 defines SQC by regulation paragraph and
//   scope/severity. CMS's public files carry no SQC flag, so this
//   lane computes it from CMS's "List of Revised FTags (effective May
//   15, 2020)", PDF dated June 21, 2021: the tags CMS marks with *
//   (F884, marked **, is federal-only and not counted), at scope/
//   severity F, H, I, J, K or L, on a citation CMS marks Standard
//   Deficiency = 'Y'. Why "candidate": a citation removed in dispute
//   may still be in the file, and a newer survey may not yet be in
//   the release. The same-tag-repeats count in cmsFacilityLanes is a
//   different, user-defined test and is never shown as this one.

import { runGate } from '../foundation/gate.js';
import { sha256 } from '../substrate/canonical.js';

export const SURVEY_EVENTS_ENGINE = Object.freeze({
  engine_id: 'atlas.lanes.cms_survey_events',
  engine_version: '1.0.0',
});

export const SQC_TAGS = Object.freeze(
  ('F550 F558 F559 F561 F565 F584 F600 F602 F603 F604 F605 F606 F607 F608 F609 F610 '
    + 'F675 F676 F677 F678 F679 F680 F685 F686 F687 F688 F689 F690 F691 F692 F693 F694 F695 F696 F697 F698 F699 F700 '
    + 'F742 F743 F744 F745 F757 F758 F759 F760 F850 F883').split(' '),
);
export const SQC_SCOPE_SEVERITY = Object.freeze(['F', 'H', 'I', 'J', 'K', 'L']);
export const SQC_TAG_SOURCE = Object.freeze({
  title: 'CMS List of Revised FTags (effective May 15, 2020)',
  dated: '2021-06-21',
  sha256: 'a8866ad4',
  note: 'sha256 prefix of the PDF as stored by the Atlas lane (atlas-sqc-488414/v1/sources); 48 tags marked *',
});

export const SURVEY_DEFINITIONS = Object.freeze({
  surveys_by_type: 'distinct survey dates per Type of Survey in the CMS Inspection Dates file, after the gate',
  standard_health_surveys: "survey dates with Type of Survey = 'Health Standard'",
  last_three_standard_surveys: 'the three latest Health Standard survey dates the release holds for the CCN (fewer than three: not checked; also not checked when sqc_check.ran is false)',
  sqc_each: "for each of those three dates, Y if a standard citation (Standard Deficiency = 'Y') on that date has an SQC tag at F/H/I/J/K/L, else n",
  sqc_each_patterns: 'count of homes per sqc_each pattern, oldest survey first (YYn = SQC on the two older surveys, the newest clean)',
  sqc_on_all_three: 'sqc_each is YYY. Candidate for the 42 CFR 488.414(a) / 488.417(b)(2) pattern, not a finding',
});

const tagOf = (p) => {
  const prefix = String(p.deficiency_prefix ?? '').trim();
  const num = String(p.deficiency_tag_number ?? '').trim().replace(/^0+/, '');
  return prefix === 'F' && num ? `F${num.padStart(3, '0')}` : null;
};

// records: survey-event rows plus CMS health citation rows (any other
// lane is ignored). releases must pin both cms_survey_event and
// cms_health_deficiency to the same monthly release.
export function buildSurveyEvents(records, { as_of: asOf, releases }) {
  const gate = runGate(records, { as_of: asOf, releases });
  // The SQC check needs both files from the same release; otherwise a
  // held citation file would read as clean surveys. Not runnable =
  // no pattern at all, never a negative one.
  const surveyRelease = releases?.cms_survey_event ?? null;
  const healthRelease = releases?.cms_health_deficiency ?? null;
  const healthAdmitted = gate.lanes.cms_health_deficiency?.admitted ?? 0;
  const sqcNotRun = !healthRelease ? 'health citations release not pinned'
    : healthRelease !== surveyRelease ? `releases differ (survey events ${surveyRelease ?? 'not pinned'}, health citations ${healthRelease})`
      : healthAdmitted === 0 ? 'no health citation admitted'
        : null;
  const byRef = new Map(records.map((r) => [`${r.stream_id}\u0000${r.offset}`, r]));
  const homes = new Map();
  const home = (ccn, state) => {
    if (!homes.has(ccn)) homes.set(ccn, { ccn, state, by_type: new Map(), sqc_hits: new Map() });
    return homes.get(ccn);
  };
  const sqcTags = new Set(SQC_TAGS);
  const sqcSev = new Set(SQC_SCOPE_SEVERITY);
  for (const admitted of gate.admitted) {
    const p = byRef.get(`${admitted.ref.stream_id}\u0000${admitted.ref.offset}`).payload;
    const ccn = admitted.joinable_ids.cms_certification_number_ccn;
    if (admitted.lane_id === 'cms_survey_event') {
      const h = home(ccn, admitted.place);
      const type = String(p.type_of_survey ?? '').trim() || '(blank)';
      if (!h.by_type.has(type)) h.by_type.set(type, new Set());
      h.by_type.get(type).add(admitted.source_date);
    } else if (admitted.lane_id === 'cms_health_deficiency') {
      const tag = tagOf(p);
      const sev = String(p.scope_severity_code ?? '').trim();
      if (!tag || !sqcTags.has(tag) || !sqcSev.has(sev)) continue;
      if (String(p.standard_deficiency ?? '').trim() !== 'Y') continue;
      const h = home(ccn, admitted.place);
      if (!h.sqc_hits.has(admitted.source_date)) h.sqc_hits.set(admitted.source_date, new Set());
      h.sqc_hits.get(admitted.source_date).add(`${tag}/${sev}`);
    }
  }

  const rows = [];
  for (const h of [...homes.values()].sort((a, b) => a.ccn.localeCompare(b.ccn))) {
    const standard = [...(h.by_type.get('Health Standard') ?? [])].sort();
    if (h.by_type.size === 0) continue; // citations with no survey row: counted below, not checked
    const last = standard.slice(-3);
    const checked = last.length === 3 && !sqcNotRun;
    const each = checked ? last.map((d) => (h.sqc_hits.has(d) ? 'Y' : 'n')).join('') : null;
    rows.push({
      ccn: h.ccn,
      state: h.state,
      surveys_by_type: Object.fromEntries([...h.by_type.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([t, s]) => [t, s.size])),
      standard_health_surveys: standard.length,
      last_three_standard_surveys: checked ? last : null,
      sqc_each: each,
      sqc_tags: checked ? Object.fromEntries(last.map((d) => [d, [...(h.sqc_hits.get(d) ?? [])].sort()])) : null,
      sqc_on_all_three: each === 'YYY',
      status: each === 'YYY' ? 'candidate' : null,
    });
  }
  const citationOnly = [...homes.values()].filter((h) => h.by_type.size === 0).map((h) => h.ccn).sort();
  const byState = {};
  for (const r of rows) {
    const g = (byState[r.state] ??= { homes: 0, homes_checked: 0, homes_sqc_on_all_three: 0, sqc_each_patterns: {} });
    g.homes += 1;
    if (r.sqc_each) g.homes_checked += 1;
    if (r.sqc_on_all_three) g.homes_sqc_on_all_three += 1;
    if (r.sqc_each) g.sqc_each_patterns[r.sqc_each] = (g.sqc_each_patterns[r.sqc_each] ?? 0) + 1;
  }
  const { admitted, held, ...gateSummary } = gate;
  const body = {
    engine: SURVEY_EVENTS_ENGINE,
    definitions: SURVEY_DEFINITIONS,
    sqc_tag_source: SQC_TAG_SOURCE,
    sqc_check: sqcNotRun ? { ran: false, reason: sqcNotRun } : { ran: true, release: healthRelease },
    gate: gateSummary,
    homes: rows,
    homes_with_sqc_citations_but_no_survey_row: citationOnly,
    by_state: Object.fromEntries(Object.entries(byState).sort(([a], [b]) => a.localeCompare(b))),
    national: {
      homes: rows.length,
      homes_checked: rows.filter((r) => r.sqc_each).length,
      homes_sqc_on_all_three: rows.filter((r) => r.sqc_on_all_three).length,
    },
  };
  return { ...body, run_hash: sha256(body) };
}
