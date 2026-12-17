// Company stack SQL writer, on the real Washington CMS fixtures
// (test/fixtures/company-stack/README.md lists sources and hashes).
// The fixture holds only the owner rows of WA enrollments. The full-file
// run also reaches rows filed under the same organizations' other-state
// enrollments (same CMS associate ID), so it holds more links (8,367 on
// the 2026-11-12 files); the fixture scope is the WA-enrollment part of it.
import assert from 'node:assert/strict';
import test from 'node:test';
import { createReadStream } from 'node:fs';
import { parseCsvRows } from '../scripts/loadCmsNationalBulk.mjs';
import { canonicalLinkSet, linkSetHash } from '../src/stack/companyStack.js';
import { linksFromCmsFile } from '../src/stack/cmsOwnershipSource.js';
import { scopeLinks, buildSql, sqlText, NATIONAL } from '../scripts/write-company-stack-sql.mjs';

const fixture = (name) => new URL(`./fixtures/company-stack/${name}`, import.meta.url);
const META = {
  enrollments: { dataset: 'cms_snf_enrollments', dataset_version: '2026-11-12', source_url: 'https://data.cms.gov/sites/default/files/2026-11/f7ae8d2f-bd31-4729-b735-f47190393f15/SNF_Enrollments_2026.11.12.csv', file_sha256: '21f6b282b07017f2596d9c3cb84dac3eaa100bd2ec637e0d7f03510e0f0acf89' },
  owners: { dataset: 'cms_snf_all_owners', dataset_version: '2026-11-12', source_url: 'https://data.cms.gov/sites/default/files/2026-11/474b2361-b502-4ef9-8817-fff94d642bb3/SNF_All_Owners_2026.11.12.csv', file_sha256: '538b02368085b57139619c643ef5bad19c1c855cc6643e4a7eb2e6f098f46657' },
};
const FIXTURE_WA = { links: 6485, by_type: { affiliated_with: 139, disclosed_party: 4530, enrollment_organization: 190, facility_enrollment: 190, listed_at_address: 1436 } };

async function scoped() {
  const enroll = await linksFromCmsFile('enrollments', parseCsvRows(createReadStream(fixture('cms/wa_snf_enrollments_2026-11-12.csv'))), META.enrollments);
  const owners = await linksFromCmsFile('owners', parseCsvRows(createReadStream(fixture('cms/wa_snf_all_owners_2026-11-12.csv'))), META.owners);
  return scopeLinks(canonicalLinkSet([...enroll.links, ...owners.links]), 'WA');
}

test('WA scope walks every WA facility upstream and keeps address links only from in-scope rows', async () => {
  const { facilities, links } = await scoped();
  assert.equal(facilities.length, 190);
  assert.equal(links.length, FIXTURE_WA.links);
  const byType = {};
  for (const l of links) byType[l.link_type] = (byType[l.link_type] || 0) + 1;
  assert.deepEqual(Object.fromEntries(Object.entries(byType).sort()), FIXTURE_WA.by_type);
  const rows = new Set(links.filter((l) => l.link_type === 'disclosed_party').map((l) => l.source.record_key));
  for (const l of links.filter((x) => x.link_type === 'listed_at_address')) assert.ok(rows.has(l.source.record_key));
  const again = await scoped();
  assert.equal(linkSetHash(again.links), linkSetHash(links));
});

test('SQL parts carry every link once, quote safely, and the undo names only this run', async () => {
  const { links } = await scoped();
  const run = { run_hash: 'a'.repeat(64), engine_id: 'atlas.company_stack', engine_version: '1.0.0', link_set_hash: linkSetHash(links), link_count: links.length, inputs: {}, holds_by_reason: {} };
  const sql = buildSql({ run, links });
  const all = sql.parts.join('\n');
  for (const link of links) assert.equal(all.split(`('${link.link_hash}', `).length - 1, 1);
  for (const part of sql.parts) {
    assert.ok(part.length < 2_000_000);
    assert.match(part, /^-- Atlas company stack write/);
    assert.match(part, /on conflict \(link_hash\) do nothing;\ncommit;\n$/);
  }
  assert.equal(sqlText("O'Neil"), "'O''Neil'");
  assert.match(sql.rollback, new RegExp(`first_run_hash = '${run.run_hash}'`));
  assert.doesNotMatch(sql.rollback, /truncate|drop /i);
  for (const link of links) assert.ok(sql.verify.includes(`('${link.link_hash}')`));
  assert.doesNotMatch(sql.verify, /where first_run_hash = [^)]*\) as links_present/);
});

test('ALL scope walks every facility in the file and contains the state scope', async () => {
  const enroll = await linksFromCmsFile('enrollments', parseCsvRows(createReadStream(fixture('cms/wa_snf_enrollments_2026-11-12.csv'))), META.enrollments);
  const owners = await linksFromCmsFile('owners', parseCsvRows(createReadStream(fixture('cms/wa_snf_all_owners_2026-11-12.csv'))), META.owners);
  const all = canonicalLinkSet([...enroll.links, ...owners.links]);
  const national = scopeLinks(all, NATIONAL);
  const wa = scopeLinks(all, 'WA');
  const facilityCount = new Set(all.filter((l) => l.link_type === 'facility_enrollment').map((l) => l.from)).size;
  assert.equal(national.facilities.length, facilityCount);
  const hashes = new Set(national.links.map((l) => l.link_hash));
  for (const l of wa.links) assert.ok(hashes.has(l.link_hash));
});
