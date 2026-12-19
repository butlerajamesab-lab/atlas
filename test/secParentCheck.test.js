// SEC Exhibit 21 lists (Humana, PACS, Ensign; pinned files) against real CMS WA rows
// (organizations only), graded on the frozen key docs/keys/wa-wider-ownership-sec.key.json.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { exhibit21Lines, secParentCheck, NAME_TIE_LABEL } from '../src/stack/widerOwnership.js';
import { readEnrollmentsAndOwnerIds } from '../scripts/build-sec-parent-check.mjs';

const DIR = new URL('./fixtures/sec-parent/', import.meta.url).pathname;
const KEY = JSON.parse(readFileSync(new URL('../docs/keys/wa-wider-ownership-sec.key.json', import.meta.url), 'utf8'));
const file = (t) => readdirSync(DIR).find((f) => f.startsWith(`${t}-`) && f.endsWith('.htm'));
const filer = (t) => ({ ticker: t, lines: exhibit21Lines(readFileSync(DIR + file(t), 'utf8')), cms_parent_ids: KEY.expected_wa[t].cms_parent_ids });

test('fixture SEC files are the pinned ones', () => {
  for (const t of ['HUM', 'PACS', 'ENSG']) {
    assert.equal(createHash('sha256').update(readFileSync(DIR + file(t))).digest('hex'), KEY.source_files[file(t)].sha256, t);
  }
});

test('key cases: Ensign 17 by SEC name, 16 with CMS parent; 505290 is the SEC-only discrepancy', async () => {
  const { enrollments, ownerIds } = await readEnrollmentsAndOwnerIds(DIR);
  const [r] = secParentCheck([filer('ENSG')], enrollments, ownerIds, { state: 'WA' });
  assert.deepEqual(r.sec_name_ccns, KEY.expected_wa.ENSG.sec_name_ccns);
  assert.deepEqual(r.ccns_with_cms_parent, KEY.expected_wa.ENSG.ccns_with_cms_parent_3476460494);
  assert.deepEqual(r.sec_only, ['505290']);
  assert.equal(r.label, NAME_TIE_LABEL);
});

test('a second CMS ID for the same parent is not merged (4486017332 is not 3476460494)', async () => {
  const { enrollments, ownerIds } = await readEnrollmentsAndOwnerIds(DIR);
  const marmot = enrollments.find((e) => e.ccn === '505290');
  const ids = ownerIds.get(`SNF|${marmot.enrollment_id}`);
  assert.ok(ids.has('4486017332'));
  assert.ok(!ids.has('3476460494'));
});

test('PACS 11 both ways; Humana 7 HHA by name, plus 2 hospices CMS-only', async () => {
  const { enrollments, ownerIds } = await readEnrollmentsAndOwnerIds(DIR);
  const [p, h] = secParentCheck([filer('PACS'), filer('HUM')], enrollments, ownerIds, { state: 'WA' });
  assert.deepEqual(p.sec_name_ccns, KEY.expected_wa.PACS.sec_name_ccns);
  assert.deepEqual(p.sec_only, []); assert.deepEqual(p.cms_only, []);
  assert.deepEqual(h.sec_name_ccns, KEY.expected_wa.HUM.sec_name_ccns);
  assert.deepEqual(h.cms_only, ['501534', '501541']);
});
