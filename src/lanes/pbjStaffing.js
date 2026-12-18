// CMS Payroll Based Journal staffing lane (engine atlas.lanes.cms_pbj_staffing 1.0.0).
//
// Input: records from the cms_pbj_daily_nurse_staffing lane, after the
// foundation gate (one row per home per day; a day reported twice is
// counted once). Output: one row per home per calendar quarter, with
// sums the source supports and each definition written next to it.
//
// No scores, no ranks, no "understaffed" label. Hours per resident
// day is a ratio of two sums the file carries; this lane does not say
// what level is enough. The federal staffing rule's tests (42 CFR
// 483.35) are not computed here: for example, the RN-8-hours rule in
// 483.35(b) allows waivers PBJ does not record. Where a count looks
// like a legal test, its definition says it is not one.
//
// Memory: the gate holds every record it is given, so the build script
// feeds one quarter at a time, in groups of whole CCNs. Grouping is
// safe because the lane key starts with the CCN: no duplicate can
// cross two groups.

import { runGate } from '../foundation/gate.js';

export const PBJ_STAFFING_ENGINE = Object.freeze({
  engine_id: 'atlas.lanes.cms_pbj_staffing',
  engine_version: '1.0.0',
});

const LANE = 'cms_pbj_daily_nurse_staffing';

// Which PBJ columns are summed into each group. The grouping is
// written out so anyone can re-add the columns. Checked against CMS's
// own published values (Provider Information, Nov 2026 release, which
// reports 2026 Q2): total nurse hours per resident day equals CMS's
// "Reported Total Nurse Staffing Hours per Resident per Day" within
// 0.001 for 14,319 of 14,326 homes, RN for 14,319, nurse aide for
// 14,321. CMS's figures for the other few differ (CMS does not say
// why in that file); this lane keeps the plain sums.
export const PBJ_GROUPS = Object.freeze({
  rn_hours: ['hrs_rn', 'hrs_rndon', 'hrs_rnadmin'],
  lpn_hours: ['hrs_lpn', 'hrs_lpnadmin'],
  nurse_aide_hours: ['hrs_cna', 'hrs_natrn', 'hrs_medaide'],
});
const CONTRACT = Object.freeze({
  rn_hours: ['hrs_rn_ctr', 'hrs_rndon_ctr', 'hrs_rnadmin_ctr'],
  lpn_hours: ['hrs_lpn_ctr', 'hrs_lpnadmin_ctr'],
  nurse_aide_hours: ['hrs_cna_ctr', 'hrs_natrn_ctr', 'hrs_medaide_ctr'],
});

export const PBJ_DEFINITIONS = Object.freeze({
  days_reported: 'days with a PBJ row for this CCN in this quarter, after the gate (a day reported twice counts once)',
  days_summed: 'reported days with census and every summed hour column present; only these days enter the sums and ratios below',
  resident_days: 'sum of the MDS census CMS gives for each summed day',
  rn_hours: 'sum of hrs_rn + hrs_rndon + hrs_rnadmin (RN, RN director of nursing, RN with administrative duties)',
  lpn_hours: 'sum of hrs_lpn + hrs_lpnadmin',
  nurse_aide_hours: 'sum of hrs_cna + hrs_natrn + hrs_medaide (certified aides, aides in training, medication aides)',
  total_nurse_hours: 'rn_hours + lpn_hours + nurse_aide_hours',
  contract_hours: 'the _ctr (contract) columns of the same groups on summed days; a blank or absent contract column is left out (2017 Q2 has no hrs_medaide_ctr), so contract sums can be partial for that quarter',
  hours_per_resident_day: 'each hour sum divided by resident_days, 4 decimals; null when resident_days is 0. A ratio of two file sums (unadjusted; CMS also publishes case-mix-adjusted figures, not used here), not a judgment of enough. Equals CMS reported HPRD for 14,319 of 14,326 homes in 2026 Q2',
  days_with_zero_rn_hours: 'summed days with census above 0 where rn_hours is 0. Not the 42 CFR 483.35(b) test: that rule counts 8 consecutive RN hours and allows waivers PBJ does not record',
  days_with_blank_cells: 'reported days where the census or any summed hour column is blank in the file; left out of every sum and ratio (blank is unknown, never read as 0)',
  incomplete_flag_days: "days the file itself flags in its 'incomplete' column (present in some quarters only)",
});

const round4 = (n) => Math.round(n * 10000) / 10000;
const round2 = (n) => Math.round(n * 100) / 100;

function blank(ccn, quarter, state) {
  return {
    ccn, quarter, state,
    name_as_listed: null,
    days_reported: 0,
    days_summed: 0,
    resident_days: 0,
    rn_hours: 0, lpn_hours: 0, nurse_aide_hours: 0,
    rn_contract_hours: 0, lpn_contract_hours: 0, nurse_aide_contract_hours: 0,
    days_with_zero_rn_hours: 0,
    days_with_blank_cells: 0,
    incomplete_flag_days: 0,
    first_day: null, last_day: null,
  };
}

// Adds one gated batch to `acc` (Map key ccn|quarter). Returns the
// batch's gate summary (counts only).
export function addPbjBatch(acc, records, { as_of: asOf }) {
  const gate = runGate(records, { as_of: asOf });
  const byRef = new Map(records.map((r) => [`${r.stream_id}\u0000${r.offset}`, r]));
  for (const admitted of gate.admitted) {
    if (admitted.lane_id !== LANE) continue;
    const p = byRef.get(`${admitted.ref.stream_id}\u0000${admitted.ref.offset}`).payload;
    const ccn = admitted.joinable_ids.cms_certification_number_ccn;
    const quarter = String(p.calendar_quarter ?? '').trim() || '(blank)';
    const key = `${ccn}|${quarter}`;
    if (!acc.has(key)) acc.set(key, blank(ccn, quarter, admitted.place));
    const row = acc.get(key);
    if (!row.name_as_listed && p.provider_name) row.name_as_listed = p.provider_name;
    row.days_reported += 1;
    // A day enters the sums only when its census and every summed hour
    // column are present. A day with a blank is counted in
    // days_with_blank_cells and left out of every sum and ratio, so a
    // blank is never read as zero hours or zero residents.
    const census = Number.isFinite(p.mds_census) ? p.mds_census : null;
    const summed = Object.values(PBJ_GROUPS).flat();
    if (census === null || summed.some((c) => p[c] === null || p[c] === undefined)) {
      row.days_with_blank_cells += 1;
    } else {
      row.days_summed += 1;
      row.resident_days += census;
      let rn = 0;
      for (const [group, cols] of Object.entries(PBJ_GROUPS)) {
        for (const c of cols) {
          row[group] += p[c];
          if (group === 'rn_hours') rn += p[c];
        }
        for (const c of CONTRACT[group]) {
          if (p[c] === null || p[c] === undefined) continue;
          row[`${group.replace('_hours', '')}_contract_hours`] += p[c];
        }
      }
      if (census > 0 && rn === 0) row.days_with_zero_rn_hours += 1;
    }
    if (String(p.incomplete_flag ?? '').trim() && !['0', 'N', 'n', 'false'].includes(String(p.incomplete_flag).trim())) row.incomplete_flag_days += 1;
    if (!row.first_day || admitted.source_date < row.first_day) row.first_day = admitted.source_date;
    if (!row.last_day || admitted.source_date > row.last_day) row.last_day = admitted.source_date;
  }
  const { admitted, held, ...summary } = gate;
  return summary;
}

export function finishPbjRows(acc) {
  return [...acc.values()]
    .map((r) => {
      const total = r.rn_hours + r.lpn_hours + r.nurse_aide_hours;
      const contract = r.rn_contract_hours + r.lpn_contract_hours + r.nurse_aide_contract_hours;
      const per = (h) => (r.resident_days > 0 ? round4(h / r.resident_days) : null);
      return {
        ...r,
        resident_days: round2(r.resident_days),
        rn_hours: round2(r.rn_hours),
        lpn_hours: round2(r.lpn_hours),
        nurse_aide_hours: round2(r.nurse_aide_hours),
        total_nurse_hours: round2(total),
        rn_contract_hours: round2(r.rn_contract_hours),
        lpn_contract_hours: round2(r.lpn_contract_hours),
        nurse_aide_contract_hours: round2(r.nurse_aide_contract_hours),
        total_contract_hours: round2(contract),
        rn_hours_per_resident_day: per(r.rn_hours),
        total_nurse_hours_per_resident_day: per(total),
        nurse_aide_hours_per_resident_day: per(r.nurse_aide_hours),
      };
    })
    .sort((a, b) => a.ccn.localeCompare(b.ccn) || a.quarter.localeCompare(b.quarter));
}
