// Vertical integration builder, graded on real CMS rows against the frozen WA key.
// Fixture rows: the enrollments behind every key owner plus WA nursing home 505296
// (the role-72-only trap), with their organization owner rows (TYPE - OWNER = O) as
// published in the pinned CMS files. No individuals' rows are kept.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createReadStream, readFileSync } from 'node:fs';
import { parseCsvRows } from '../scripts/loadCmsNationalBulk.mjs';
import { findKindFiles, findPinnedCmsFile } from '../scripts/build-vertical-integration.mjs';
import { buildVerticalIntegration, checkVerticalIntegrationKey } from '../src/stack/verticalIntegration.js';

const DIR = new URL('./fixtures/vertical-integration/', import.meta.url).pathname;
const KEY = JSON.parse(readFileSync(new URL('../docs/keys/wa-vertical-integration.key.json', import.meta.url), 'utf8'));
const meta = (d) => ({ dataset: d, dataset_version: 'fixture', source_url: 'https://data.cms.gov' });

function inputs(only) {
  const out = {};
  for (const [kind, f] of Object.entries(findKindFiles(DIR))) {
    if (only && !only.includes(kind)) continue;
    out[kind] = { enrollments: parseCsvRows(createReadStream(f.enrollments)), owners: parseCsvRows(createReadStream(f.owners)), enrollmentsMeta: meta(`${kind}_e`), ownersMeta: meta(`${kind}_o`) };
  }
  return out;
}

test('fixture run passes the frozen WA key (15 owners, hand-read cases, traps)', async () => {
  const r = await buildVerticalIntegration(inputs(), { state: 'WA' });
  const check = checkVerticalIntegrationKey(r, KEY);
  assert.deepEqual(check.failures, []);
  assert.equal(r.owner_count, 15);
});

test('role 72 only is not ownership or control (PeaceHealth on 505296)', async () => {
  const r = await buildVerticalIntegration(inputs(), { state: 'WA' });
  assert.equal(r.owners.some((o) => o.owner_associate_id === '5092624296'), false);
});

test('self-listed owner rows count and are labeled (Columbia County Hospital District)', async () => {
  const r = await buildVerticalIntegration(inputs(), { state: 'WA' });
  const o = r.owners.find((x) => x.owner_associate_id === '5597653758');
  assert.deepEqual(o.kinds, ['HOSPITAL', 'RHC', 'SNF']);
  assert.ok(o.links.every((l) => l.basis === 'self_listed'));
});

test('names never join: similar-name IDs stay two owners', async () => {
  const r = await buildVerticalIntegration(inputs(), { state: 'WA' });
  const ids = new Set(r.owners.map((o) => o.owner_associate_id));
  for (const id of ['2264847896', '5991709487', '0345316212', '9830254598']) assert.ok(ids.has(id), id);
});

test('nursing homes alone give no rows; a missing anchor or state is refused', async () => {
  const r = await buildVerticalIntegration(inputs(['SNF']), { state: 'WA' });
  assert.equal(r.owner_count, 0);
  await assert.rejects(buildVerticalIntegration(inputs(['HHA']), { state: 'WA' }), /anchor_missing/);
  await assert.rejects(buildVerticalIntegration(inputs(), {}), /state_required/);
});

test('another state gives none of the WA owners from these rows', async () => {
  const r = await buildVerticalIntegration(inputs(), { state: 'OR' });
  assert.equal(r.owner_count, 0);
});

test('pinned CMS file names match with a bare --cms-dir (".") as well as a full path', () => {
  const name = Object.keys(KEY.source_files)[0];
  const process_cwd = process.cwd();
  try {
    process.chdir(DIR);
    const bare = findKindFiles('.');
    const held = findPinnedCmsFile(bare, name);
    assert.equal(held, name);
  } finally { process.chdir(process_cwd); }
  assert.ok(findPinnedCmsFile(findKindFiles(DIR), name).endsWith(`/${name}`));
  assert.equal(findPinnedCmsFile({ SNF: { enrollments: `x/pre${name}`, owners: 'y.csv' } }, name), undefined);
});
