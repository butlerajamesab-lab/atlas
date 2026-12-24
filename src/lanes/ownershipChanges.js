// Nursing-home ownership changes, before and after (key:
// docs/keys/owner-changes/SNF_OWNERSHIP_CHANGES_KEY_v0.2.json).
//
// For each gate-admitted change of ownership (one row of CMS's SNF
// Change of Ownership file), on the buyer CCN:
//   - who sold, who bought, the effective date, and the IDs that join
//     them to other records (CCN, enrollment ID, associate ID, NPI);
//   - staffing in the 4 whole calendar quarters before and after the
//     sale quarter, read from Atlas's existing PBJ staffing lane rows;
//   - health surveys and citations in the same windows, where the CMS
//     release covers them;
//   - beside each, the same measures for homes in the same state with
//     no row in the change-of-ownership file, over the same quarters.
//
// It shows what was recorded after a sale, never that the sale caused
// it. No score, rank or weighting: counts and ratios of file sums are
// shown beside each other.

import crypto from 'node:crypto';

export const OWNERSHIP_CHANGES_ENGINE = Object.freeze({ id: 'atlas.lanes.ownership_changes', version: '0.2.0' });

export const HARM_OR_WORSE = new Set(['G', 'H', 'I', 'J', 'K', 'L']);
export const MIN_SUMMED_DAYS = 300;
export const STAFFING_QUARTERS = Object.freeze({ first: '2017Q1', last: '2026Q2' });
export const INSPECTION_COVERAGE = Object.freeze({ first_day: '2024-01-01', last_day: '2026-09-30' });

const sha256 = (value) => crypto.createHash('sha256').update(typeof value === 'string' ? value : JSON.stringify(value)).digest('hex');

export function quarterOf(isoDate) {
  const m = /^(\d{4})-(\d{2})-\d{2}$/.exec(isoDate);
  if (!m) throw new Error(`quarterOf needs YYYY-MM-DD, got ${isoDate}`);
  return `${m[1]}Q${Math.floor((Number(m[2]) - 1) / 3) + 1}`;
}

export function shiftQuarter(q, n) {
  const [y, k] = q.split('Q').map(Number);
  const idx = y * 4 + (k - 1) + n;
  return `${Math.floor(idx / 4)}Q${(idx % 4) + 1}`;
}

export function quarterDays(q) {
  const [y, k] = q.split('Q').map(Number);
  const startMonth = (k - 1) * 3 + 1;
  const first = `${y}-${String(startMonth).padStart(2, '0')}-01`;
  const lastDay = new Date(Date.UTC(y, startMonth + 2, 0)).getUTCDate();
  const last = `${y}-${String(startMonth + 2).padStart(2, '0')}-${String(lastDay).padStart(2, '0')}`;
  return { first, last };
}

export function saleWindows(effectiveDate) {
  const sale = quarterOf(effectiveDate);
  const before = [-4, -3, -2, -1].map((n) => shiftQuarter(sale, n));
  const after = [1, 2, 3, 4].map((n) => shiftQuarter(sale, n));
  return {
    sale_quarter: sale,
    before: { quarters: before, first_day: quarterDays(before[0]).first, last_day: quarterDays(before[3]).last },
    after: { quarters: after, first_day: quarterDays(after[0]).first, last_day: quarterDays(after[3]).last },
  };
}

const round4 = (n) => Math.round(n * 10000) / 10000;

// pbjRows: Map ccn -> Map quarter -> { state, resident_days, rn_hours, total_nurse_hours, days_summed }
function staffingFor(pbjRows, ccn, quarters) {
  if (quarters[0] < STAFFING_QUARTERS.first || quarters[3] > STAFFING_QUARTERS.last) return { status: 'not_covered_by_pbj' };
  const byQ = pbjRows.get(ccn);
  const present = quarters.filter((q) => byQ?.has(q));
  let days = 0; let residentDays = 0; let rn = 0; let total = 0;
  for (const q of present) {
    const r = byQ.get(q);
    days += r.days_summed; residentDays += r.resident_days; rn += r.rn_hours; total += r.total_nurse_hours;
  }
  const base = { quarters_present: present.length, days_summed: days, resident_days: round4(residentDays) };
  if (present.length < 4 || days < MIN_SUMMED_DAYS || residentDays <= 0) return { status: 'incomplete', ...base };
  return {
    status: 'complete', ...base,
    total_nurse_hours_per_resident_day: round4(total / residentDays),
    rn_hours_per_resident_day: round4(rn / residentDays),
  };
}

function pooledStaffing(stateQuarterSums, state, quarters) {
  let residentDays = 0; let rn = 0; let total = 0; let homeQuarters = 0; const homes = new Set();
  for (const q of quarters) {
    const s = stateQuarterSums.get(`${state}|${q}`);
    if (!s) continue;
    residentDays += s.resident_days; rn += s.rn_hours; total += s.total_nurse_hours; homeQuarters += s.ccns.size;
    for (const c of s.ccns) homes.add(c);
  }
  if (residentDays <= 0) return { status: 'no_comparison_rows' };
  return {
    status: 'complete',
    homes: homes.size,
    home_quarters: homeQuarters,
    resident_days: round4(residentDays),
    total_nurse_hours_per_resident_day: round4(total / residentDays),
    rn_hours_per_resident_day: round4(rn / residentDays),
  };
}

function inspectionCovered(window) {
  return window.first_day >= INSPECTION_COVERAGE.first_day && window.last_day <= INSPECTION_COVERAGE.last_day;
}

function inspectionsFor(surveysBy, citesBy, ccn, window) {
  if (!inspectionCovered(window)) return { status: 'not_covered_by_this_release' };
  const inW = (d) => d >= window.first_day && d <= window.last_day;
  const surveys = (surveysBy.get(ccn) ?? []).filter((s) => inW(s.survey_date) && s.type.startsWith('Health'));
  const cites = (citesBy.get(ccn) ?? []).filter((c) => inW(c.survey_date));
  return {
    status: 'covered',
    health_surveys: new Set(surveys.map((s) => `${s.survey_date}|${s.type}`)).size,
    health_citations: cites.length,
    harm_or_worse_citations: cites.filter((c) => HARM_OR_WORSE.has(c.scope_severity_code)).length,
  };
}

function pooledInspections(compHomesByState, surveysBy, citesBy, state, window) {
  if (!inspectionCovered(window)) return { status: 'not_covered_by_this_release' };
  const homes = compHomesByState.get(state) ?? [];
  let surveys = 0; let cites = 0; let harm = 0;
  for (const ccn of homes) {
    const r = inspectionsFor(surveysBy, citesBy, ccn, window);
    surveys += r.health_surveys; cites += r.health_citations; harm += r.harm_or_worse_citations;
  }
  return { status: 'covered', homes: homes.length, health_surveys: surveys, health_citations: cites, harm_or_worse_citations: harm };
}

// sales: gate-admitted change-of-ownership payloads.
// pbj: array of PBJ lane rows { ccn, state, quarter, days_summed, resident_days, rn_hours, total_nurse_hours }.
// citations: [{ ccn, state, survey_date, scope_severity_code }] from one CMS release.
// surveys: [{ ccn, survey_date, type }] from the same release's Inspection Dates file.
// releaseHomes: Map ccn -> state for homes in that release (comparison set for inspections).
export function buildOwnershipChanges({ sales, pbj, citations, surveys, releaseHomes }) {
  const soldCcns = new Set();
  for (const s of sales) { soldCcns.add(s.buyer_ccn); if (s.seller_ccn) soldCcns.add(s.seller_ccn); }

  const pbjRows = new Map();
  const stateQuarterSums = new Map();
  const pbjState = new Map();
  for (const r of pbj) {
    if (!pbjRows.has(r.ccn)) pbjRows.set(r.ccn, new Map());
    pbjRows.get(r.ccn).set(r.quarter, r);
    if (r.state) pbjState.set(r.ccn, r.state);
    if (soldCcns.has(r.ccn) || !r.state) continue;
    const k = `${r.state}|${r.quarter}`;
    if (!stateQuarterSums.has(k)) stateQuarterSums.set(k, { resident_days: 0, rn_hours: 0, total_nurse_hours: 0, ccns: new Set() });
    const s = stateQuarterSums.get(k);
    s.resident_days += r.resident_days; s.rn_hours += r.rn_hours; s.total_nurse_hours += r.total_nurse_hours; s.ccns.add(r.ccn);
  }

  const citesBy = new Map();
  for (const c of citations) { if (!citesBy.has(c.ccn)) citesBy.set(c.ccn, []); citesBy.get(c.ccn).push(c); }
  const surveysBy = new Map();
  for (const s of surveys) { if (!surveysBy.has(s.ccn)) surveysBy.set(s.ccn, []); surveysBy.get(s.ccn).push(s); }
  const compHomesByState = new Map();
  for (const [ccn, state] of [...releaseHomes.entries()].sort(([a], [b]) => a.localeCompare(b))) {
    if (soldCcns.has(ccn) || !state) continue;
    if (!compHomesByState.has(state)) compHomesByState.set(state, []);
    compHomesByState.get(state).push(ccn);
  }

  const rows = [...sales]
    .sort((a, b) => a.buyer_ccn.localeCompare(b.buyer_ccn) || a.effective_date.localeCompare(b.effective_date) || a.buyer_enrollment_id.localeCompare(b.buyer_enrollment_id))
    .map((s) => {
      const w = saleWindows(s.effective_date);
      const state = releaseHomes.get(s.buyer_ccn) || pbjState.get(s.buyer_ccn) || s.buyer_enrollment_state;
      return {
        buyer_ccn: s.buyer_ccn,
        state,
        state_source: releaseHomes.has(s.buyer_ccn) ? 'cms_release_citation_or_survey_rows' : pbjState.has(s.buyer_ccn) ? 'pbj_rows' : 'buyer_enrollment_state',
        effective_date: s.effective_date,
        chow_type: s.chow_type_text,
        seller: { organization_name: s.seller_organization_name, doing_business_as: s.seller_doing_business_as_name, enrollment_id: s.seller_enrollment_id, associate_id: s.seller_associate_id, npi: s.seller_npi, ccn: s.seller_ccn },
        buyer: { organization_name: s.buyer_organization_name, doing_business_as: s.buyer_doing_business_as_name, enrollment_id: s.buyer_enrollment_id, associate_id: s.buyer_associate_id, npi: s.buyer_npi, ccn: s.buyer_ccn },
        windows: w,
        staffing: {
          before: staffingFor(pbjRows, s.buyer_ccn, w.before.quarters),
          after: staffingFor(pbjRows, s.buyer_ccn, w.after.quarters),
          comparison_before: pooledStaffing(stateQuarterSums, state, w.before.quarters),
          comparison_after: pooledStaffing(stateQuarterSums, state, w.after.quarters),
        },
        inspections: {
          before: inspectionsFor(surveysBy, citesBy, s.buyer_ccn, w.before),
          after: inspectionsFor(surveysBy, citesBy, s.buyer_ccn, w.after),
          comparison_before: pooledInspections(compHomesByState, surveysBy, citesBy, state, w.before),
          comparison_after: pooledInspections(compHomesByState, surveysBy, citesBy, state, w.after),
        },
        not_proven: 'what changed after the sale, not that the sale caused it; inspection counts depend on when surveys happened; PBJ hours are what homes submitted',
      };
    });

  const tally = (pick) => rows.reduce((m, r) => { const k = pick(r); m[k] = (m[k] ?? 0) + 1; return m; }, {});
  const summary = {
    sales: rows.length,
    staffing_both_windows_complete: rows.filter((r) => r.staffing.before.status === 'complete' && r.staffing.after.status === 'complete').length,
    staffing_before_status: tally((r) => r.staffing.before.status),
    staffing_after_status: tally((r) => r.staffing.after.status),
    inspections_both_windows_covered: rows.filter((r) => r.inspections.before.status === 'covered' && r.inspections.after.status === 'covered').length,
    comparison_homes_never_in_chow_file: [...compHomesByState.values()].reduce((n, l) => n + l.length, 0),
  };
  const rowsHash = sha256(rows);
  return { engine: OWNERSHIP_CHANGES_ENGINE, summary, rows, rows_hash: rowsHash };
}
