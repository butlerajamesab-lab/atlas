// Elder-care inversions (atlas.lanes.elder_care_inversions 1.0.1).
//
// "Upside down" findings: places where the public record runs against
// what the law requires, or where CMS's own records disagree with each
// other. Each definition below states:
//   domains     what the finding rests on ('law_text' = a federal
//               regulation quoted here, not yet read by Rosetta;
//               'cms_record' = CMS public files)
//   law         the regulation, quoted, with its source and the date
//               the quote was read (when the finding uses law)
//   unproven    what the files cannot show, written on every finding
// Gate checks and finding labels decide how a finding is labeled, not
// whether it is shown (Alexander, 2026-12-10). A finding on one domain
// is still shown, labeled as one domain. No scores, no ranks.

import { sha256 } from '../substrate/canonical.js';

export const INVERSIONS_ENGINE = Object.freeze({
  engine_id: 'atlas.lanes.elder_care_inversions',
  engine_version: '1.0.1',
});

// What each finding counts. count is always distinct entities by key;
// item_unit names what one item in the list is.
export const COUNT_UNITS = Object.freeze({
  default: { key: 'ccn', count_unit: 'homes', item_unit: 'homes' },
  repeat_grouping_then_lower_fine: { key: 'ccn', count_unit: 'homes', item_unit: 'survey_pairs' },
  state_average_interval_over_12_months: { key: 'state', count_unit: 'jurisdictions', item_unit: 'jurisdictions' },
});

// Build check (Alexander's package decision, 2026-12-16): a finding's
// stated count must equal the distinct-entity count of its own record
// set, and by_state must add up to it, so pairs labeled as homes fail
// before anything is sealed.
export function assertCountUnit(finding, unit) {
  const distinct = new Set(finding.items.map((i) => i[unit.key])).size;
  const byStateTotal = Object.values(finding.by_state).reduce((a, b) => a + b, 0);
  if (finding.count !== distinct || byStateTotal !== distinct || finding.item_count !== finding.items.length) {
    throw new Error(`count_unit_mismatch: ${finding.definition_id} count ${finding.count}, distinct ${unit.count_unit} ${distinct}, by_state ${byStateTotal}, items ${finding.items.length}`);
  }
  if (finding.item_unit === finding.count_unit && finding.items.length !== distinct) {
    throw new Error(`count_unit_mismatch: ${finding.definition_id} lists ${finding.items.length} items as ${finding.item_unit} but holds ${distinct}`);
  }
}

const IMMEDIATE_JEOPARDY = new Set(['J', 'K', 'L']);
const HARM_OR_WORSE = new Set(['G', 'H', 'I', 'J', 'K', 'L']);

const LAW = Object.freeze({
  survey_interval: {
    cite: '42 CFR 488.308(a), (b)(1), (d)',
    quote: [
      'The survey agency must conduct a standard survey of each SNF and NF not later than 15 months after the last day of the previous standard survey.',
      'The statewide average interval between standard surveys must be 12 months or less, computed in accordance with paragraph (d) of this section.',
      "The statewide average interval is computed at the end of each Federal fiscal year by comparing the last day of the most recent standard survey for each participating facility to the last day of each facility's previous standard survey.",
    ],
    source_url: 'https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-G/part-488/subpart-E/section-488.308',
    read_on: '2026-12-17',
    read_by: 'eCFR point-in-time 2026-12-09 XML (sha256 b2e2e4acea297424ea549f959b62457beb8908fda7e1524416a959e942cfc47d), read by the Atlas lane 2026-12-17: (a), (b)(1) in full and (d) verbatim. The 2026-12-10 copy cut (b)(1) short before "computed in accordance with paragraph (d)". Not yet read by Rosetta',
  },
  immediate_jeopardy: {
    cite: '42 CFR 488.410(a), (a)(4)',
    quote: [
      'If there is immediate jeopardy to resident health or safety, the State must (and CMS does) either terminate the provider agreement within 23 calendar days of the last date of the survey or appoint a temporary manager to remove the immediate jeopardy.',
      'CMS does and the State must terminate the provider agreement within 23 calendar days of the last day of survey if the immediate jeopardy has not been removed.',
    ],
    source_url: 'https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-G/part-488/subpart-F/section-488.410',
    read_on: '2026-12-10',
    read_by: 'eCFR (current to 2026-12-08), read first-hand by Luminar 2026-12-10 (eCFR re-confirmation note); (a)(4) read verbatim 2026-12-24, eCFR point-in-time 2026-12-22; not yet read by Rosetta',
  },
  repeated_deficiency: {
    cite: '42 CFR 488.438(d)(2)-(3)',
    quote: [
      'CMS does and the State must increase the per day penalty amount for any repeated deficiencies for which a lower level penalty amount was previously imposed',
      'Repeated deficiencies are deficiencies in the same regulatory grouping of requirements found at the last survey, subsequently corrected, and found again at the next survey.',
    ],
    source_url: 'https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-G/part-488/subpart-F/section-488.438',
    read_on: '2026-12-10',
    read_by: 'eCFR (current to 2026-12-08), read first-hand by Luminar 2026-12-10: both quotes match verbatim; not yet read by Rosetta',
  },
});

export const INVERSION_DEFINITIONS = Object.freeze({
  standard_survey_overdue: {
    label: 'Standard survey overdue: more than 15 months since the last standard survey, as of the newest survey date anywhere in the release (how current the release is)',
    domains: ['law_text', 'cms_record'],
    law: LAW.survey_interval,
    unproven: [
      'a standard survey done after the newest survey in this release would not show yet',
      'CMS lists one date per survey; the law counts from the last day of the survey',
      'complaint surveys are not standard surveys and do not reset the 15 months',
    ],
  },
  standard_survey_gap_over_15_months: {
    label: 'More than 15 months between the last two standard surveys (both on or after 2022-01-01, after the federal survey pause)',
    domains: ['law_text', 'cms_record'],
    law: LAW.survey_interval,
    unproven: ['whether CMS granted any extension or waiver for this facility', 'CMS lists one date per survey; the law counts from the last day of the survey'],
  },
  state_average_interval_over_12_months: {
    label: "Atlas proxy, not the 42 CFR 488.308(d) computation: state average gap between each home's last two standard surveys in this release is over 12 months (pairs on or after 2022-01-01)",
    domains: ['law_text', 'cms_record'],
    law: LAW.survey_interval,
    unproven: [
      "the figure is a rolling proxy taken at this release; 42 CFR 488.308(d) computes the average at the end of each federal fiscal year, from the last day of each facility's most recent and previous standard surveys, and that computation is not in these files",
      'CMS lists one date per survey, not the last day of the survey',
    ],
  },
  // The ID is an address other records point to, so it stays. Being still
  // certified is not a missed step by itself: 488.410(a)(4) requires
  // termination only if the jeopardy has not been removed.
  immediate_jeopardy_still_certified: {
    label: 'Immediate jeopardy cited in a health inspection; removal dates not checked; termination within 23 days is required only if the jeopardy has not been removed',
    domains: ['law_text', 'cms_record'],
    law: LAW.immediate_jeopardy,
    unproven: [
      'whether a temporary manager was appointed (no public CMS file in this run carries it)',
      'whether and when the jeopardy was removed (federal tables carry no removal date, and the CMS correction date is not one)',
    ],
  },
  top_rating_with_immediate_jeopardy: {
    label: 'Five-star overall rating while carrying an immediate-jeopardy citation from a survey cycle the rating uses (cycle 1 or 2)',
    domains: ['cms_record'],
    law: null,
    unproven: ['how much the citation weighed in the rating (CMS publishes the method, not each home\'s calculation)'],
  },
  high_performing_icon_with_harm: {
    label: 'CMS shows its High Performing icon for a home that has a harm-level or worse citation in the file',
    domains: ['cms_record'],
    law: null,
    unproven: ['the period the icon covers versus the citation date (the file does not give the icon\'s period)'],
  },
  harm_without_penalty_in_window: {
    label: 'Harm-level or worse citation inside the penalty file\'s three-year window, and no fine or payment denial on record',
    domains: ['cms_record'],
    law: null,
    unproven: [
      'remedies the penalty file does not list (directed plans of correction, in-service training, state monitoring, temporary management)',
      'penalties still under appeal that CMS has not posted',
    ],
  },
  repeat_grouping_then_lower_fine: {
    label: 'Same deficiency category cited at two consecutive standard surveys, a fine after the first, and a lower fine after the second',
    domains: ['law_text', 'cms_record'],
    law: LAW.repeated_deficiency,
    unproven: [
      'the law speaks of the per-day amount; the file gives the total fine, not the per-day amount or whether it was per-instance',
      'which survey each fine answers (the penalty file does not name it)',
      'CMS deficiency category is used for "regulatory grouping"; the regulation does not say they are the same',
      'whether the earlier deficiency was "subsequently corrected" before the next survey',
    ],
  },
  citation_without_plan_of_correction: {
    label: 'CMS lists the citation as "Deficient, Provider has no plan of correction"',
    domains: ['cms_record'],
    law: null,
    unproven: ['how long the plan has been missing (the file gives the survey date only); each home carries the days from its oldest such survey to the newest survey in the release'],
  },
});

function text(v) {
  return v === null || v === undefined ? '' : String(v).trim();
}

function validDate(value) {
  const t = text(value);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(t)) return null;
  const [y, m, d] = t.split('-').map(Number);
  const back = new Date(Date.UTC(y, m - 1, d));
  return back.getUTCFullYear() === y && back.getUTCMonth() === m - 1 && back.getUTCDate() === d ? t : null;
}

// Calendar months: date + n months, clamped to the month's last day.
export function addMonths(date, months) {
  const [y, m, d] = date.split('-').map(Number);
  const total = (m - 1) + months;
  const ty = y + Math.floor(total / 12);
  const tm = ((total % 12) + 12) % 12;
  const last = new Date(Date.UTC(ty, tm + 1, 0)).getUTCDate();
  return `${String(ty).padStart(4, '0')}-${String(tm + 1).padStart(2, '0')}-${String(Math.min(d, last)).padStart(2, '0')}`;
}

function daysBetween(a, b) {
  return Math.round((Date.parse(`${b}T00:00:00Z`) - Date.parse(`${a}T00:00:00Z`)) / 86400000);
}

// providers: Map<ccn, { state, name, overall_rating, high_performing_icon,
//   last_standard_survey, previous_standard_survey }>
// citations: [{ ccn, survey_date, tag, scope_severity_code,
//   inspection_cycle, standard_deficiency, deficiency_category,
//   deficiency_corrected, ref }]
// penalties: [{ ccn, penalty_date, penalty_type, fine_amount, ref }]
// releaseDate: the CMS processing date of the release (YYYY-MM-DD).
export function findInversions({ providers, citations, penalties, releaseDate }) {
  if (!validDate(releaseDate)) throw new Error('findInversions requires releaseDate YYYY-MM-DD');
  const found = Object.fromEntries(Object.keys(INVERSION_DEFINITIONS).map((k) => [k, []]));
  const citesBy = new Map();
  for (const c of citations) {
    if (!citesBy.has(c.ccn)) citesBy.set(c.ccn, []);
    citesBy.get(c.ccn).push(c);
  }
  const pensBy = new Map();
  for (const p of penalties) {
    if (!pensBy.has(p.ccn)) pensBy.set(p.ccn, []);
    pensBy.get(p.ccn).push(p);
  }
  const windowStart = addMonths(releaseDate, -36);
  // How current the release is: the newest survey date it holds.
  const dataThrough = citations.reduce((m, c) => (c.survey_date > m ? c.survey_date : m), '');

  const stateGaps = new Map();
  for (const ccn of [...providers.keys()].sort()) {
    const pv = providers.get(ccn);
    const cites = citesBy.get(ccn) ?? [];
    const pens = pensBy.get(ccn) ?? [];
    const base = { ccn, state: pv.state, name_as_listed: pv.name };
    const last = validDate(pv.last_standard_survey);
    const prev = validDate(pv.previous_standard_survey);

    if (last) {
      const due = addMonths(last, 15);
      if (dataThrough && due < dataThrough) {
        found.standard_survey_overdue.push({ ...base, last_standard_survey: last, fifteen_months_after: due, days_past_due_at_newest_survey_in_release: daysBetween(due, dataThrough) });
      }
    }
    if (last && prev && prev >= '2022-01-01') {
      const gap = daysBetween(prev, last);
      if (!stateGaps.has(pv.state)) stateGaps.set(pv.state, []);
      stateGaps.get(pv.state).push(gap);
      if (addMonths(prev, 15) < last) {
        found.standard_survey_gap_over_15_months.push({ ...base, previous_standard_survey: prev, last_standard_survey: last, days_between: gap });
      }
    }

    const ij = cites.filter((c) => IMMEDIATE_JEOPARDY.has(c.scope_severity_code));
    if (ij.length) {
      const fines = pens.filter((p) => p.penalty_type === 'Fine').length;
      const denials = pens.filter((p) => p.penalty_type === 'Payment Denial').length;
      found.immediate_jeopardy_still_certified.push({
        ...base,
        immediate_jeopardy_citations: ij.length,
        survey_dates: [...new Set(ij.map((c) => c.survey_date))].sort(),
        fines_on_record: fines,
        payment_denials_on_record: denials,
        refs: ij.map((c) => c.ref),
      });
      const ratedIj = ij.filter((c) => c.inspection_cycle === 1 || c.inspection_cycle === 2);
      if (pv.overall_rating === '5' && ratedIj.length) {
        found.top_rating_with_immediate_jeopardy.push({ ...base, overall_rating: 5, immediate_jeopardy_citations_in_rated_cycles: ratedIj.length, survey_dates: [...new Set(ratedIj.map((c) => c.survey_date))].sort(), refs: ratedIj.map((c) => c.ref) });
      }
    }

    const harm = cites.filter((c) => HARM_OR_WORSE.has(c.scope_severity_code));
    if (pv.high_performing_icon === 'Y' && harm.length) {
      found.high_performing_icon_with_harm.push({ ...base, harm_or_worse_citations: harm.length, survey_dates: [...new Set(harm.map((c) => c.survey_date))].sort(), refs: harm.map((c) => c.ref) });
    }
    const harmInWindow = harm.filter((c) => c.survey_date >= windowStart);
    if (harmInWindow.length && pens.length === 0) {
      found.harm_without_penalty_in_window.push({ ...base, harm_or_worse_citations_in_window: harmInWindow.length, window_start: windowStart, survey_dates: [...new Set(harmInWindow.map((c) => c.survey_date))].sort(), refs: harmInWindow.map((c) => c.ref) });
    }

    const noPlan = cites.filter((c) => c.deficiency_corrected === 'Deficient, Provider has no plan of correction');
    if (noPlan.length) {
      const oldest = noPlan.map((c) => c.survey_date).sort()[0];
      found.citation_without_plan_of_correction.push({ ...base, citations: noPlan.length, oldest_survey_date: oldest, days_from_oldest_to_newest_survey_in_release: daysBetween(oldest, dataThrough), refs: noPlan.map((c) => c.ref) });
    }

    // repeat grouping, then a lower fine
    const standardDates = [...new Set(cites.filter((c) => c.standard_deficiency === 'Y').map((c) => c.survey_date))].sort();
    const fines = pens.filter((p) => p.penalty_type === 'Fine' && validDate(p.penalty_date)).sort((a, b) => a.penalty_date.localeCompare(b.penalty_date) || a.ref.offset - b.ref.offset);
    for (let i = 0; i + 1 < standardDates.length; i += 1) {
      const s1 = standardDates[i];
      const s2 = standardDates[i + 1];
      const groups = (d) => new Set(cites.filter((c) => c.survey_date === d && c.standard_deficiency === 'Y').map((c) => c.deficiency_category));
      const g1 = groups(s1);
      const repeated = [...groups(s2)].filter((g) => g1.has(g)).sort();
      if (!repeated.length) continue;
      const before = fines.filter((f) => f.penalty_date >= s1 && f.penalty_date < s2);
      const after = fines.filter((f) => f.penalty_date >= s2 && (i + 2 >= standardDates.length || f.penalty_date < standardDates[i + 2]));
      if (!before.length || !after.length) continue;
      const f1 = before[before.length - 1];
      const f2 = after[0];
      if (Number(f2.fine_amount) < Number(f1.fine_amount)) {
        found.repeat_grouping_then_lower_fine.push({
          ...base,
          first_survey: s1,
          next_survey: s2,
          categories_cited_at_both: repeated,
          earlier_fine: { penalty_date: f1.penalty_date, fine_amount: Number(f1.fine_amount), ref: f1.ref },
          later_fine: { penalty_date: f2.penalty_date, fine_amount: Number(f2.fine_amount), ref: f2.ref },
        });
      }
    }
  }

  const stateAverages = [...stateGaps.entries()].map(([state, gaps]) => ({
    state,
    homes: gaps.length,
    average_days_between_last_two_standard_surveys: Math.round(gaps.reduce((a, b) => a + b, 0) / gaps.length),
  })).sort((a, b) => a.state.localeCompare(b.state));
  // 12 months as days: 365, stated as the comparison used
  for (const row of stateAverages) {
    if (row.average_days_between_last_two_standard_surveys > 365) found.state_average_interval_over_12_months.push({ ...row, compared_with_days: 365 });
  }

  const findings = Object.entries(INVERSION_DEFINITIONS).map(([id, def]) => {
    const items = found[id];
    const unit = COUNT_UNITS[id] ?? COUNT_UNITS.default;
    // count = distinct entities in the finding's own record set (homes by
    // CCN, jurisdictions by state). When one entity has several items
    // (repeat_grouping_then_lower_fine lists survey pairs), the item count
    // is stated separately under its own unit, never as the count.
    const entitiesByState = {};
    for (const item of items) (entitiesByState[item.state] ??= new Set()).add(item[unit.key]);
    const body = {
      definition_id: `atlas.inversion.${id}`,
      definition_version: '1.1.0',
      ...def,
      count: new Set(items.map((i) => i[unit.key])).size,
      count_unit: unit.count_unit,
      item_count: items.length,
      item_unit: unit.item_unit,
      by_state: Object.fromEntries(Object.entries(entitiesByState).sort(([a], [b]) => a.localeCompare(b)).map(([st, set]) => [st, set.size])),
      items,
    };
    assertCountUnit(body, unit);
    return { ...body, finding_hash: sha256(body) };
  });
  return {
    engine: INVERSIONS_ENGINE,
    release_date: releaseDate,
    newest_survey_in_release: dataThrough,
    penalty_window_start: windowStart,
    state_average_survey_gaps: stateAverages,
    findings,
    findings_hash: sha256(findings.map((f) => f.finding_hash)),
  };
}

// Shape gate-admitted CMS records into the inputs findInversions reads.
// Only admitted records are used; the gate's holds stay in its report.
export function inversionInputsFromGate(records, gate) {
  const byRef = new Map(records.map((r) => [`${r.stream_id}\u0000${r.offset}`, r]));
  const citations = [];
  const penalties = [];
  for (const a of gate.admitted) {
    const p = byRef.get(`${a.ref.stream_id}\u0000${a.ref.offset}`).payload;
    const ref = { stream_id: a.ref.stream_id, offset: Number(a.ref.offset) };
    const ccn = a.joinable_ids.cms_certification_number_ccn;
    if (a.lane_id === 'cms_health_deficiency') {
      citations.push({ ccn, survey_date: a.source_date, scope_severity_code: text(p.scope_severity_code), inspection_cycle: Number(p.inspection_cycle), standard_deficiency: text(p.standard_deficiency), deficiency_category: text(p.deficiency_category), deficiency_corrected: text(p.deficiency_corrected), ref });
    } else if (a.lane_id === 'cms_penalty') {
      penalties.push({ ccn, penalty_date: a.source_date, penalty_type: text(p.penalty_type), fine_amount: Number(p.fine_amount) || 0, ref });
    }
  }
  return { citations, penalties };
}
