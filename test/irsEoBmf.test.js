import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  parseIrsBmf, normalizeIrsBmfRow, irsBmfRulingHold, irsBmfUrl, ingestIrsEoBmf, IRS_BMF_SOURCE_ID,
} from '../src/adapters/irsExemptOrgAdapter.js';

// Four real rows of https://www.irs.gov/pub/irs-soi/eo_wa.csv (release of
// 2026-12-07, fetched 2026-12-21), with the ICO ("in care of") column blanked.
const BYTES = readFileSync(new URL('./fixtures/irs-eo-bmf-wa-sample.csv', import.meta.url));
const rows = parseIrsBmf(BYTES);
const byEin = Object.fromEntries(rows.map((r) => [r.EIN, r]));

test('a listing is keyed by EIN and dated by its ruling month', () => {
  const s = normalizeIrsBmfRow(byEin['510216586'], { state: 'WA' });
  assert.equal(s.signal_type, 'irs_exempt_org_listing');
  assert.equal(s.payload.external_id, 'irs_bmf_510216586');
  assert.equal(s.payload.ein, '510216586');
  assert.equal(s.payload.name, 'PROVIDENCE HEALTH & SERVICES WASHINGTON');
  assert.equal(s.payload.ruling_month, '200112');
  assert.equal(s.payload.event_date, '2001-12');
  assert.equal(s.payload.date_precision, 'month');
  assert.equal(s.timestamp, '2001-12-01T00:00:00.000Z');
  assert.equal(s.provenance.source_url, 'https://www.irs.gov/pub/irs-soi/eo_wa.csv');
});

test('the in-care-of name is never read into the record', () => {
  const row = { ...byEin['010555614'], ICO: '% A PERSON' };
  const s = normalizeIrsBmfRow(row, { state: 'WA' });
  assert.ok(!JSON.stringify(s).includes('A PERSON'));
  assert.ok(!('ico' in s.payload));
});

test('a ruling of 000000 or an unreadable month is held', () => {
  assert.equal(irsBmfRulingHold(byEin['030558166']), 'source_date_missing');
  assert.equal(irsBmfRulingHold({ RULING: '201913' }), 'source_date_invalid');
  assert.equal(irsBmfRulingHold({ RULING: '2019' }), 'source_date_invalid');
  assert.equal(irsBmfRulingHold(byEin['811244422']), null);
});

test('a file missing a published column is refused', () => {
  assert.throws(() => parseIrsBmf(Buffer.from('EIN,NAME\n123456789,X\n')), /irs_bmf_column_missing/);
  assert.throws(() => irsBmfUrl('W1'), /irs_bmf_state_invalid/);
});

test('a run posts the dated listings, holds the rest and reports the file it read', async () => {
  const posted = [];
  const r = await ingestIrsEoBmf({
    state: 'WA',
    fetchFile: async () => ({ url: irsBmfUrl('WA'), bytes: BYTES, lastModified: 'Mon, 07 Dec 2026 05:12:55 GMT' }),
    post: async (signals) => { posted.push(...signals); return { accepted: true, status: 'completed', ingested_count: signals.length, run_id: 'r1' }; },
  });
  assert.equal(r.accepted, true);
  assert.equal(r.rows_read, 4);
  assert.equal(r.listings, 3);
  assert.deepEqual(r.held, [{ record_id: '030558166', reason: 'source_date_missing', ruling: '000000' }]);
  assert.equal(posted.length, 3);
  assert.equal(r.source_last_modified, 'Mon, 07 Dec 2026 05:12:55 GMT');
  assert.match(r.source_sha256, /^[0-9a-f]{64}$/);
  assert.equal(IRS_BMF_SOURCE_ID, 'irs_eo_bmf');
});

test('a refused batch makes the run not accepted', async () => {
  const r = await ingestIrsEoBmf({ fetchFile: async () => ({ url: irsBmfUrl('WA'), bytes: BYTES }), post: async () => ({ accepted: false, status: 'failed', run_id: 'x' }) });
  assert.equal(r.accepted, false);
});
