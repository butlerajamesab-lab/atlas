// Money lanes (engine atlas.lanes.money 1.0.0): FEC Schedule A receipts
// and WA PDC contributions, after the foundation gate. Output is sums
// the filings support, per lane, per year and per recipient. Nothing
// here names a CMS owner: that link lives only in the money name-match
// reference tables, labeled shared_detail_not_identity. No scores, no
// ranks; "recorded" amounts are what the filing reports.

import { runGate } from '../foundation/gate.js';
import { sha256 } from '../substrate/canonical.js';

export const MONEY_ENGINE = Object.freeze({ engine_id: 'atlas.lanes.money', engine_version: '1.0.0' });
const LANES = ['fec_schedule_a_receipt', 'wa_pdc_contribution'];

export const MONEY_DEFINITIONS = Object.freeze({
  records: 'records admitted from the lane (a record id filed twice counts once)',
  amount_recorded: 'sum of the amount each filing reports; FEC Line 17 rows are receipts into PAC non-contribution accounts and bank rows are interest, both kept as filed and visible by fec_line',
  by_year: 'by the year of the receipt date',
  by_recipient: 'by recipient committee or campaign as filed',
  by_fec_line: 'FEC only: by report line (11AI contributions, 12 transfers, 17 other receipts, ...)',
});

const round2 = (n) => Math.round(n * 100) / 100;
const bump = (obj, key, amt) => {
  const g = (obj[key] ??= { records: 0, amount_recorded: 0 });
  g.records += 1;
  g.amount_recorded += amt;
};
const finish = (obj) => Object.fromEntries(Object.entries(obj).sort(([a], [b]) => a.localeCompare(b))
  .map(([k, v]) => [k, { records: v.records, amount_recorded: round2(v.amount_recorded) }]));

export function buildMoneyLanes(records, { as_of: asOf }) {
  const gate = runGate(records, { as_of: asOf });
  const byRef = new Map(records.map((r) => [`${r.stream_id}\u0000${r.offset}`, r]));
  const lanes = {};
  for (const a of gate.admitted) {
    if (!LANES.includes(a.lane_id)) continue;
    const p = byRef.get(`${a.ref.stream_id}\u0000${a.ref.offset}`).payload;
    const amt = Number.isFinite(p.amount) ? p.amount : 0;
    const l = (lanes[a.lane_id] ??= { records: 0, amount_recorded: 0, blank_amounts: 0, by_year: {}, by_recipient: {}, by_fec_line: {} });
    l.records += 1;
    l.amount_recorded += amt;
    if (!Number.isFinite(p.amount)) l.blank_amounts += 1;
    bump(l.by_year, a.source_date.slice(0, 4), amt);
    bump(l.by_recipient, p.recipient || '(blank)', amt);
    if (a.lane_id === 'fec_schedule_a_receipt') bump(l.by_fec_line, p.fec_line || '(blank)', amt);
  }
  const out = Object.fromEntries(Object.entries(lanes).sort(([a], [b]) => a.localeCompare(b)).map(([k, l]) => [k, {
    records: l.records,
    amount_recorded: round2(l.amount_recorded),
    blank_amounts: l.blank_amounts,
    by_year: finish(l.by_year),
    by_recipient: finish(l.by_recipient),
    ...(k === 'fec_schedule_a_receipt' ? { by_fec_line: finish(l.by_fec_line) } : {}),
  }]));
  const { admitted, held, ...gateSummary } = gate;
  const body = { engine: MONEY_ENGINE, definitions: MONEY_DEFINITIONS, gate: gateSummary, lanes: out };
  return { ...body, run_hash: sha256(body) };
}
