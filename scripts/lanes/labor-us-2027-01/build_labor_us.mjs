#!/usr/bin/env node
// Wages and workplace safety, nation and every state, as plain records for Supabase tables (key US_LABOR_KEY_v0.2).
//   node build_labor_us.mjs RAW_DIR OUT_DIR
// Files only: no network, no database. The same raw files always give the same bytes.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { gzipSync } from 'node:zlib';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { hasOrganizationWord, oshaNameParts } from '../../../src/lanes/dolLaborRecords.js';

export const STATES = Object.freeze(Object.fromEntries(`AL Alabama|AK Alaska|AZ Arizona|AR Arkansas|CA California|CO Colorado|CT Connecticut|DE Delaware|DC the District of Columbia|FL Florida|GA Georgia|HI Hawaii|ID Idaho|IL Illinois|IN Indiana|IA Iowa|KS Kansas|KY Kentucky|LA Louisiana|ME Maine|MD Maryland|MA Massachusetts|MI Michigan|MN Minnesota|MS Mississippi|MO Missouri|MT Montana|NE Nebraska|NV Nevada|NH New Hampshire|NJ New Jersey|NM New Mexico|NY New York|NC North Carolina|ND North Dakota|OH Ohio|OK Oklahoma|OR Oregon|PA Pennsylvania|RI Rhode Island|SC South Carolina|SD South Dakota|TN Tennessee|TX Texas|UT Utah|VT Vermont|VA Virginia|WA Washington|WV West Virginia|WI Wisconsin|WY Wyoming|PR Puerto Rico|GU Guam|VI the U.S. Virgin Islands|AS American Samoa|MP the Northern Mariana Islands`.split('|').map((x) => [x.slice(0, 2), x.slice(3)])));
const BUSINESS = new Set('RESTAURANT RESTAURANTS CONSTRUCTION MARKET SUPERMARKET SCHOOL SCHOOLS GRILL ACADEMY BANK CLUB CAFE PIZZA HOSPITALITY FOOD FOODS CLINIC INN HOTEL HOTELS MOTEL UNIVERSITY COLLEGE INSTITUTE STORE STORES SOLUTIONS INTERNATIONAL LIMITED INVESTMENTS FARM FARMS AGENCY INDUSTRIES PROPERTIES TOWNSHIP TOWN MUNICIPALITY MUNICIPIO BOARD STAFFING DAYCARE PRESCHOOL BUFFET BAKERY CLEANERS CONTRACTORS CONTRACTING ROOFING PLUMBING LANDSCAPING TRUCKING TRANSPORTATION SECURITY WIRELESS AUTOMOTIVE VENTURES ENTERPRISE DEVELOPMENT MANUFACTURING LOGISTICS ELECTRIC STEEL PRODUCTS SUPPLY PHARMACY DEPT POLICE FIRE'.split(' '));
const num = (v) => Number(v ?? 0);
const txt = (v) => String(v ?? '').trim().replace(/\s+/g, ' ');
const day = (v) => txt(v).slice(0, 10);
const usd = (n) => `$${Math.round(n).toLocaleString('en-US')}`;
const int = (n) => n.toLocaleString('en-US');
const many = (n, one, more = `${one}s`) => `${int(n)} ${n === 1 ? one : more}`;

// Every name and address is printed as the agency printed it. This flag marks the names that may be a person's,
// so they can be obscured later without guessing. "Jane Doe dba Doe Farms" is marked.
export function mayBePerson(name) {
  const s = txt(name);
  if (!s || /\b(D\/?B\/?A|SOLE PROP\w*|INDIVIDUALLY|AN INDIVIDUAL|OWNER)\b/i.test(s.replace(/\./g, ''))) return true;
  const org = (p) => hasOrganizationWord(p) || p.toUpperCase().split(/[^A-Z0-9]+/).some((w) => BUSINESS.has(w));
  return !s.split(/[;/]/).filter((p) => p.trim()).every(org);
}

export const csv = (cols, rows) => `${[cols, ...rows.map((r) => cols.map((c) => r[c] ?? ''))]
  .map((r) => r.map((v) => (/[",\n\r]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v))).join(',')).join('\n')}\n`;

const CODE = { 4: '4', E: '4', 5: '5', W: '5', 6: '6', S: '6', 7: '7', A: '7' };
const CODE_WORDS = { 4: 'employer out of business', 5: 'worksite changed', 6: 'solicitor advised', 7: 'AD discretion' };

// What the agency printed, field by field, unchanged.
const WAGE_FIELDS = { F01: ['flsa_ot_bw_atp_amt'], F02: ['flsa_cl_violtn_cnt', 'flsa_cl_minor_cnt', 'flsa_cl_cmp_assd_amt'], F03: ['flsa_repeat_violator', 'flsa_cmp_assd_amt', 'cmp_assd', 'flsa_bw_atp_amt'] };
const pick = (r, f) => Object.fromEntries(WAGE_FIELDS[f].map((k) => [k, r[k] ?? null]));
const cited = (v, fields) => Object.fromEntries(['citation_id', 'standard', ...fields].map((k) => [k, v[k] ?? null]));

export function build({ whd, insp, viol, key }) {
  const T = { numbers: [], records: [], record_numbers: [], money: [], findings: [], finding_records: [] };
  const groups = new Map(); // "F01|TX|all" -> items
  const put = (kind, st, run, item) => {
    for (const p of ['US', STATES[st] ? st : null]) {
      if (!p) continue;
      const k = `${kind}|${p}|${run}`;
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(item);
    }
  };
  const record = (record_id, type, number, source_file, record_date, name, fields) => {
    T.numbers.push({ number_type: type, number });
    const { dol_loaded, ...content } = fields; // a reload by the agency with nothing else changed keeps the same fingerprint
    const fingerprint = createHash('sha256').update(JSON.stringify([record_date, name, content])).digest('hex');
    T.records.push({ record_id, lane: 'labor', source_file, source_row: number, record_date, name_as_printed: name, fields: JSON.stringify(fields), fingerprint });
    T.record_numbers.push({ record_id, number_type: type, number, role: 'record', stated_by: 'agency', first_printed: '', last_printed: '' });
  };
  const money = (record_id, lines) => lines.filter((l) => l[1]).forEach(([kind, amount], i) => T.money.push({
    record_id, line: i + 1, kind, payer: 'employer in this record', recipient_number_type: '', recipient_number: '', amount: num(amount).toFixed(2), period: 'case to date', program_number: '', program_name: '',
  }));

  for (const r of [...whd].sort((a, b) => a.case_id - b.case_id)) {
    const ot = num(r.flsa_ot_bw_atp_amt); const cl = num(r.flsa_cl_violtn_cnt) > 0;
    const rw = ['R', 'W', 'RW'].includes(r.flsa_repeat_violator); const none = rw && !num(r.flsa_cmp_assd_amt) && !num(r.cmp_assd);
    if (!(ot > 0) && !cl && !rw) continue;
    const id = `whd_case:${r.case_id}`; const st = r.st_cd; const name = txt(r.legal_name) || txt(r.trade_nm);
    record(id, 'whd_case_id', r.case_id, 'DOL WHD_enforcement', day(r.findings_end_date), name, {
      city: txt(r.cty_nm), state: txt(st), zip: txt(r.zip_cd), street: txt(r.street_addr_1_txt), trade_name: txt(r.trade_nm), may_be_a_person: mayBePerson(name),
      industry_code: txt(r.naic_cd), industry: txt(r.naics_code_description), findings_start: day(r.findings_start_date),
      findings_end: day(r.findings_end_date), repeat_or_willful: rw ? r.flsa_repeat_violator : '', dol_loaded: day(r.load_dt),
    });
    money(id, [['overtime_back_wages_agreed', ot], ['wage_law_back_wages_agreed', r.flsa_bw_atp_amt], ['child_labor_penalty_assessed', r.flsa_cl_cmp_assd_amt], ['wage_law_penalty_assessed', r.flsa_cmp_assd_amt], ['total_penalty_assessed', r.cmp_assd]]);
    if (ot > 0) put('F01', st, 'all', { id, line: `${usd(ot)} in overtime back wages agreed`, ot, raw: pick(r, 'F01') });
    if (cl) {
      const m = num(r.flsa_cl_minor_cnt); const p = num(r.flsa_cl_cmp_assd_amt);
      put('F02', st, 'all', { id, line: `${m ? many(m, 'minor') : 'number of minors not printed'}, ${p ? `${usd(p)} child labor penalty` : 'no child labor penalty shown'}`, m, p, raw: pick(r, 'F02') });
    }
    if (rw) put('F03', st, 'base', { id });
    if (none) put('F03', st, 'all', { id, line: `marked ${{ R: 'repeat', W: 'willful', RW: 'repeat and willful' }[r.flsa_repeat_violator]}, ${usd(num(r.flsa_bw_atp_amt))} back wages agreed, $0 penalty`, bw: num(r.flsa_bw_atp_amt) > 0, raw: pick(r, 'F03') });
  }

  const byInsp = new Map();
  for (const v of viol) if (v.delete_flag !== 'X') { if (!byInsp.has(v.activity_nr)) byInsp.set(v.activity_nr, []); byInsp.get(v.activity_nr).push(v); }
  for (const r of [...insp].sort((a, b) => a.activity_nr - b.activity_nr)) {
    const vs = byInsp.get(r.activity_nr) ?? []; const id = `osha_inspection:${r.activity_nr}`; const st = r.site_state;
    const run = txt(r.reporting_id)[2] === '5' ? 'state_run' : 'federal_run'; const made = r.insp_scope !== 'D';
    const name = txt(r.estab_name);
    const first = vs.reduce((s, v) => s + num(v.initial_penalty), 0); const now = vs.reduce((s, v) => s + num(v.current_penalty), 0);
    const srw = vs.filter((v) => v.final_order_date && 'SRW'.includes(v.viol_type || '-'));
    const nc = vs.filter((v) => v.final_order_date && CODE[v.abate_complete]);
    record(id, 'osha_activity_nr', r.activity_nr, 'DOL OSHA_inspection', day(r.open_date), name, {
      city: txt(r.site_city), state: txt(st), zip: txt(r.site_zip), street: txt(r.site_address), may_be_a_person: mayBePerson(oshaNameParts(name).name),
      industry_code: txt(r.naics_code), run_by: run, inspection_made: made, opened: day(r.open_date), closed: day(r.close_case_date),
      citations: vs.length, final_serious_repeat_or_willful: srw.length, marked_not_completed: nc.length, dol_loaded: day(r.load_dt),
    });
    money(id, [['safety_penalty_first_proposed', first], ['safety_penalty_current', now]]);
    put('F04', st, 'base', { id, made, run });
    if (srw.length) put('F04', st, 'all', { id, run, n: srw.length, raw: { insp_type: r.insp_type, insp_scope: r.insp_scope, citations: srw.map((v) => cited(v, ['viol_type', 'final_order_date'])) }, line: `${many(srw.length, 'serious, repeat or willful citation')}, final: ${[...new Set(srw.map((v) => txt(v.standard)))].slice(0, 4).join('; ')}${new Set(srw.map((v) => txt(v.standard))).size > 4 ? '; and more' : ''}` });
    put('F05', st, 'base', { id, run, first, now });
    if (now < first) put('F05', st, 'all', { id, run, raw: { citations: vs.filter((v) => num(v.initial_penalty) !== num(v.current_penalty)).map((v) => cited(v, ['initial_penalty', 'current_penalty'])) }, line: `${usd(first)} first proposed, ${usd(now)} now` });
    if (nc.length) {
      const c = {}; for (const v of nc) c[CODE[v.abate_complete]] = (c[CODE[v.abate_complete]] ?? 0) + 1;
      put('F06', st, run, { id, c, n: nc.length, raw: { citations: nc.map((v) => cited(v, ['abate_date', 'abate_complete', 'final_order_date'])) }, line: Object.entries(c).map(([k, n]) => `${many(n, 'citation')} closed as not completed: ${CODE_WORDS[k]}`).join('; ') });
    }
  }

  const kinds = Object.fromEntries(key.kinds.map((k) => [k.id, k]));
  const got = (f, p, run) => groups.get(`${f}|${p}|${run}`) ?? [];
  const sum = (xs, f) => xs.reduce((s, x) => s + num(x[f]), 0);
  for (const f of ['F01', 'F02', 'F03', 'F04', 'F05', 'F06']) {
    for (const p of ['US', ...Object.keys(STATES).sort()]) {
      const where = p === 'US' ? 'Across the country' : `In ${STATES[p]}`;
      const emit = (items, measures, sentence, { suffix = '', group = kinds[f].group, count = items.length, note = '' } = {}) => {
        if (!count) return;
        const finding_id = `labor.${f}.${p.toLowerCase()}${suffix}`;
        T.findings.push({ finding_id, kind_id: `labor.${f}`, jurisdiction: p, group, sentence, count, unit: kinds[f].unit, measures: JSON.stringify(measures), note, status: 'draft', key: `${key.key_id} v${key.version}` });
        for (const i of items) T.finding_records.push({ finding_id, record_id: i.id, line: i.line, as_printed: JSON.stringify(i.raw) });
      };
      const a = got(f, p, 'all'); const b = got(f, p, 'base'); const splitOf = (xs) => ({ federal_run: xs.filter((x) => x.run === 'federal_run').length, state_run: xs.filter((x) => x.run === 'state_run').length });
      const plan = key.state_plans.private_and_public[p] ?? null;
      const note = plan && !b.some((x) => x.run === 'state_run') && 'F04F05'.includes(f) ? `${plan} runs its own safety program, and none of its own inspections carry this type in the federal file. Only federal inspections are counted here.` : '';
      if (f === 'F01') emit(a, { overtime_back_wages_agreed: Math.round(sum(a, 'ot')) }, `${where}, employers agreed to pay back ${usd(sum(a, 'ot'))} in unpaid overtime, in ${many(a.length, 'case')}.`);
      if (f === 'F02') {
        const m = sum(a, 'm'); const q = a.filter((x) => !x.p).length;
        emit(a, { minors: m, child_labor_penalties: Math.round(sum(a, 'p')), cases_no_child_labor_penalty_shown: q }, `${where}, the Labor Department recorded child labor violations in ${many(a.length, 'case')}. Its file counts ${many(m, 'minor')} and ${usd(sum(a, 'p'))} in penalties for them.`);
      }
      if (f === 'F03') emit(a, { cases_marked_repeat_or_willful: b.length, no_penalty_shown_with_flsa_back_wages: a.filter((x) => x.bw).length }, `${where}, the Labor Department marked ${many(b.length, 'wage case')} repeat or willful. In ${int(a.length)} of them, its file shows a $0 penalty.`);
      if (f === 'F04') {
        const made = b.filter((x) => x.made).length;
        emit(a, { inspections_made: made, records_with_no_inspection: b.length - made, citations: sum(a, 'n'), ...splitOf(a) }, `${where}, ${int(a.length)} of ${many(made, 'fatality or catastrophe inspection')} ended with at least one serious, repeat or willful citation that became final.`, { note });
      }
      if (f === 'F05') {
        const w = b.filter((x) => x.first > 0).length;
        emit(a, { inspections_with_a_first_penalty: w, raised: b.filter((x) => x.now > x.first).length, first_total: Math.round(sum(b, 'first')), current_total: Math.round(sum(b, 'now')), ...splitOf(a) }, `${where}, ${many(w, 'fatality or catastrophe inspection')} started with a penalty. At ${int(a.length)} of them, the penalty is lower now. Counting all of them, the total went from ${usd(sum(b, 'first'))} to ${usd(sum(b, 'now'))}.`, { note });
      }
      if (f === 'F06') {
        for (const [run, suffix, group, who] of [['federal_run', '', kinds.F06.group, 'federal inspectors'], ['state_run', '.state-run', kinds.F06.state_run_group, 'state-run programs']]) {
          const xs = got(f, p, run); const n = sum(xs, 'n'); const c = (k) => xs.reduce((s, x) => s + (x.c[k] ?? 0), 0);
          emit(xs, { inspections: xs.length, code_4_out_of_business: c(4), code_5_worksite_changed: c(5), code_6_solicitor_advised: c(6), code_7_ad_discretion: c(7), run_by: run }, `${where}, the file says the fix was "Not Completed" for ${many(n, 'citation')} from ${who}, at ${many(xs.length, 'fatality or catastrophe inspection')}.`, { suffix, group, count: n, note: run === 'state_run' ? kinds.F06.state_run_note : '' });
        }
      }
    }
  }
  T.finding_kinds = key.kinds.map((k) => ({ kind_id: k.kind_id, subject: 'Wages and workplace safety', group: k.group, title: k.title, why: k.why, what: k.what, when: k.when, cant_show: k.cant_show, rule: k.rule, unit: k.unit }));
  T.finding_laws = key.kinds.flatMap((k) => k.law.map((l, i) => ({ kind_id: k.kind_id, line: i + 1, cite: l.cite, quote: l.quote, url: l.url, as_of: '2026-12-01', binds: /19(03|10)\./.test(l.cite) ? 'federal OSHA; state-run programs have their own rules' : 'every state' })));
  T.finding_agency_text = key.kinds.flatMap((k) => k.agency_text.map((a, i) => ({ kind_id: k.kind_id, line: i + 1, agency: 'U.S. Department of Labor', ...a })));
  return T;
}

export const COLUMNS = {
  numbers: ['number_type', 'number'],
  records: ['record_id', 'lane', 'source_file', 'source_row', 'record_date', 'name_as_printed', 'fields', 'fingerprint'],
  record_numbers: ['record_id', 'number_type', 'number', 'role', 'stated_by', 'first_printed', 'last_printed'],
  money: ['record_id', 'line', 'kind', 'payer', 'recipient_number_type', 'recipient_number', 'amount', 'period', 'program_number', 'program_name'],
  finding_kinds: ['kind_id', 'subject', 'group', 'title', 'why', 'what', 'when', 'cant_show', 'rule', 'unit'],
  finding_laws: ['kind_id', 'line', 'cite', 'quote', 'url', 'as_of', 'binds'],
  findings: ['finding_id', 'kind_id', 'jurisdiction', 'group', 'sentence', 'count', 'unit', 'measures', 'note', 'status', 'key'],
  finding_agency_text: ['kind_id', 'line', 'agency', 'table', 'field', 'name', 'description', 'codes'],
  finding_records: ['finding_id', 'record_id', 'line', 'as_printed'],
};

function main(raw, out) {
  const key = JSON.parse(readFileSync(new URL('../../../docs/keys/labor-us/US_LABOR_KEY_v0.2.json', import.meta.url)));
  const sha = (b) => createHash('sha256').update(b).digest('hex');
  const load = (f) => {
    const b = readFileSync(join(raw, f));
    if (sha(b) !== key.sources[f].sha256) throw new Error(`${f} is not the file the key was written on`);
    return JSON.parse(b);
  };
  const T = build({ whd: load('whd_all.json'), insp: load('insp_all.json'), viol: load('viol_all.json'), key });
  mkdirSync(out, { recursive: true });
  const manifest = { key: `${key.key_id} v${key.version}`, status: 'draft: not loaded anywhere', inputs: Object.fromEntries(Object.entries(key.sources).map(([f, s]) => [f, s.sha256])), tables: {} };
  for (const [name, cols] of Object.entries(COLUMNS)) {
    const z = gzipSync(csv(cols, T[name]), { level: 9 });
    writeFileSync(join(out, `${name}.csv.gz`), z);
    manifest.tables[name] = { file: `${name}.csv.gz`, rows: T[name].length, sha256: sha(z) };
  }
  writeFileSync(join(out, 'manifest.json'), `${JSON.stringify(manifest, null, 1)}\n`);
  console.log(JSON.stringify(Object.fromEntries(Object.entries(manifest.tables).map(([k, v]) => [k, v.rows]))));
}
if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) main(process.argv[2], process.argv[3]);
