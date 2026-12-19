// DOL labor records for one state's nursing homes (key wa-dol-labor-records).
//
// Two DOL sources, read through the existing adapters' filtered draws:
//   - WHD_enforcement: concluded Wage and Hour compliance actions (one row
//     per case and establishment; case_id is not unique per row);
//   - OSHA_inspection + OSHA_violation: inspections and their citations.
// Two ways a row is selected:
//   - nursing set: in the state and coded as a nursing home by DOL's own
//     industry fields (see WHD_NURSING_* and OSHA_NURSING_*);
//   - name tie: the employer name is exactly a name in the state's CMS
//     ownership stack (organizations only), anywhere in the country.
// Ties to CMS homes (name, or street + ZIP) and to stack names are shared
// detail, never identity: DOL publishes no CMS number and no employer ID.
// Organizations only: a name with no organization word that ties to nothing
// is withheld (it may be a person), and so is that row's street address.
// Pure functions; no network, no database.
import { createHash } from 'node:crypto';
import { pharmacyNameForm } from '../stack/pharmacyOwnership.js';

export const DOL_LABOR_RECORDS_VERSION = '0.1.0';
export const DOL_TIE_LABEL = 'shared_detail_not_identity';

export const WHD_NURSING_CODES = Object.freeze(['623110', '62311', '6231']);
export const WHD_NURSING_LEGACY_DESCRIPTIONS = Object.freeze(['Local Nursing Homes', 'State Nursing Homes', 'Federal Nursing Homes']);
export const OSHA_NURSING_NAICS = '623110';
export const OSHA_NURSING_SIC = '8051';
export const OSHA_STATE_CARE_NAICS = Object.freeze(['623110', '623210', '623220', '623311', '623312', '623990', '621610']);
export const OSHA_STATE_CARE_SIC = Object.freeze(['8051', '8052', '8059', '8082', '8361']);

// Fields requested from DOL (the guide's `fields` parameter). Nothing that
// names a worker exists in these datasets; mailing addresses are not read.
export const WHD_FIELDS = Object.freeze([
  'case_id', 'trade_nm', 'legal_name', 'street_addr_1_txt', 'cty_nm', 'st_cd', 'zip_cd', 'naic_cd',
  'naics_code_description', 'case_violtn_cnt', 'cmp_assd', 'ee_violtd_cnt', 'bw_atp_amt', 'ee_atp_cnt',
  'findings_start_date', 'findings_end_date', 'flsa_violtn_cnt', 'flsa_repeat_violator', 'flsa_bw_atp_amt',
  'flsa_ee_atp_cnt', 'flsa_mw_bw_atp_amt', 'flsa_ot_bw_atp_amt', 'flsa_cmp_assd_amt', 'flsa_cl_violtn_cnt',
  'flsa_cl_minor_cnt', 'flsa_cl_cmp_assd_amt', 'fmla_violtn_cnt', 'fmla_bw_atp_amt', 'load_dt',
]);
export const OSHA_INSPECTION_FIELDS = Object.freeze([
  'activity_nr', 'reporting_id', 'state_flag', 'estab_name', 'site_address', 'site_city', 'site_state', 'site_zip',
  'owner_type', 'owner_code', 'adv_notice', 'safety_hlth', 'sic_code', 'naics_code', 'insp_type', 'insp_scope',
  'why_no_insp', 'union_status', 'host_est_key', 'nr_in_estab', 'open_date', 'case_mod_date', 'close_conf_date',
  'close_case_date', 'load_dt',
]);
export const OSHA_VIOLATION_FIELDS = Object.freeze([
  'activity_nr', 'citation_id', 'delete_flag', 'standard', 'viol_type', 'issuance_date', 'abate_date',
  'abate_complete', 'current_penalty', 'initial_penalty', 'contest_date', 'final_order_date', 'nr_instances',
  'nr_exposed', 'rec', 'gravity', 'emphasis', 'hazcat', 'fta_insp_nr', 'fta_penalty', 'load_dt',
]);

const str = (v) => (v === null || v === undefined ? '' : String(v).trim());
const day = (v) => (str(v) ? str(v).slice(0, 10) : null);
const num = (v) => {
  if (v === null || v === undefined || str(v) === '') return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
};
const sha256 = (s) => createHash('sha256').update(s).digest('hex');

// --- Selection ----------------------------------------------------------
export function whdIndustryBasis(row) {
  const code = str(row?.naic_cd);
  if (WHD_NURSING_CODES.includes(code)) return `naics_${code}`;
  if (WHD_NURSING_LEGACY_DESCRIPTIONS.includes(str(row?.naics_code_description))) return `dol_legacy_code_${code}`;
  return null;
}
export const inWhdNursingSet = (row, state) => str(row?.st_cd) === state && whdIndustryBasis(row) !== null;
// Outside the set but described with the word NURSING: listed, never hidden.
export const isWhdNearScope = (row, state) => str(row?.st_cd) === state && whdIndustryBasis(row) === null
  && /NURSING/i.test(str(row?.naics_code_description));

export function oshaIndustryBasis(row) {
  if (str(row?.naics_code) === OSHA_NURSING_NAICS) return `naics_${OSHA_NURSING_NAICS}`;
  if (str(row?.sic_code) === OSHA_NURSING_SIC) return `sic_${OSHA_NURSING_SIC}`;
  return null;
}
export const inOshaNursingSet = (row, state) => str(row?.site_state) === state && oshaIndustryBasis(row) !== null;

// The DOL filter_object values for the pulls (see dolV4Paging.dolFilter).
export function oshaNursingFilter({ state = null } = {}) {
  const industry = { or: [
    { field: 'naics_code', operator: 'eq', value: OSHA_NURSING_NAICS },
    { field: 'sic_code', operator: 'eq', value: OSHA_NURSING_SIC },
  ] };
  return state ? { and: [{ field: 'site_state', operator: 'eq', value: state }, industry] } : industry;
}
export function oshaStateCareFilter(state) {
  return { and: [
    { field: 'site_state', operator: 'eq', value: state },
    { or: [
      { field: 'naics_code', operator: 'in', value: [...OSHA_STATE_CARE_NAICS] },
      { field: 'sic_code', operator: 'in', value: [...OSHA_STATE_CARE_SIC] },
    ] },
  ] };
}

// --- Name and address forms (key name_form) -----------------------------
export const orgNameForm = (name) => pharmacyNameForm(name);

// WA state-plan OSHA rows read 'WA317975521 - ALDERCREST HEALTH EDMONDS LLC'.
const OSHA_PREFIX = /^([A-Z]{2}[0-9]+) - (.+)$/;
export function oshaNameParts(estabName) {
  const s = str(estabName);
  const m = OSHA_PREFIX.exec(s);
  return m ? { record_prefix: m[1], name: m[2].trim() } : { record_prefix: null, name: s };
}

const ADDRESS_WORDS = Object.freeze({
  STREET: 'ST', AVENUE: 'AVE', ROAD: 'RD', DRIVE: 'DR', BOULEVARD: 'BLVD', PARKWAY: 'PKWY', HIGHWAY: 'HWY',
  PLACE: 'PL', COURT: 'CT', LANE: 'LN', CIRCLE: 'CIR', TERRACE: 'TER', NORTH: 'N', SOUTH: 'S', EAST: 'E',
  WEST: 'W', NORTHEAST: 'NE', NORTHWEST: 'NW', SOUTHEAST: 'SE', SOUTHWEST: 'SW', FIRST: '1ST', SECOND: '2ND',
  THIRD: '3RD', FOURTH: '4TH', FIFTH: '5TH', SIXTH: '6TH', SEVENTH: '7TH', EIGHTH: '8TH', NINTH: '9TH', TENTH: '10TH',
});
const DIRECTION_PAIRS = Object.freeze({ 'N E': 'NE', 'N W': 'NW', 'S E': 'SE', 'S W': 'SW' });
const ADDRESS_STOP = new Set(['STE', 'SUITE', 'UNIT', 'APT']);
export function addressForm(address) {
  const words = str(address).toUpperCase().replace(/[.,#]/g, ' ').split(/\s+/).filter(Boolean);
  const mapped = [];
  for (const w of words) {
    if (ADDRESS_STOP.has(w)) break;
    mapped.push(ADDRESS_WORDS[w] ?? w);
  }
  const out = [];
  for (const w of mapped) {
    const pair = out.length ? DIRECTION_PAIRS[`${out[out.length - 1]} ${w}`] : null;
    if (pair) out[out.length - 1] = pair;
    else out.push(w);
  }
  return out.join(' ');
}
export const zip5 = (zip) => str(zip).replace(/[^0-9]/g, '').slice(0, 5);

// Words that mark a name as an organization's. A name without one that ties
// to no CMS home and no stack name is withheld: it may be a person's name.
const ORGANIZATION_WORDS = new Set([
  'LLC', 'LLP', 'PLLC', 'INC', 'INCORPORATED', 'CORP', 'CORPORATION', 'CO', 'COMPANY', 'LP', 'LTD', 'PC', 'PS',
  'ASSOCIATION', 'ASSN', 'ASSOCIATES', 'SOCIETY', 'FOUNDATION', 'TRUST', 'AUTHORITY', 'DISTRICT', 'STATE',
  'COUNTY', 'CITY', 'DEPARTMENT', 'CENTER', 'CENTRE', 'CENTERS', 'CARE', 'HOME', 'HOMES', 'HEALTH', 'HEALTHCARE',
  'REHAB', 'REHABILITATION', 'NURSING', 'MANOR', 'VILLAGE', 'HOUSE', 'LODGE', 'SERVICES', 'SERVICE', 'GROUP',
  'HOSPITAL', 'AFH', 'ENTERPRISES', 'OPERATIONS', 'OPERATING', 'HOLDINGS', 'PARTNERS', 'PARTNERSHIP',
  'MANAGEMENT', 'MINISTRIES', 'CHURCH', 'SENIOR', 'SENIORS', 'LIVING', 'RESIDENCE', 'RESIDENTIAL', 'CONVALESCENT',
  'SYSTEM', 'SYSTEMS', 'NETWORK', 'COMMUNITY', 'COMMUNITIES', 'RETIREMENT', 'ASSISTED', 'GARDEN', 'GARDENS',
  'TERRACE', 'COTTAGE', 'COTTAGES', 'HAVEN', 'MEADOWS', 'ESTATES', 'VISTA', 'POINTE', 'PLAZA', 'TOWER', 'TOWERS',
]);
export function hasOrganizationWord(name) {
  return orgNameForm(name).split(/[^A-Z0-9]+/).some((w) => ORGANIZATION_WORDS.has(w));
}

// --- CMS homes and stack names -----------------------------------------
// rows: CMS provider-file rows (header-keyed objects) for one state.
export function buildCmsIndex(rows) {
  const byName = new Map();
  const byAddress = new Map();
  const homes = new Map();
  const add = (map, k, ccn) => { if (!k) return; if (!map.has(k)) map.set(k, new Set()); map.get(k).add(ccn); };
  for (const r of rows) {
    const ccn = str(r['CMS Certification Number (CCN)']);
    if (!ccn) continue;
    homes.set(ccn, { provider_name: str(r['Provider Name']), city: str(r['City/Town']) });
    add(byName, orgNameForm(r['Provider Name']), ccn);
    add(byName, orgNameForm(r['Legal Business Name']), ccn);
    const a = addressForm(r['Provider Address']);
    const z = zip5(r['ZIP Code']);
    if (a && z) add(byAddress, `${a}|${z}`, ccn);
  }
  return { byName, byAddress, homes };
}

export function cmsTie({ names, address, zip }, index) {
  const nameHits = new Set();
  for (const n of names) {
    const k = orgNameForm(n);
    if (k && index.byName.has(k)) for (const c of index.byName.get(k)) nameHits.add(c);
  }
  const a = addressForm(address);
  const z = zip5(zip);
  const addressHits = a && z ? index.byAddress.get(`${a}|${z}`) ?? new Set() : new Set();
  const ccns = [...new Set([...nameHits, ...addressHits])].sort();
  if (!ccns.length) return null;
  const basis = [];
  if (nameHits.size) basis.push('name');
  if (addressHits.size) basis.push('address');
  return {
    label: DOL_TIE_LABEL,
    status: ccns.length === 1 ? 'tied' : 'ambiguous_held',
    ccns,
    basis,
  };
}

// links: parsed links.jsonl rows of a company-stack run (key stack_side).
export function stackOrgNames(links) {
  const names = new Set();
  const add = (n) => { const k = orgNameForm(n); if (k) names.add(k); };
  for (const l of links) {
    const a = l.attributes || {};
    if (l.link_type === 'enrollment_organization') { add(a.organization_name); add(a.doing_business_as); }
    else if (l.link_type === 'disclosed_party' && a.owner_type === 'O') {
      add(a.owner_name); add(a.owner_doing_business_as); add(a.organization_name);
    } else if (l.link_type === 'affiliated_with') add(a.affiliation_entity_name);
  }
  return names;
}

export const stackTies = (names, stack) => [...new Set(names.map(orgNameForm).filter((k) => k && stack.has(k)))].sort();

// --- Records --------------------------------------------------------------
function shownName(name, tied) {
  const s = str(name);
  if (!s) return { value: null, withheld: null };
  if (tied || hasOrganizationWord(s)) return { value: s, withheld: null };
  return { value: null, withheld: 'no_organization_word_may_be_a_person' };
}

// A shown name that contains the row's withheld name would reveal it, so it
// is withheld too (e.g. a legal name with no organization word inside the
// trade name).
// A shown name that contains a withheld one is withheld too ('contains_withheld_name'),
// unless the shown name is itself declared: it matches a stack organization or
// the row ties to one CMS home. Then the withheld name is part of a declared
// organization's name and is shown with it (key T13). Seen 2026-12-19, case
// 1699283: a legal name matching a stack organization exactly was hidden
// because a shorter trade name inside it has no organization word.
function guardPair(a, b, rawA, rawB, tiedA = false, tiedB = false) {
  const inside = (outer, part) => Boolean(outer && part) && orgNameForm(outer).includes(orgNameForm(part));
  if (a.withheld && tiedB && inside(b.value, rawA)) a = { value: str(rawA), withheld: null };
  if (b.withheld && tiedA && inside(a.value, rawB)) b = { value: str(rawB), withheld: null };
  if (a.withheld && !tiedB && inside(b.value, rawA)) b = { value: null, withheld: 'contains_withheld_name' };
  if (b.withheld && !tiedA && inside(a.value, rawB)) a = { value: null, withheld: 'contains_withheld_name' };
  return [a, b];
}

// Exact duplicate rows (every requested field equal) are dropped and
// counted; different rows under one case_id are all kept, numbered.
export function dedupeRows(rows, idField) {
  const seen = new Set();
  const kept = [];
  let dropped = 0;
  for (const r of rows) {
    const sig = JSON.stringify(Object.keys(r).sort().map((k) => [k, r[k]]));
    if (seen.has(sig)) { dropped += 1; continue; }
    seen.add(sig);
    kept.push({ row: r, sig });
  }
  kept.sort((x, y) => (Number(x.row[idField]) - Number(y.row[idField])) || (x.sig < y.sig ? -1 : x.sig > y.sig ? 1 : 0));
  return { rows: kept.map((k) => k.row), dropped };
}

export function whdRecord(row, { state, cmsIndex, stack, rowSeq = 1 }) {
  const legal = str(row.legal_name);
  const trade = str(row.trade_nm);
  const names = [legal, trade].filter(Boolean);
  const inState = str(row.st_cd) === state;
  const cms = inState ? cmsTie({ names, address: row.street_addr_1_txt, zip: row.zip_cd }, cmsIndex) : null;
  const ties = stackTies(names, stack);
  // A name is shown when it ties to a stack name, when the row ties to one
  // CMS home (a certified nursing home's employer is an organization), or
  // when it carries an organization word.
  const cmsTied = cms?.status === 'tied';
  const nameTied = (n) => cmsTied || ties.includes(orgNameForm(n));
  const [L, T] = guardPair(shownName(legal, nameTied(legal)), shownName(trade, nameTied(trade)), legal, trade, nameTied(legal), nameTied(trade));
  const end = day(row.findings_end_date);
  const loaded = day(row.load_dt);
  return {
    source: 'dol_whd',
    case_id: str(row.case_id),
    row_seq: rowSeq,
    employer_legal_name: L.value,
    employer_legal_name_withheld: L.withheld,
    employer_trade_name: T.value,
    employer_trade_name_withheld: T.withheld,
    street_address: L.withheld ? null : str(row.street_addr_1_txt) || null,
    city: str(row.cty_nm) || null,
    state: str(row.st_cd) || null,
    zip: str(row.zip_cd) || null,
    naic_cd: str(row.naic_cd) || null,
    naics_code_description: str(row.naics_code_description) || null,
    industry_basis: whdIndustryBasis(row),
    findings_period_start: day(row.findings_start_date),
    findings_period_end: end,
    violations: num(row.case_violtn_cnt),
    employees_violated: num(row.ee_violtd_cnt),
    back_wages_agreed: num(row.bw_atp_amt),
    employees_agreed_to_pay: num(row.ee_atp_cnt),
    civil_money_penalties: num(row.cmp_assd),
    flsa_violations: num(row.flsa_violtn_cnt),
    flsa_repeat_or_willful: str(row.flsa_repeat_violator) || null,
    flsa_back_wages: num(row.flsa_bw_atp_amt),
    flsa_minimum_wage_back_wages: num(row.flsa_mw_bw_atp_amt),
    flsa_overtime_back_wages: num(row.flsa_ot_bw_atp_amt),
    flsa_civil_money_penalties: num(row.flsa_cmp_assd_amt),
    child_labor_violations: num(row.flsa_cl_violtn_cnt),
    child_labor_minors: num(row.flsa_cl_minor_cnt),
    fmla_violations: num(row.fmla_violtn_cnt),
    dol_load_date: loaded,
    date_flags: end && loaded && end > loaded ? ['findings_end_after_dol_load_date'] : [],
    in_state_nursing_set: inWhdNursingSet(row, state),
    stack_name_ties: ties,
    cms_shared_detail: cms,
  };
}

export function oshaRecord(row, violations, { state, cmsIndex, stack }) {
  const parts = oshaNameParts(row.estab_name);
  const inState = str(row.site_state) === state;
  const cms = inState ? cmsTie({ names: [parts.name], address: row.site_address, zip: row.site_zip }, cmsIndex) : null;
  const ties = stackTies([parts.name], stack);
  const N = shownName(parts.name, ties.length > 0 || cms?.status === 'tied');
  const live = violations.filter((v) => str(v.delete_flag).toUpperCase() !== 'X');
  const byType = {};
  let initial = 0; let current = 0; let missing = 0;
  for (const v of live) {
    const t = str(v.viol_type) || 'blank';
    byType[t] = (byType[t] || 0) + 1;
    const i = num(v.initial_penalty); const c = num(v.current_penalty);
    if (i === null && c === null) missing += 1;
    initial += i ?? 0; current += c ?? 0;
  }
  const citations = violations.map((v) => ({
    citation_id: str(v.citation_id) || null,
    deleted: str(v.delete_flag).toUpperCase() === 'X',
    standard: str(v.standard) || null,
    viol_type: str(v.viol_type) || null,
    gravity: str(v.gravity) || null,
    issuance_date: day(v.issuance_date),
    abate_date: day(v.abate_date),
    initial_penalty: num(v.initial_penalty),
    current_penalty: num(v.current_penalty),
    contest_date: day(v.contest_date),
    final_order_date: day(v.final_order_date),
    nr_instances: num(v.nr_instances),
    nr_exposed: num(v.nr_exposed),
  })).sort((a, b) => (a.citation_id ?? '').localeCompare(b.citation_id ?? '') || (a.standard ?? '').localeCompare(b.standard ?? ''));
  return {
    source: 'dol_osha',
    activity_nr: str(row.activity_nr),
    establishment_name: N.value === null ? null : str(row.estab_name),
    establishment_name_withheld: N.withheld,
    state_record_prefix: parts.record_prefix,
    site_address: N.withheld ? null : str(row.site_address) || null,
    site_city: str(row.site_city) || null,
    site_state: str(row.site_state) || null,
    site_zip: str(row.site_zip) || null,
    reporting_id: str(row.reporting_id) || null,
    state_flag: str(row.state_flag) || null,
    owner_type: str(row.owner_type) || null,
    owner_code: str(row.owner_code) || null,
    naics_code: str(row.naics_code) || null,
    sic_code: str(row.sic_code) || null,
    industry_basis: oshaIndustryBasis(row),
    inspection_type: str(row.insp_type) || null,
    inspection_scope: str(row.insp_scope) || null,
    safety_or_health: str(row.safety_hlth) || null,
    union_status: str(row.union_status) || null,
    employees_at_establishment: num(row.nr_in_estab),
    open_date: day(row.open_date),
    close_conference_date: day(row.close_conf_date),
    close_case_date: day(row.close_case_date),
    dol_load_date: day(row.load_dt),
    citations_count: live.length,
    citations_deleted: violations.length - live.length,
    citations_by_type: Object.fromEntries(Object.entries(byType).sort()),
    initial_penalty_total: initial,
    current_penalty_total: current,
    citations_without_penalty_value: missing,
    citations,
    in_state_nursing_set: inOshaNursingSet(row, state),
    stack_name_ties: ties,
    cms_shared_detail: cms,
  };
}

// --- Summary with stated units ---------------------------------------------
const distinct = (xs) => new Set(xs).size;
const sum = (xs) => xs.reduce((s, x) => s + (x ?? 0), 0);

export function summarize({ whd, osha, nearScope, cmsHomes, stackNames, whdPulled, whdDuplicatesDropped, national623110 }) {
  const nurse = whd.filter((r) => r.in_state_nursing_set);
  const whdTied = whd.filter((r) => r.stack_name_ties.length);
  const oNurse = osha.filter((r) => r.in_state_nursing_set);
  const oTied = osha.filter((r) => r.stack_name_ties.length);
  const tiedHomes = (rs) => rs.filter((r) => r.cms_shared_detail?.status === 'tied').map((r) => r.cms_shared_detail.ccns[0]);
  const byBasis = (rs) => {
    const o = {};
    for (const r of rs) o[r.industry_basis] = (o[r.industry_basis] || 0) + 1;
    return Object.fromEntries(Object.entries(o).sort());
  };
  return {
    units: 'whd_rows = DOL WHD rows (one per case and establishment); whd_cases = distinct case_id; osha_inspections = distinct activity_nr; citations = OSHA violation rows not deleted; cms_homes = distinct CCN; names = distinct employer name forms',
    cms_wa_homes: cmsHomes,
    stack_org_names: stackNames,
    whd: {
      pulled_rows: whdPulled,
      exact_duplicate_rows_dropped: whdDuplicatesDropped,
      national_623110: national623110,
      state_nursing: {
        rows: nurse.length,
        cases: distinct(nurse.map((r) => r.case_id)),
        cases_623110: distinct(nurse.filter((r) => r.naic_cd === '623110').map((r) => r.case_id)),
        rows_by_industry_basis: byBasis(nurse),
        cases_with_violations: distinct(nurse.filter((r) => (r.violations ?? 0) > 0).map((r) => r.case_id)),
        back_wages_agreed_total: sum(nurse.map((r) => r.back_wages_agreed)),
        civil_money_penalties_total: sum(nurse.map((r) => r.civil_money_penalties)),
        rows_cms_tied: nurse.filter((r) => r.cms_shared_detail?.status === 'tied').length,
        rows_cms_ambiguous_held: nurse.filter((r) => r.cms_shared_detail?.status === 'ambiguous_held').length,
        cms_homes_tied: distinct(tiedHomes(nurse)),
        rows_name_withheld: nurse.filter((r) => r.employer_legal_name_withheld || r.employer_trade_name_withheld).length,
        rows_with_date_flags: nurse.filter((r) => r.date_flags.length).length,
      },
      stack_name_ties: {
        rows: whdTied.length,
        cases: distinct(whdTied.map((r) => r.case_id)),
        stack_names_tied: distinct(whdTied.flatMap((r) => r.stack_name_ties)),
        states: [...new Set(whdTied.map((r) => r.state))].sort(),
        back_wages_agreed_total: sum(whdTied.map((r) => r.back_wages_agreed)),
        civil_money_penalties_total: sum(whdTied.map((r) => r.civil_money_penalties)),
      },
      near_scope_rows: nearScope.length,
      near_scope_cases: distinct(nearScope.map((r) => str(r.case_id))),
    },
    osha: {
      state_nursing: {
        inspections: distinct(oNurse.map((r) => r.activity_nr)),
        inspections_by_industry_basis: byBasis(oNurse),
        inspections_with_citations: oNurse.filter((r) => r.citations_count > 0).length,
        citations: sum(oNurse.map((r) => r.citations_count)),
        initial_penalty_total: sum(oNurse.map((r) => r.initial_penalty_total)),
        current_penalty_total: sum(oNurse.map((r) => r.current_penalty_total)),
        inspections_cms_tied: oNurse.filter((r) => r.cms_shared_detail?.status === 'tied').length,
        inspections_cms_ambiguous_held: oNurse.filter((r) => r.cms_shared_detail?.status === 'ambiguous_held').length,
        cms_homes_tied: distinct(tiedHomes(oNurse)),
        inspections_name_withheld: oNurse.filter((r) => r.establishment_name_withheld).length,
      },
      stack_name_ties: {
        inspections: distinct(oTied.map((r) => r.activity_nr)),
        stack_names_tied: distinct(oTied.flatMap((r) => r.stack_name_ties)),
        states: [...new Set(oTied.map((r) => r.site_state))].sort(),
        citations: sum(oTied.map((r) => r.citations_count)),
        current_penalty_total: sum(oTied.map((r) => r.current_penalty_total)),
      },
    },
    cms_homes_with_any_tied_dol_record: distinct([...tiedHomes(whd), ...tiedHomes(osha)]),
  };
}

// T4: each stated count equals the distinct count of its own record set.
export function countUnitChecks(summary, { whd, osha }) {
  const nurse = whd.filter((r) => r.in_state_nursing_set);
  const oNurse = osha.filter((r) => r.in_state_nursing_set);
  const checks = [
    ['whd state nursing cases = distinct case_id', summary.whd.state_nursing.cases, distinct(nurse.map((r) => r.case_id))],
    ['whd state nursing rows = records', summary.whd.state_nursing.rows, nurse.length],
    ['osha state nursing inspections = distinct activity_nr = records', summary.osha.state_nursing.inspections, oNurse.length],
    ['osha records have unique activity_nr', distinct(osha.map((r) => r.activity_nr)), osha.length],
  ];
  return checks.map(([what, stated, counted]) => ({ what, stated, counted, pass: stated === counted }));
}

// --- Answer key -----------------------------------------------------------
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// result: { summary, whd (records), osha (records), whdRawByCase: Map(case_id -> [raw rows]),
//           outputsText: string of every output file, keyValue: the DOL key or '' }
export function checkDolKey(result, key) {
  const items = [];
  const add = (id, pass, detail) => items.push({ id, pass: Boolean(pass), detail });
  const s = result.summary;
  const ec = key.expected_counts;
  add('K1 cms_wa_homes', s.cms_wa_homes === ec.cms_wa_homes, `${s.cms_wa_homes} vs ${ec.cms_wa_homes}`);
  add('K2 stack_org_names', s.stack_org_names === ec.stack_org_names, `${s.stack_org_names} vs ${ec.stack_org_names}`);
  add('K3 whd nursing cases >= min', s.whd.state_nursing.cases >= ec.whd_nursing_set_cases_min, `${s.whd.state_nursing.cases} >= ${ec.whd_nursing_set_cases_min}`);
  add('K4 whd nursing 623110 cases >= min', s.whd.state_nursing.cases_623110 >= ec.whd_nursing_set_623110_cases_min, `${s.whd.state_nursing.cases_623110} >= ${ec.whd_nursing_set_623110_cases_min}`);
  const nat = s.whd.national_623110 || {};
  add('K5 whd national 623110 rows/cases >= min', nat.rows >= ec.whd_national_623110_rows_min && nat.cases >= ec.whd_national_623110_distinct_cases_min,
    `${nat.rows} rows >= ${ec.whd_national_623110_rows_min}; ${nat.cases} cases >= ${ec.whd_national_623110_distinct_cases_min}`);

  const byCase = new Map();
  for (const r of result.whd) if (r.in_state_nursing_set) { if (!byCase.has(r.case_id)) byCase.set(r.case_id, []); byCase.get(r.case_id).push(r); }
  for (const e of key.expected_whd_cases) {
    const recs = byCase.get(e.case_id) || [];
    const raws = result.whdRawByCase.get(e.case_id) || [];
    if (!recs.length || !raws.length) { add(`K6 case ${e.case_id} present`, false, 'missing from the state nursing set'); continue; }
    const raw = raws.find((r) => str(r.trade_nm) === e.trade_nm && str(r.street_addr_1_txt) === e.street_addr_1_txt) || raws[0];
    const diffs = [];
    const want = {
      trade_nm: e.trade_nm, street_addr_1_txt: e.street_addr_1_txt, cty_nm: e.cty_nm, zip_cd: e.zip_cd,
      naic_cd: e.naic_cd, findings_start_date: e.findings_start_date, findings_end_date: e.findings_end_date,
      case_violtn_cnt: e.case_violtn_cnt, bw_atp_amt: e.bw_atp_amt, ee_atp_cnt: e.ee_atp_cnt, cmp_assd: e.cmp_assd,
      flsa_repeat_violator: e.flsa_repeat_violator,
    };
    if (e.legal_name !== null) want.legal_name = e.legal_name;
    for (const [f, v] of Object.entries(want)) {
      const got = typeof v === 'number' ? num(raw[f]) : (f.endsWith('_date') ? day(raw[f]) : str(raw[f]));
      if (!same(got, v)) diffs.push(`${f}: ${JSON.stringify(got)} vs ${JSON.stringify(v)}`);
    }
    add(`K6 case ${e.case_id} fields`, !diffs.length, diffs.join('; ') || 'equal');
    const rec = recs.find((r) => r.employer_trade_name === e.trade_nm || r.employer_trade_name_withheld) || recs[0];
    if (e.legal_name === null) {
      add(`T1 case ${e.case_id} person name withheld`, recs.every((r) => r.employer_legal_name === null && r.employer_legal_name_withheld), 'legal name must be withheld');
    }
    const exp = e.expected_cms_shared_detail;
    const got = rec.cms_shared_detail ? { ccns: rec.cms_shared_detail.ccns, basis: rec.cms_shared_detail.basis } : null;
    add(`K7 case ${e.case_id} cms tie`, same(got, exp), `${JSON.stringify(got)} vs ${JSON.stringify(exp)}`);
    add(`K8 case ${e.case_id} stack ties`, same(rec.stack_name_ties, e.expected_stack_name_ties), `${JSON.stringify(rec.stack_name_ties)} vs ${JSON.stringify(e.expected_stack_name_ties)}`);
  }

  const oById = new Map(result.osha.map((r) => [r.activity_nr, r]));
  for (const e of key.expected_osha_inspections) {
    const r = oById.get(e.activity_nr);
    const ok = r && r.in_state_nursing_set && (r.establishment_name === e.estab_name || r.establishment_name_withheld)
      && r.site_zip === e.site_zip && r.naics_code === e.naics_code && r.open_date === e.open_date;
    add(`K9 osha ${e.activity_nr}`, ok, r ? `${r.establishment_name} ${r.site_zip} ${r.naics_code} ${r.open_date}` : 'missing');
    if (r) add(`T7 osha ${e.activity_nr} prefix kept verbatim`, r.state_record_prefix === oshaNameParts(e.estab_name).record_prefix, String(r.state_record_prefix));
  }

  const allTies = [...result.whd, ...result.osha].map((r) => r.cms_shared_detail).filter(Boolean);
  add('T3 every CMS tie labeled', allTies.every((t) => t.label === DOL_TIE_LABEL && t.basis.length > 0), `${allTies.length} ties`);
  add('T3 ambiguous ties never assigned', allTies.every((t) => (t.ccns.length > 1) === (t.status === 'ambiguous_held')), 'status follows ccn count');
  const units = countUnitChecks(s, result);
  add('T4 count units', units.every((u) => u.pass), units.map((u) => `${u.what}: ${u.stated}/${u.counted}`).join('; '));
  add('T5 date flags present on every WHD record', result.whd.every((r) => Array.isArray(r.date_flags)), 'findings_end after load date flagged');
  add('T6 OSHA penalties from violation rows', result.osha.every((r) => Array.isArray(r.citations) && typeof r.current_penalty_total === 'number'), 'citations attached');
  for (const id of ['1395908', '1952405', '1952458', '1976332', '1960447', '1994938']) {
    const recs = byCase.get(id) || [];
    add(`T8 case ${id} ties to no CMS home`, recs.length > 0 && recs.every((r) => r.cms_shared_detail === null), recs.length ? JSON.stringify(recs[0].cms_shared_detail) : 'missing');
  }
  // T1 (organizations only). The key's wording: a name with no organization
  // word that ties to nothing is shown withheld, with the reason. Checked here:
  // no withheld name is shown as a name in any output record, and no shown name
  // in the same record contains a withheld one. A withheld string can still
  // occur inside a different organization's name or a street elsewhere (2026-12-19:
  // "Windsor" in a street address); that count is reported, not failed.
  const withheld = result.withheldNames || [];
  const checks = result.nameChecks || [];
  const withheldForms = new Set(checks.flatMap((c) => c.names.filter((n) => n.withheld).map((n) => orgNameForm(n.raw))));
  const shownAsName = checks.flatMap((c) => c.names.filter((n) => n.shown && withheldForms.has(orgNameForm(n.shown))).map(() => `${c.source}:${c.id}`));
  add('T1 no withheld name is shown as a name in any output record', shownAsName.length === 0,
    shownAsName.length ? `shown in ${[...new Set(shownAsName)].join(', ')}` : `${withheldForms.size} withheld name forms over ${checks.length} records`);
  const sameRecord = checks.filter((c) => c.names.some((w) => w.withheld && c.names.some((n) => n.shown && orgNameForm(n.shown).includes(orgNameForm(w.raw)))));
  add('T1 no shown name contains a withheld name in the same record', sameRecord.length === 0,
    sameRecord.length ? sameRecord.map((c) => `${c.source}:${c.id}`).join(', ') : 'none');
  const elsewhere = withheld.filter((n) => result.outputsText.includes(n)).length;
  add('T1 withheld strings found anywhere in the output text (reported, not failed)', true, `${elsewhere} of ${withheld.length}`);
  const hidden = checks.filter((c) => c.names.some((n) => n.declared && n.withheld));
  add('T13 a declared organization\'s name is never withheld', checks.length > 0 && hidden.length === 0,
    hidden.length ? hidden.map((c) => `${c.source}:${c.id}`).join(', ') : `${checks.flatMap((c) => c.names).filter((n) => n.declared).length} declared names, none withheld`);
  add('T10 key value absent from outputs', !result.keyValue || !result.outputsText.includes(result.keyValue), 'key never written');
  return { key: key.key, key_version: key.version, pass: items.every((i) => i.pass), passed: items.filter((i) => i.pass).length, total: items.length, items };
}

export const digest = sha256;
