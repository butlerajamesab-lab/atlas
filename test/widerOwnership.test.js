// Wider ownership on real files: CVS's SEC Exhibit 21, CMS's December 2026 MA contract
// file, and CMS owner rows (organizations only) for Omnicare, Humana's WA home health
// agencies and "RN PCVS INC" (a substring trap).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parseExhibit21, normalizeOrgName, nameTies, NAME_TIE_LABEL } from '../src/stack/widerOwnership.js';
import { readListings, readMaParents } from '../scripts/build-wider-ownership.mjs';

const DIR = new URL('./fixtures/wider-ownership/', import.meta.url).pathname;

test('Exhibit 21 parses to the 458 subsidiaries CVS lists', () => {
  const items = parseExhibit21(readFileSync(`${DIR}cvs-health-10k-2025-exhibit21.htm`, 'utf8'));
  assert.equal(items.length, 458);
  assert.ok(items.some((x) => x.name === 'Omnicare, LLC' && x.jurisdiction === 'Delaware'));
  assert.ok(items.some((x) => x.name === 'Aetna Inc.' && x.level === 1));
});

test('Omnicare ties by name only, role 72 on 5 WA homes, never counted as ownership', async () => {
  const listings = await readListings(DIR);
  const ex = parseExhibit21(readFileSync(`${DIR}cvs-health-10k-2025-exhibit21.htm`, 'utf8'));
  const ties = nameTies(ex.map((x) => x.name), listings, { source: 'sec_exhibit21' });
  const om = ties.find((t) => t.owner_associate_id === '0648219162');
  assert.equal(om.label, NAME_TIE_LABEL);
  assert.deepEqual([...new Set(om.listings_by_state.WA.map((x) => x.ccn))].sort(), ['505075', '505239', '505309', '505350', '505372A']);
  assert.ok(om.listings_by_state.WA.every((x) => x.role_code === '72'));
  assert.equal(om.by_kind_in_state.WA, undefined);
  assert.equal(ties.some((t) => t.owner_associate_id === '2365472701'), false, 'RN PCVS INC must not match');
});

test('Humana: CMS MA parent name meets the WA home health owner rows', async () => {
  const listings = await readListings(DIR);
  const parents = await readMaParents(`${DIR}Monthly_Report_By_Contract_2026_12.csv`);
  const ties = nameTies(parents, listings, { source: 'cms_ma_partd_parent_organization' });
  const h = ties.find((t) => t.owner_associate_id === '5294862660');
  assert.equal(h.outside_name, 'Humana Inc.');
  assert.deepEqual(h.by_kind_in_state.WA, { HHA: 7 });
});

test('normalization is declared and narrow', () => {
  assert.equal(normalizeOrgName(' Omnicare,  L.L.C. '), 'OMNICARE L L C');
  assert.notEqual(normalizeOrgName('Omnicare, L.L.C.'), normalizeOrgName('Omnicare, LLC'));
});
