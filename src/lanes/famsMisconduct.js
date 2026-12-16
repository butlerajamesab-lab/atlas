// TSA Federal Air Marshal Service misconduct lane
// (atlas.lanes.fams_misconduct 1.0.0).
//
// One released file: TSA's misconduct case records for the Federal Air
// Marshal Service, cases opened Nov 2002 to Feb 2012, released under
// FOIA and published by ProPublica on 2016-02-24. The rows come from
// docs/lanes/tsa-fams-misconduct-2002-2012.rows.json, extracted cell
// for cell by scripts/extract-fams-rows.py from the pinned .xlsx.
//
// What this lane does, in order:
//   1. every row goes through the foundation gate (src/foundation);
//      the lane declares no place, because TSA published no
//      office-to-state list for those years, so rows serve patterns
//      over time only
//   2. counts over admitted rows: by year, by field office (counts
//      only: office sizes are classified, so no rate or comparison),
//      outcomes by allegation
//   3. one finding on two domains (the oversight body's published
//      finding + the released records), and one record pattern on the
//      records alone, each with what is unproven
// Labels say what a finding rests on; they never decide whether it is
// shown (Alexander, 2026-12-10). No scores, no ranks, no rates, and no
// person is named: the file carries no names or employee IDs.
//
// Letter case and trailing spaces are folded in the open (FOLDING
// below) and every folded value lists its spellings as written.

import { sha256 } from '../substrate/canonical.js';
import { runGate } from '../foundation/gate.js';

export const FAMS_ENGINE = Object.freeze({
  engine_id: 'atlas.lanes.fams_misconduct',
  engine_version: '1.0.0',
});

export const FAMS_STREAM_ID = 'tsa_fams_misconduct_release_2016';
export const PINNED_SOURCE_SHA256 = '079a297ec1028f1d53bc4ffc562f2717a7c19df54bfe158aeb9a902fa806c265';

// TSA first published its Table of Offenses and Penalties in September
// 2011 (OIG-12-28, quoted below). The table's day of publication is not
// given, so every case opened before September 1, 2011 is counted as
// opened before any table existed. Cases opened in September 2011 or
// later may or may not have been decided under it: unproven.
export const TABLE_FIRST_PUBLISHED_MONTH = '2011-09';
const TABLE_CUTOFF = '2011-09-01';

export const OVERSIGHT = Object.freeze({
  report: 'DHS Office of Inspector General, OIG-12-28, "Allegations of Misconduct and Illegal Discrimination and Retaliation in the Federal Air Marshal Service", January 20, 2012',
  source_url: 'https://www.govinfo.gov/content/pkg/GOVPUB-HS-PURL-gpo33492/pdf/GOVPUB-HS-PURL-gpo33492.pdf',
  source_sha256: '9c3a1f10c8ab69a54f884d4e89c3f83a7ce9130dedcc07fec005b6d66b4dfde1',
  read_on: '2026-12-16',
  quotes: Object.freeze({
    single_allegation: Object.freeze({
      page: '21-22',
      text: 'We were unable to use OPA’s database to determine whether TSA or FAMS issued comparable penalties for common infractions. The database allows only one allegation to be selected and does not track the allegation upon which the final discipline is based.',
    }),
    recommended_capability: Object.freeze({
      page: 22,
      text: 'To generate reliable comparisons in a timely manner, the database should be capable of tracking and searching multiple allegations for each case, as well as the allegation(s) upon which the final disposition was based.',
    }),
    penalty_ranges_before_table: Object.freeze({
      page: 20,
      text: 'To ensure that discipline was issued consistently across field offices, OPA provided the proposing official with a range of possible penalties for an infraction.',
    }),
    table_published: Object.freeze({
      page: 26,
      text: 'TSA published a Table of Offenses and Penalties in September 2011, which includes offense descriptions, citations to relevant policies, and recommended penalties for each penalty range.',
    }),
  }),
  page_note: 'Printed page numbers, read from the page footers in a text extract of the govinfo PDF (pdftotext -layout). The single-allegation passage starts at the foot of page 21 and ends on page 22.',
});

// Who was responsible, as the oversight report names them. Offices
// only; no person.
export const HIERARCHY = Object.freeze([
  'Transportation Security Administration (TSA), the agency',
  'Federal Air Marshal Service (FAMS), part of TSA',
  'FAMS Office of Professional Accountability (OPA), FAMS headquarters: set the penalty range for each case before Sep 2011 and kept the case database the oversight report examined',
  'TSA Office of Inspection (OOI): investigates misconduct referred to it',
  'TSA Office of Professional Responsibility (OPR): adjudicates referred cases under the policies described in the oversight report; published the Table of Offenses and Penalties with the Office of Human Capital',
  'TSA Office of Human Capital (OHC)',
]);

// Wordings that, as written, are not a misconduct allegation. They are
// counted and shown, labeled, never dropped.
const NOT_MISCONDUCT_BY_OWN_WORDING = new Set(['VICTIM CASE', 'DEATH']);

export const FOLDING = Object.freeze({
  field_office: 'trim spaces, upper case ("WfO " -> "WFO")',
  allegation: 'trim spaces, upper case for grouping; shown with its most common spelling as written',
  final_disposition: 'trim spaces, upper case; "Suspension - N Day(s)" grouped as SUSPENSION, days kept apart',
});

const text = (value) => (value === null || value === undefined ? '' : String(value).trim());
const fold = (value) => text(value).toUpperCase();

function dispositionGroup(value) {
  const folded = fold(value);
  if (!folded) return { group: '(BLANK)', days: null };
  const suspension = /^SUSPENSION\s*-\s*(\d+)\s*DAYS?$/.exec(folded);
  if (suspension) return { group: 'SUSPENSION', days: Number(suspension[1]) };
  return { group: folded, days: null };
}

const bump = (map, key, by = 1) => { map[key] = (map[key] ?? 0) + by; };
const sortedObject = (map, compare) => Object.fromEntries(Object.entries(map).sort(compare ?? (([a], [b]) => a.localeCompare(b))));
const byCountThenName = ([a, x], [b, y]) => y - x || a.localeCompare(b);

export function famsRecords(document) {
  if (document?.source?.sha256 !== PINNED_SOURCE_SHA256) {
    throw new Error(`FAMS extract does not come from the pinned release ${PINNED_SOURCE_SHA256}`);
  }
  if (!Array.isArray(document.rows) || document.rows.length !== document.row_count) {
    throw new Error('FAMS extract row_count does not match its rows');
  }
  return document.rows.map((row) => ({ stream_id: FAMS_STREAM_ID, offset: String(row.sheet_row), payload: row }));
}

export function buildFamsLane(document, { as_of: asOf }) {
  const records = famsRecords(document);
  const gate = runGate(records, { as_of: asOf });
  const payloadByOffset = new Map(records.map((r) => [r.offset, r.payload]));
  const admitted = gate.admitted.map((a) => ({ ...a, payload: payloadByOffset.get(a.ref.offset) }));

  const byYear = {};
  const byOffice = {};
  const officeSpellings = {};
  const allegationSpellings = {};
  const allegationCounts = {};
  const outcomes = {};
  const suspensionDays = {};
  const yearColumnDisagrees = [];
  let before = 0;
  let onOrAfter = 0;
  let rowsWithOneAllegation = 0;
  for (const row of admitted) {
    const { payload, source_date: date } = row;
    const year = date.slice(0, 4);
    bump(byYear, year);
    if (String(payload.year) !== year) yearColumnDisagrees.push(row.ref.offset);
    const office = fold(payload.field_office);
    bump(byOffice, office);
    officeSpellings[office] ??= {};
    bump(officeSpellings[office], String(payload.field_office));
    const allegation = fold(payload.allegation);
    if (allegation) rowsWithOneAllegation += 1;
    bump(allegationCounts, allegation);
    allegationSpellings[allegation] ??= {};
    bump(allegationSpellings[allegation], text(payload.allegation));
    const { group, days } = dispositionGroup(payload.final_disposition);
    outcomes[allegation] ??= {};
    bump(outcomes[allegation], group);
    if (days !== null) { suspensionDays[allegation] ??= {}; bump(suspensionDays[allegation], String(days)); }
    if (date < TABLE_CUTOFF) before += 1; else onOrAfter += 1;
  }

  const shownAs = (allegation) => Object.entries(allegationSpellings[allegation]).sort(byCountThenName)[0][0];
  const allegations = Object.keys(allegationCounts).sort().map((allegation) => ({
    allegation: shownAs(allegation),
    folded: allegation,
    spellings_as_written: sortedObject(allegationSpellings[allegation], byCountThenName),
    cases: allegationCounts[allegation],
    not_misconduct_by_own_wording: NOT_MISCONDUCT_BY_OWN_WORDING.has(allegation),
    outcomes: sortedObject(outcomes[allegation], byCountThenName),
    suspension_days: suspensionDays[allegation] ? sortedObject(suspensionDays[allegation], ([a], [b]) => Number(a) - Number(b)) : {},
  }));

  const dates = admitted.map((a) => a.source_date).sort();
  const headerAllegationColumns = (document.source.header_as_written ?? []).filter((h) => /allegation/i.test(h));
  const criminalConduct = allegations.find((a) => a.folded === 'CRIMINAL CONDUCT');
  const noActionOrCounsel = ['NO FURTHER ACTION', 'LETTER OF COUNSEL', 'VERBAL COUNSEL']
    .reduce((sum, outcome) => sum + (criminalConduct?.outcomes[outcome] ?? 0), 0);

  const findings = [
    {
      finding_id: 'atlas.fams.single_allegation_record',
      label: 'two domains: oversight finding + released records',
      domains: ['oversight_finding', 'agency_record'],
      oversight: { cite: OVERSIGHT.report, quote: OVERSIGHT.quotes.single_allegation, also: OVERSIGHT.quotes.recommended_capability },
      record: {
        allegation_columns_in_release: headerAllegationColumns,
        admitted_rows: admitted.length,
        rows_with_exactly_one_allegation: rowsWithOneAllegation,
        statement: `The released file has ${headerAllegationColumns.length} allegation column, and each of its ${rowsWithOneAllegation} admitted rows carries one allegation value. No column records the allegation the final discipline was based on.`,
      },
      unproven: [
        'whether any case involved more than one allegation (the record cannot show it, which is the oversight finding)',
        'which allegation each final disposition was based on',
        'whether TSA\'s case tracking after 2012 records more than one allegation (OPR was building a shared database, per the report): only newer records can show it',
        'that this released file is a full copy of the database the report examined: the report sampled 2,676 records, Sep 2005 to Feb 2011',
      ],
      responsible: HIERARCHY,
    },
    {
      finding_id: 'atlas.fams.criminal_conduct_outcomes',
      label: 'one domain: record pattern',
      domains: ['agency_record'],
      record: {
        allegation: criminalConduct?.allegation ?? null,
        cases: criminalConduct?.cases ?? 0,
        outcomes: criminalConduct?.outcomes ?? {},
        ended_in_no_further_action_or_counsel: noActionOrCounsel,
        statement: criminalConduct
          ? `${noActionOrCounsel} of ${criminalConduct.cases} cases recorded as "${criminalConduct.allegation}" ended in no further action, a letter of counsel or verbal counsel.`
          : 'no criminal conduct cases in the admitted rows',
      },
      unproven: [
        'the facts of any case: the file holds one allegation word per case, not what happened',
        'whether any outcome departed from a rule: no Table of Offenses and Penalties existed before Sep 2011, and the per-case penalty ranges OPA set are not in the file',
        'whether criminal charges were handled elsewhere (courts, other agencies): not in this file',
      ],
      responsible: HIERARCHY,
    },
  ];

  const body = {
    engine: FAMS_ENGINE,
    as_of: asOf,
    source: document.source,
    folding: FOLDING,
    gate: {
      status: gate.status,
      run_hash: gate.run_hash,
      records_in: gate.records_in,
      admitted: gate.admitted_count,
      held: gate.held_count,
      lanes: gate.lanes,
      // Held rows are shown beside every result, cell for cell as
      // written, so totals with and without them can both be checked.
      held_rows: gate.held.map((h) => ({ sheet_row: h.ref.offset, held: h.held, detail: h.detail, as_written: payloadByOffset.get(h.ref.offset) })),
    },
    totals: {
      admitted_rows: admitted.length,
      first_date_opened: dates[0] ?? null,
      last_date_opened: dates[dates.length - 1] ?? null,
      year_column_disagrees_with_date: yearColumnDisagrees.length,
      not_misconduct_by_own_wording: allegations.filter((a) => a.not_misconduct_by_own_wording).reduce((s, a) => s + a.cases, 0),
    },
    cases_by_year: sortedObject(byYear),
    cases_by_field_office: {
      note: 'Counts only. Office sizes are classified, so these counts are not rates and must not be compared between offices. No office is placed in a state.',
      counts: sortedObject(byOffice, byCountThenName),
      spellings_as_written: sortedObject(Object.fromEntries(Object.entries(officeSpellings).map(([k, v]) => [k, sortedObject(v, byCountThenName)]))),
    },
    penalty_table_window: {
      table_first_published: TABLE_FIRST_PUBLISHED_MONTH,
      source: OVERSIGHT.quotes.table_published,
      before_the_table: OVERSIGHT.quotes.penalty_ranges_before_table,
      cases_opened_before_2011_09_01: before,
      cases_opened_2011_09_01_or_later: onOrAfter,
      rule: 'No case opened before 2011-09-01 is compared against a penalty table: none had been published. Later cases are not compared either until the table text is obtained.',
    },
    allegations,
    findings,
  };
  return { ...body, run_hash: sha256(body) };
}
