// Wider ownership on real files: CVS's SEC Exhibit 21, CMS's December 2026 MA contract
// file, and CMS owner rows (organizations only) for Omnicare, Humana's WA home health
// agencies and "RN PCVS INC" (a substring trap).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parseExhibit21, normalizeOrgName, nameTies, NAME_TIE_LABEL } from '../src/stack/widerOwnership.js';
import { readListings, readMaParents, verifyWiderOwnershipSources } from '../scripts/build-wider-ownership.mjs';

const DIR = new URL('./fixtures/wider-ownership/', import.meta.url).pathname;

test('Exhibit 21 parses all 461 rows CVS lists, whatever the bullet glyph does', () => {
  const items = parseExhibit21(readFileSync(`${DIR}cvs-health-10k-2025-exhibit21.htm`, 'utf8'));
  assert.equal(items.length, 461);
  assert.equal(new Set(items.map((x) => `${x.name}|${x.jurisdiction}`)).size, 460);
  const names = new Set(items.map((x) => x.name));
  assert.equal(names.size, 446);
  // glyph on the same line; glyph in an empty element; no jurisdiction at all
  for (const n of ['Noah HoldCo II, Inc.', 'Carbon Parent Acquisition, LLC', 'Liberty Health Partners LLC', 'Oak Street Health LLC', 'CVS Pharmacy Overseas Online, LLC', 'Remedy Partners, LLC']) assert.ok(names.has(n), n);
  assert.ok(![...names].some((n) => /continued/i.test(n)));
  assert.ok(![...names].some((n) => /\)\*?$/.test(n)));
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

test('a key check refuses sources that differ from the frozen pins', async () => {
  const key = JSON.parse(readFileSync(new URL('../docs/keys/wa-wider-ownership.key.json', import.meta.url), 'utf8'));
  const viKey = JSON.parse(readFileSync(new URL('../docs/keys/wa-vertical-integration.key.json', import.meta.url), 'utf8'));
  const { execFileSync } = await import('node:child_process');
  const { writeFileSync, mkdtempSync } = await import('node:fs');
  const tmp = mkdtempSync('/tmp/wo-');
  writeFileSync(`${tmp}/ma.csv`, execFileSync('unzip', ['-p', `${DIR}monthly-enrollment-contract-december-2026.zip`, 'Monthly_Report_By_Contract_2026_12/Monthly_Report_By_Contract_2026_12.csv']));
  writeFileSync(`${tmp}/ex21.htm`, readFileSync(`${DIR}cvs-health-10k-2025-exhibit21.htm`, 'utf8') + '\n');
  const opts = { cmsDir: DIR, maPath: `${tmp}/ma.csv`, maZipPath: `${DIR}monthly-enrollment-contract-december-2026.zip`, viKey };
  // pinned Exhibit 21 and MA zip pass their own checks; the fixture's CMS files are subsets, so they differ
  await assert.rejects(verifyWiderOwnershipSources(key, { ...opts, ex21Path: `${DIR}cvs-health-10k-2025-exhibit21.htm` }), (e) => !/exhibit21|MA zip|--ma CSV/.test(e.message) && /CMS file/.test(e.message));
  await assert.rejects(verifyWiderOwnershipSources(key, { ...opts, ex21Path: `${tmp}/ex21.htm` }), /exhibit21 sha256 differs/);
  await assert.rejects(verifyWiderOwnershipSources(key, { ...opts, ex21Path: `${DIR}cvs-health-10k-2025-exhibit21.htm`, maZipPath: null }), /--ma-zip/);
});
