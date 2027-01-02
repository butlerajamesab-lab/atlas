#!/usr/bin/env node
// Second count for US_LABOR_KEY_v0.2: every number, nation and every state, from the raw rows, sharing no code with
// key_count_labor_us_v0.2.py, plus raw-file fingerprints, example rows and a word-for-word check of each quote.
//   node key_recount_labor_us_v0.2.mjs RAW_DIR ECFR_DIR
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join } from 'node:path';

const [raw, ecfr] = process.argv.slice(2);
const key = JSON.parse(readFileSync(new URL('./US_LABOR_KEY_v0.2.json', import.meta.url)));
let ok = 0; let bad = 0;
const same = (what, got, want) => {
  if (JSON.stringify(got) === JSON.stringify(want)) { ok += 1; return; }
  bad += 1; console.log(`FAIL ${what}: ${JSON.stringify(got)} expected ${JSON.stringify(want)}`);
};
const load = (f) => {
  const b = readFileSync(join(raw, f)); const rows = JSON.parse(b);
  same(`${f} sha256`, createHash('sha256').update(b).digest('hex'), key.sources[f].sha256);
  same(`${f} rows`, rows.length, key.sources[f].rows);
  return rows;
};
const $ = (x) => Number(x ?? 0);
const whd = load('whd_all.json'); const insp = load('insp_all.json'); const viol = load('viol_all.json');
same('one row per case', new Set(whd.map((r) => r.case_id)).size, whd.length);
same('one row per inspection', new Set(insp.map((r) => r.activity_nr)).size, insp.length);
same('one row per citation', new Set(viol.map((v) => `${v.activity_nr}/${v.citation_id}`)).size, viol.length);

const places = new Map(); const nation = new Map();
const add = (place, path, v = 1) => { for (const m of [nation, (places.has(place) || places.set(place, new Map())) && places.get(place)]) m.set(path, (m.get(path) ?? 0) + v); };
for (const r of whd) {
  const p = r.st_cd || 'not stated'; const o = $(r.flsa_ot_bw_atp_amt);
  add(p, 'seen', 0);
  if (o > 0) { add(p, 'F01.cases'); add(p, 'F01.overtime_back_wages_agreed', o); }
  if ($(r.flsa_cl_violtn_cnt) > 0) {
    add(p, 'F02.cases'); add(p, 'F02.minors', $(r.flsa_cl_minor_cnt)); add(p, 'F02.child_labor_penalties', $(r.flsa_cl_cmp_assd_amt));
    if (!$(r.flsa_cl_cmp_assd_amt)) add(p, 'F02.cases_no_child_labor_penalty_shown');
  }
  if (/^(R|W|RW)$/.test(r.flsa_repeat_violator ?? '')) {
    add(p, 'F03.cases_marked_repeat_or_willful');
    if (!$(r.flsa_cmp_assd_amt) && !$(r.cmp_assd)) { add(p, 'F03.no_penalty_shown'); if ($(r.flsa_bw_atp_amt) > 0) add(p, 'F03.no_penalty_shown_with_flsa_back_wages'); }
  }
}
const site = new Map(insp.map((r) => [r.activity_nr, r])); const tally = new Map();
for (const v of viol) {
  if (v.delete_flag === 'X') continue;
  const t = tally.get(v.activity_nr) ?? { a: 0, b: 0, srw: 0, nc: {} }; tally.set(v.activity_nr, t);
  t.a += $(v.initial_penalty); t.b += $(v.current_penalty);
  if (!v.final_order_date) continue;
  if (/^[SRW]$/.test(v.viol_type)) t.srw += 1;
  const c = { 4: 4, E: 4, 5: 5, W: 5, 6: 6, S: 6, 7: 7, A: 7 }[v.abate_complete]; if (c) t.nc[c] = (t.nc[c] ?? 0) + 1;
}
same('every citation belongs to a pulled inspection', [...tally.keys()].every((a) => site.has(a)), true);
const NC = { 4: 'code_4_out_of_business', 5: 'code_5_worksite_changed', 6: 'code_6_solicitor_advised', 7: 'code_7_ad_discretion' };
for (const r of insp) {
  const p = r.site_state || 'not stated'; const t = tally.get(r.activity_nr) ?? { a: 0, b: 0, srw: 0, nc: {} };
  for (const w of ['all', (r.reporting_id ?? '').charAt(2) === '5' ? 'state_run' : 'federal_run']) {
    add(p, `F04.${w}.${r.insp_scope === 'D' ? 'records_with_no_inspection' : 'inspections_made'}`);
    if (t.srw) { add(p, `F04.${w}.inspections_with_final_serious_repeat_or_willful`); add(p, `F04.${w}.citations`, t.srw); }
    if (t.a > 0) add(p, `F05.${w}.inspections_with_a_first_penalty`);
    if (t.b < t.a) add(p, `F05.${w}.lowered`); if (t.b > t.a) add(p, `F05.${w}.raised`);
    add(p, `F05.${w}.first_total`, t.a); add(p, `F05.${w}.current_total`, t.b);
    const codes = Object.entries(t.nc);
    if (codes.length) { add(p, `F06.${w}.inspections`); for (const [c, k] of codes) { add(p, `F06.${w}.citations`, k); add(p, `F06.${w}.${NC[c]}`, k); } }
  }
}
const walk = (o, path, got, label) => { for (const [k, v] of Object.entries(o)) { const q = path ? `${path}.${k}` : k; if (typeof v === 'object') walk(v, q, got, label); else same(`${label} ${q}`, Math.round(got.get(q) ?? 0), v); } };
walk(key.counts.nation, '', nation, 'nation');
same('same places', [...places.keys()].sort(), Object.keys(key.counts.places).sort());
for (const [p, o] of Object.entries(key.counts.places)) walk(o, '', places.get(p) ?? new Map(), p);
for (const k of key.kinds) {
  for (const a of k.agency_text) {
    const m = JSON.parse(readFileSync(join(raw, 'meta', `meta_${a.table}.json`))); const x = (Array.isArray(m) ? m : m.data).find((y) => y.short_name === a.field);
    same(`${k.id} ${a.field} agency words`, [x.full_name, x.variable_description, x.allowed_value_list || ''], [a.name, a.description, a.codes]);
  }
  for (const l of k.law) {
    const text = readFileSync(join(ecfr, `${l.cite.match(/§ ([\d.]+)/)[1]}.xml`), 'utf8').replace(/<[^>]+>/g, '').replace(/\s+/g, ' ');
    same(`${k.id} ${l.cite} word for word`, text.includes(l.quote), true);
  }
}
const list = (n) => [...readFileSync(join(ecfr, '1952.xml'), 'utf8').split('<HEAD>Subpart ')[n].matchAll(/1952\.\d+ (?:The )?([^<.]+)\.</g)].map((m) => m[1]).sort();
same('full state plans, 29 CFR 1952 subpart A', Object.values(key.state_plans.private_and_public).sort(), list(1));
same('public-worker state plans, 29 CFR 1952 subpart B', Object.values(key.state_plans.state_and_local_government_only).sort(), list(2));
console.log(`${ok} checks equal, ${bad} failed`);
process.exit(bad ? 1 : 0);
