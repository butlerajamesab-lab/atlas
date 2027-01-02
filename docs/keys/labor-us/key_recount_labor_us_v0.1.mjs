#!/usr/bin/env node
// Second count of every number in US_LABOR_SAMPLE_KEY_v0.1.json, from the saved raw rows, and a word-for-word
// check of each law quote against eCFR XML. Shares no code with the script that first counted them.
//   node key_recount_labor_us_v0.1.mjs RAW_DIR ECFR_DIR PRISM_READER_DATA_JS
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { gunzipSync } from 'node:zlib';
import { join } from 'node:path';

const [raw, ecfr, reader] = process.argv.slice(2);
const key = JSON.parse(readFileSync(new URL('./US_LABOR_SAMPLE_KEY_v0.1.json', import.meta.url)));
let bad = 0;
const check = (what, got, want) => {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  if (!ok) bad += 1;
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}: ${JSON.stringify(got)}${ok ? '' : ` expected ${JSON.stringify(want)}`}`);
};
const load = (n) => {
  const b = readFileSync(join(raw, n));
  check(`${n} sha256`, createHash('sha256').update(b).digest('hex'), key.sources[n].sha256);
  const rows = JSON.parse(b);
  check(`${n} rows`, rows.length, key.sources[n].rows);
  return rows;
};
const num = (x) => Number(x ?? 0);
const total = (rows, f) => Math.round(rows.reduce((s, r) => s + num(r[f]), 0));
const uniq = (xs) => new Set(xs).size;

const whd = load('whd2024.json');
const insp = load('insp.json');
const viol = load('viol.json').filter((v) => v.delete_flag !== 'X');
check('one row per case', uniq(whd.map((r) => r.case_id)), whd.length);

const ot = whd.filter((r) => num(r.flsa_ot_bw_atp_amt) > 0);
const cl = whd.filter((r) => num(r.flsa_cl_violtn_cnt) > 0);
const rw = whd.filter((r) => /^(R|W|RW)$/.test(r.flsa_repeat_violator ?? ''));
const rw0 = rw.filter((r) => !num(r.flsa_cmp_assd_amt) && !num(r.cmp_assd));
const fin = viol.filter((v) => v.final_order_date);
const srw = fin.filter((v) => ['S', 'R', 'W'].includes(v.viol_type));
const pen = new Map();
for (const v of viol) {
  const p = pen.get(v.activity_nr) ?? [0, 0];
  pen.set(v.activity_nr, [p[0] + num(v.initial_penalty), p[1] + num(v.current_penalty)]);
}
const P = [...pen.values()];
const nc = fin.filter((v) => '4567'.includes(v.abate_complete || '-'));
const code = (c) => nc.filter((v) => v.abate_complete === c).length;
const counted = {
  F01: { cases: ot.length, overtime_back_wages_agreed: total(ot, 'flsa_ot_bw_atp_amt'), states_and_territories: uniq(ot.map((r) => r.st_cd)) },
  F02: { cases: cl.length, minors: total(cl, 'flsa_cl_minor_cnt'), child_labor_penalties: total(cl, 'flsa_cl_cmp_assd_amt'), cases_no_child_labor_penalty_shown: cl.filter((r) => !num(r.flsa_cl_cmp_assd_amt)).length },
  F03: { cases_marked_repeat_or_willful: rw.length, no_penalty_shown: rw0.length, no_penalty_shown_with_flsa_back_wages: rw0.filter((r) => num(r.flsa_bw_atp_amt) > 0).length },
  F04: { inspections: insp.length, inspections_with_final_serious_repeat_or_willful: uniq(srw.map((v) => v.activity_nr)), citations: srw.length },
  F05: { inspections_with_a_first_penalty: P.filter((p) => p[0] > 0).length, lowered: P.filter((p) => p[1] < p[0]).length, raised: P.filter((p) => p[1] > p[0]).length, first_total: Math.round(P.reduce((s, p) => s + p[0], 0)), current_total: Math.round(P.reduce((s, p) => s + p[1], 0)) },
  F06: { citations: nc.length, inspections: uniq(nc.map((v) => v.activity_nr)), code_4_out_of_business: code('4'), code_5_worksite_changed: code('5'), code_6_solicitor_advised: code('6'), code_7_ad_discretion: code('7') },
};
for (const f of key.findings) {
  check(f.id, counted[f.id], f.counts);
  const pool = f.example.table === 'WHD_enforcement' ? whd.filter((r) => r.case_id === f.example.id)
    : insp.filter((r) => r.activity_nr === f.example.id);
  check(`${f.id} example row found`, pool.length, 1);
  for (const [k, v] of Object.entries(f.example.fields)) check(`${f.id} example ${k}`, pool[0][k], v);
  const mine = viol.filter((v) => v.activity_nr === f.example.id);
  for (const [k, v] of Object.entries(f.example.citation_totals ?? {})) {
    check(`${f.id} example ${k}`, {
      citations: mine.length, first_penalty: total(mine, 'initial_penalty'), current_penalty: total(mine, 'current_penalty'),
      marked_not_completed: nc.filter((x) => x.activity_nr === f.example.id).length,
      final_serious_repeat_or_willful: srw.filter((x) => x.activity_nr === f.example.id).length,
    }[k], v);
  }
  for (const l of f.law) {
    const section = l.cite.match(/§ ([\d.]+)/)[1];
    const text = readFileSync(join(ecfr, `${section}.xml`), 'utf8').replace(/<[^>]+>/g, '').replace(/\s+/g, ' ');
    check(`${f.id} ${l.cite} quote is word for word`, text.includes(l.quote), true);
  }
}
const s0 = viol.filter((v) => v.viol_type === 'S' && !num(v.current_penalty));
check('T1 serious items at $0', [s0.length, s0.filter((v) => /[A-Z]$/.test(v.citation_id)).length], [key.traps.T1.items, key.traps.T1.grouped]);
const openDate = new Map(insp.map((r) => [r.activity_nr, r.open_date.slice(0, 10)]));
const late = viol.filter((v) => {
  const d = new Date(`${openDate.get(v.activity_nr)}T00:00:00Z`);
  d.setUTCMonth(d.getUTCMonth() + 6);
  return v.issuance_date && v.issuance_date.slice(0, 10) > d.toISOString().slice(0, 10);
});
check('T2 citations issued over six months after opening', late.length, key.traps.T2.citations);

const js = readFileSync(reader, 'utf8');
const field = js.match(/"names"\s*:\s*"([^"]+)"/)[1];
const names = JSON.parse(gunzipSync(Buffer.from(field, 'base64')));
const form = (s) => (s ?? '').toUpperCase().replace(/[.,]/g, ' ').replace(/\s+/g, ' ').trim();
const known = new Set(Object.entries(names).flatMap(([st, l]) => l.map((a) => [form(a[0]), form(a[1]), st.toUpperCase()].join('|'))));
const shared = whd.filter((r) => form(r.cty_nm) && [r.legal_name, r.trade_nm].some((n) => form(n) && known.has([form(n), form(r.cty_nm), r.st_cd].join('|'))));
check('shared name, city and state with the Explorer', shared.length, key.connections.shared_detail.cases);
console.log(bad ? `${bad} FAILED` : 'all equal');
process.exit(bad ? 1 : 0);
