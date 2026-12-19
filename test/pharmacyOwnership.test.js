// WA pharmacy ownership, graded on real NPPES rows against the frozen key.
// Fixture: 22 WA pharmacy organizations from the NPPES December 2026 file (every key
// case with listed NPIs, each trap, one store of each big chain), organization fields
// only. Authorized officials, phones, mailing and street addresses, licenses and tax IDs
// are blanked. The SEC files are the pinned Exhibit 21 files.
import test from 'node:test';
import assert from 'node:assert/strict';
import { copyFileSync, mkdtempSync, readdirSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { readPharmacies, filersFromPins, verifyPharmacySources } from '../scripts/build-pharmacy-ownership.mjs';
import { pharmacyNameForm, pharmacyTies, checkPharmacyKey } from '../src/stack/pharmacyOwnership.js';

const DIR = new URL('./fixtures/pharmacy-ownership/', import.meta.url).pathname;
const CVS = new URL('./fixtures/wider-ownership/cvs-health-10k-2025-exhibit21.htm', import.meta.url).pathname;
const KEY = JSON.parse(readFileSync(new URL('../docs/keys/wa-pharmacy-ownership.key.json', import.meta.url), 'utf8'));
const [NPIDATA, OTHERNAME] = KEY.source_files['nppes-2026-12.zip'].entries;

function secDir() {
  const d = mkdtempSync(join(tmpdir(), 'pharm-sec-'));
  for (const f of readdirSync(DIR).filter((x) => x.endsWith('.htm'))) copyFileSync(join(DIR, f), join(d, f));
  copyFileSync(CVS, join(d, 'cvs-health-10k-2025-exhibit21.htm'));
  return d;
}

async function run() {
  const pharmacies = await readPharmacies(join(DIR, 'nppes-fixture.zip'), { state: 'WA', npidataEntry: NPIDATA, othernameEntry: OTHERNAME });
  return { pharmacies, result: pharmacyTies(pharmacies, filersFromPins(KEY, secDir())) };
}

test('name form: dotted abbreviations, Exhibit 21 trailers, nothing fuzzy', () => {
  assert.equal(pharmacyNameForm('Washington CVS Pharmacy, L.L.C.'), pharmacyNameForm('WASHINGTON CVS PHARMACY LLC'));
  assert.equal(pharmacyNameForm('Fred Meyer Stores, Inc. [Ohio]', { exhibit21: true }), 'FRED MEYER STORES INC');
  assert.equal(pharmacyNameForm('Safeway Inc. and its subsidiaries:', { exhibit21: true }), 'SAFEWAY INC');
  assert.notEqual(pharmacyNameForm('COSTCO WHOLESALE CORPORATION'), pharmacyNameForm('COSTCO WHOLESALE CORP /NEW'));
  assert.notEqual(pharmacyNameForm('ALBERTSONS LLC'), pharmacyNameForm('Albertsons Safeway LLC and its subsidiaries:', { exhibit21: true }));
  // a bracket inside an NPI name is kept: the trailer rule is for Exhibit 21 lines only
  assert.equal(pharmacyNameForm('X PHARMACY [WA]'), 'X PHARMACY [WA]');
});

test('fixture rows: every listed-NPI key case, parent ties and traps hold', async () => {
  const { pharmacies, result } = await run();
  assert.equal(pharmacies.length, 22);
  const keySmall = {
    ...KEY,
    expected_ties: KEY.expected_ties.filter((e) => e.npis),
    must_not_tie: KEY.must_not_tie,
  };
  assert.deepEqual(checkPharmacyKey(result, keySmall).failures, []);
  // one store of each big chain ties to its filer through the listed name form
  const tickerOf = (name) => result.records.find((r) => r.legal_name === name).ties.filter((t) => t.via === 'legal_name').map((t) => t.ticker);
  assert.deepEqual(tickerOf('WASHINGTON CVS PHARMACY LLC'), ['CVS']);
  assert.deepEqual(tickerOf('SAFEWAY INC'), ['ACI']);
  assert.deepEqual(tickerOf('FRED MEYER STORES INC'), ['KR']);
  assert.deepEqual(tickerOf('WALGREEN CO'), ['WBA']);
  assert.deepEqual(tickerOf('WALMART INC.'), ['WMT']);
  // other names come from the othername file too (Omnicare names on Evergreen's NPIs)
  const ev = result.records.find((r) => r.npi === '1750492617');
  assert.ok(ev.other_names.some((n) => /^Omnicare of Spokane/i.test(n)));
  assert.ok(result.records.every((r) => !r.other_names.includes('<UNAVAIL>')));
  // no individual's name is carried
  assert.ok(result.records.every((r) => !Object.keys(r).some((k) => /official/i.test(k))));
  assert.ok(result.records.every((r) => r.ties.every((t) => t.label === 'shared_detail_not_identity')));
});

test('source pins: the fixture zip is refused as the pinned NPPES file', async () => {
  await assert.rejects(verifyPharmacySources(KEY, { zipPath: join(DIR, 'nppes-fixture.zip'), secDir: secDir() }), /NPPES zip differs/);
});
