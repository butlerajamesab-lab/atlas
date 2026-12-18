import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { parseCsvText, referenceTable, loadReferenceRows } from '../src/reference/referenceTables.js';
import { moneyRecords, stateFromCityState, committeeIdFromRecipient } from '../src/adapters/moneyMatchFiles.js';
import { buildMoneyLanes } from '../src/lanes/moneyLanes.js';
import { laneForStream } from '../src/foundation/laneRegistry.js';

// Rows cut, unchanged, from atlas-money-influence/v2/wa-stack-org-fec-matches.csv
// (CASCADIA HC GROUP LLC and BAKER TILLY US LLP rows) and
// v3/wa-stack-org-pdc-and-variant-matches.csv (the 9 FEC variant rows,
// the ASHLEY HOUSE lobbying summary and twelve 2026 PDC contributions).
// Organizations only; no individual is named in either file.
const b = (n) => readFileSync(new URL(`./fixtures/money/${n}`, import.meta.url));
const sha = (x) => createHash('sha256').update(x).digest('hex');
const fec = b('fec-v2.csv');
const pdc = b('pdc-v3.csv');
const records = () => moneyRecords({ fecRows: parseCsvText(fec.toString()), fecSha: sha(fec), pdcRows: parseCsvText(pdc.toString()), pdcSha: sha(pdc) });

test('money lanes carry no CMS name: the match fields stay out of every lane record', () => {
  for (const r of records()) {
    for (const f of ['name_as_cms_lists', 'name_as_source_lists', 'cms_nodes', 'wa_ccns', 'wa_facilities', 'match_basis']) {
      assert.ok(!(f in r.payload), `${f} leaked into ${r.stream_id}`);
    }
  }
});

test('lobbying rows (annual totals, no date) are not lane records; FEC variant rows join the FEC lane', () => {
  const rs = records();
  assert.equal(rs.filter((r) => r.stream_id === 'wa_pdc_contributions_wa_stack_names').length, 12);
  assert.equal(rs.filter((r) => r.stream_id === 'fec_schedule_a_receipts_wa_stack_names').length, 6 + 9);
});

test('the gate admits every record and the sums equal the filed amounts', () => {
  const r = buildMoneyLanes(records(), { as_of: '2026-12-18' });
  assert.deepEqual(r.gate.lanes.fec_schedule_a_receipt, { admitted: 15, held: {} });
  assert.deepEqual(r.gate.lanes.wa_pdc_contribution, { admitted: 12, held: {} });
  const filed = parseCsvText(pdc.toString()).filter((x) => x.dataset === 'contributions').reduce((s, x) => s + Number(x.amount), 0);
  assert.equal(r.lanes.wa_pdc_contribution.amount_recorded, Math.round(filed * 100) / 100);
  assert.equal(r.run_hash, buildMoneyLanes(records(), { as_of: '2026-12-18' }).run_hash);
});

test('the FEC lane joins on the FEC committee id; the PDC lane joins on nothing official', () => {
  assert.deepEqual(laneForStream('fec_schedule_a_receipts_wa_stack_names').joinable_ids, ['committee_id']);
  assert.deepEqual(laneForStream('wa_pdc_contributions_wa_stack_names').joinable_ids, []);
  assert.equal(committeeIdFromRecipient('NAIOP-PAC (C00233304)'), 'C00233304');
  assert.equal(stateFromCityState('IRVINE CA'), 'CA');
  assert.equal(stateFromCityState('Federal Way, WA'), 'WA');
  assert.equal(stateFromCityState(', '), '');
});

test('name-match tables refuse any row not labeled shared_detail_not_identity', () => {
  const table = { ...referenceTable('money_name_match_fec_wa_stack'), sha256: sha(fec) };
  const t = loadReferenceRows(table, fec);
  assert.ok(t.by_ccn.size > 0);
  const relabeled = Buffer.from(fec.toString().replace(/shared_detail_not_identity\s*$/m, 'identity'));
  assert.throws(() => loadReferenceRows({ ...table, sha256: sha(relabeled) }, relabeled), /required_value/);
  const pt = loadReferenceRows({ ...referenceTable('money_name_match_pdc_wa_stack'), sha256: sha(pdc) }, pdc);
  assert.equal(pt.rows.length, 29);
});

test('v3 variant rows: the report line is read from "line 11AI: ..." so no receipt lands in a blank line', () => {
  const r = buildMoneyLanes(records(), { as_of: '2026-12-18' });
  assert.equal(r.lanes.fec_schedule_a_receipt.by_fec_line['(blank)'], undefined);
  const v3 = parseCsvText(pdc.toString()).filter((x) => x.dataset === 'schedule_a');
  const line15 = v3.filter((x) => x.recipient_office_or_type.startsWith('line 15:')).length;
  assert.equal(line15, 1);
});
