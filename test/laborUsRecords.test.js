// Wages and workplace safety records (key docs/keys/labor-us/US_LABOR_KEY_v0.2.json). Made-up rows, each one a trap.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { build, csv, mayBePerson } from '../scripts/lanes/labor-us-2027-01/build_labor_us.mjs';

const key = JSON.parse(readFileSync(new URL('../docs/keys/labor-us/US_LABOR_KEY_v0.2.json', import.meta.url)));
const wage = (x) => ({ case_id: 1, legal_name: 'Acme Foods LLC', trade_nm: '', st_cd: 'TX', flsa_repeat_violator: 'N/A', ...x });
const visit = (x) => ({ activity_nr: 9, estab_name: 'ACME STEEL INC', site_state: 'TX', reporting_id: '0626300', insp_scope: 'B', open_date: '2024-01-02T00:00:00', ...x });
const cite = (x) => ({ activity_nr: 9, citation_id: '01001', viol_type: 'S', final_order_date: '2024-05-01', initial_penalty: 100, current_penalty: 100, abate_complete: '2', ...x });
const run = (o) => build({ whd: [], insp: [], viol: [], key, ...o });
const find = (T, id) => T.findings.find((f) => f.finding_id === id);

test('every name and street is printed, and a name that may be a person is marked', () => {
  for (const n of ['Jane Doe', 'Jane Doe dba Doe Farms', 'Doe Enterprises Inc; Jane Doe', '']) assert.equal(mayBePerson(n), true, n);
  assert.equal(mayBePerson('Acme Construction'), false);
  const T = run({ whd: [wage({ legal_name: 'Jane Doe', trade_nm: 'Corner Restaurant', street_addr_1_txt: '1 Main St', flsa_ot_bw_atp_amt: 5 })] });
  const f = JSON.parse(T.records[0].fields);
  assert.deepEqual([T.records[0].name_as_printed, f.trade_name, f.street, f.may_be_a_person], ['Jane Doe', 'Corner Restaurant', '1 Main St', true]);
});

test('a record keeps its id and fingerprint until the agency changes what it prints', () => {
  const one = (x) => run({ whd: [wage({ flsa_ot_bw_atp_amt: 5, load_dt: '2026-01-01', ...x })] }).records[0];
  assert.equal(one().fingerprint, one({ load_dt: '2027-01-01' }).fingerprint);
  assert.notEqual(one().fingerprint, one({ legal_name: 'Acme Foods II LLC' }).fingerprint);
  assert.equal(one().record_id, one({ legal_name: 'Acme Foods II LLC' }).record_id);
});

test('a blank amount or count is never a finding, and a missing number of minors is said', () => {
  assert.equal(run({ whd: [wage({ flsa_ot_bw_atp_amt: null })] }).findings.length, 0);
  const T = run({ whd: [wage({ flsa_cl_violtn_cnt: 2, flsa_cl_minor_cnt: 0 })] });
  assert.match(T.finding_records[0].line, /number of minors not printed/);
});

test('a penalty under any law keeps a case out of F03', () => {
  assert.equal(find(run({ whd: [wage({ flsa_repeat_violator: 'R', cmp_assd: 10 })] }), 'labor.F03.tx'), undefined);
  assert.equal(find(run({ whd: [wage({ flsa_repeat_violator: 'R', cmp_assd: 0 })] }), 'labor.F03.tx').count, 1);
});

test('deleted and not-final citations do not count, and no-inspection records are kept apart', () => {
  const insp = [visit(), visit({ activity_nr: 10, insp_scope: 'D' })];
  assert.equal(run({ insp, viol: [cite({ delete_flag: 'X' })] }).findings.length, 0);
  assert.equal(find(run({ insp, viol: [cite({ final_order_date: null })] }), 'labor.F04.tx'), undefined);
  const m = JSON.parse(find(run({ insp, viol: [cite()] }), 'labor.F04.tx').measures);
  assert.deepEqual([m.inspections_made, m.records_with_no_inspection], [1, 1]);
});

test('"not completed" is a gap for federal inspectors and no broken rule for a state program', () => {
  const T = run({ insp: [visit(), visit({ activity_nr: 11, site_state: 'CA', reporting_id: '0950615' })], viol: [cite({ abate_complete: '7' }), cite({ activity_nr: 11, abate_complete: 'E' })] });
  assert.equal(find(T, 'labor.F06.tx').group, 'gap');
  assert.equal(find(T, 'labor.F06.ca.state-run').group, 'open');
  assert.equal(find(T, 'labor.F06.ca'), undefined);
});

test('places outside the states count for the nation only, and every link points at a record', () => {
  const T = run({ whd: [wage({ st_cd: null, flsa_ot_bw_atp_amt: 5 })] });
  assert.deepEqual(T.findings.map((f) => f.jurisdiction), ['US']);
  const ids = new Set(T.records.map((r) => r.record_id));
  assert.ok(T.finding_records.every((l) => ids.has(l.record_id)));
  assert.equal(csv(['a'], [{ a: 'x,"y"' }]), 'a\n"x,""y"""\n');
});
