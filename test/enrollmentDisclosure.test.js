// Enrollment disclosure records, on the real Washington CMS fixtures
// (test/fixtures/company-stack/README.md lists sources and hashes).
// Expected counts come from a separate Python pass over the same fixture
// files (190 WA enrollments: 166 list an outside party in an ownership role,
// 9 list only the organization itself, 15 list no one in an ownership role;
// 71 rows name the organization as its own party), not from this code.
import assert from 'node:assert/strict';
import test from 'node:test';
import { createReadStream } from 'node:fs';
import { parseCsvRows } from '../scripts/loadCmsNationalBulk.mjs';
import { enrollmentDisclosures, disclosureCounts, DISCLOSURES } from '../src/stack/enrollmentDisclosure.js';
import { linksFromCmsFile } from '../src/stack/cmsOwnershipSource.js';
import { canonicalLinkSet, linkSetHash } from '../src/stack/companyStack.js';
import { buildSql, scopeLinks } from '../scripts/write-company-stack-sql.mjs';

const fixture = (name) => new URL(`./fixtures/company-stack/cms/${name}`, import.meta.url);
const META = {
  enrollmentMeta: { dataset: 'cms_snf_enrollments', dataset_version: '2026-11-12', source_url: 'https://data.cms.gov/sites/default/files/2026-11/f7ae8d2f-bd31-4729-b735-f47190393f15/SNF_Enrollments_2026.11.12.csv', file_sha256: '21f6b282b07017f2596d9c3cb84dac3eaa100bd2ec637e0d7f03510e0f0acf89' },
  ownerMeta: { dataset: 'cms_snf_all_owners', dataset_version: '2026-11-12', source_url: 'https://data.cms.gov/sites/default/files/2026-11/474b2361-b502-4ef9-8817-fff94d642bb3/SNF_All_Owners_2026.11.12.csv', file_sha256: '538b02368085b57139619c643ef5bad19c1c855cc6643e4a7eb2e6f098f46657' },
};
const read = (opts = {}) => enrollmentDisclosures(
  parseCsvRows(createReadStream(fixture('wa_snf_enrollments_2026-11-12.csv'))),
  parseCsvRows(createReadStream(fixture('wa_snf_all_owners_2026-11-12.csv'))),
  { ...META, ...opts },
);

test('every enrollment gets one record with an explicit disclosure; counts match the separate count', async () => {
  const { records, owner_rows_for_unknown_enrollments: unknown } = await read();
  assert.equal(records.length, 190);
  assert.equal(new Set(records.map((r) => r.enrollment_id)).size, 190);
  assert.deepEqual(disclosureCounts(records), { outside_party_in_ownership_role: 166, only_itself_in_ownership_role: 9, no_one_in_ownership_role: 15 });
  assert.equal(records.reduce((n, r) => n + r.rows_listing_itself.length, 0), 71);
  assert.equal(unknown, 0);
  for (const r of records) {
    assert.ok(DISCLOSURES.includes(r.disclosure));
    assert.equal(r.disclosure === 'no_one_in_ownership_role', r.ownership_role_rows === 0);
  }
});

test('a held "lists itself" row is kept as filed, with its reason', async () => {
  const { records } = await read();
  const self = records.filter((r) => r.disclosure === 'only_itself_in_ownership_role');
  for (const r of self) {
    const owning = r.rows_listing_itself.filter((x) => x.role_in_ownership_group);
    assert.ok(owning.length > 0, r.enrollment_id);
    for (const row of r.rows_listing_itself) {
      assert.equal(row.held_from_links_because, 'owner_row_names_organization_as_its_own_party');
      assert.match(row.record_key, new RegExp(`^owner:${r.enrollment_id}:${r.organization_associate_id}:`));
    }
  }
});

test('records are deterministic, scoped by enrollment ID, and free of scores', async () => {
  const a = await read();
  const b = await read();
  assert.deepEqual(a.records.map((r) => r.record_hash), b.records.map((r) => r.record_hash));
  const two = a.records.slice(0, 2).map((r) => r.enrollment_id);
  const scoped = await read({ enrollmentIds: two });
  assert.deepEqual(scoped.records.map((r) => r.enrollment_id), two);
  assert.deepEqual(scoped.records.map((r) => r.record_hash), a.records.slice(0, 2).map((r) => r.record_hash));
  const none = await read({ enrollmentIds: [] });
  assert.equal(none.records.length, 0);
  assert.equal(none.organization_owner_rows_without_address_link, 0);
  assert.ok(a.organization_owner_rows_without_address_link >= 0);
  for (const r of a.records) assert.doesNotMatch(JSON.stringify(r), /"(score|confidence|severity|rank)"/);
});

test('SQL writes every disclosure once after the links, verifies them, and the undo removes them first', async () => {
  const enroll = await linksFromCmsFile('enrollments', parseCsvRows(createReadStream(fixture('wa_snf_enrollments_2026-11-12.csv'))), META.enrollmentMeta);
  const owners = await linksFromCmsFile('owners', parseCsvRows(createReadStream(fixture('wa_snf_all_owners_2026-11-12.csv'))), META.ownerMeta);
  const { links } = scopeLinks(canonicalLinkSet([...enroll.links, ...owners.links]), 'WA');
  const { records } = await read();
  const run = { run_hash: 'b'.repeat(64), engine_id: 'atlas.company_stack', engine_version: '1.0.0', link_set_hash: linkSetHash(links), link_count: links.length, inputs: {}, holds_by_reason: {} };
  const sql = buildSql({ run, links, disclosures: records });
  const all = sql.parts.join('\n');
  for (const r of records) assert.equal(all.split(`('${r.record_hash}', `).length - 1, 1);
  const firstDisclosurePart = sql.parts.findIndex((p) => p.includes('company_stack_enrollment_disclosure ('));
  assert.ok(firstDisclosurePart > 0);
  assert.ok(sql.parts.slice(0, firstDisclosurePart).every((p) => !p.includes('company_stack_enrollment_disclosure (')));
  for (const part of sql.parts) assert.ok(part.length < 2_000_000);
  assert.match(sql.verify, new RegExp(`disclosures_present ${records.length}, disclosures_missing 0`));
  for (const r of records) assert.ok(sql.verify.includes(`('${r.record_hash}')`));
  assert.ok(sql.rollback.indexOf('delete from atlas.company_stack_enrollment_disclosure') < sql.rollback.indexOf('delete from atlas.company_stack_link'));
  assert.match(sql.rollback, /enable trigger company_stack_enrollment_disclosure_immutable/);
  const noDisclosures = buildSql({ run, links });
  assert.doesNotMatch(noDisclosures.verify + noDisclosures.rollback + noDisclosures.parts.join(''), /enrollment_disclosure/);
});

test('disclosure-only SQL for a stored run adds records without touching the run or its links', async () => {
  const { disclosureOnlySql, scopedEnrollmentIds } = await import('../scripts/write-enrollment-disclosure-sql.mjs');
  const { records } = await read();
  const runHash = 'c'.repeat(64);
  const sql = disclosureOnlySql(runHash, records);
  const all = sql.parts.join('\n');
  for (const r of records) assert.equal(all.split(`('${r.record_hash}', '${runHash}', `).length - 1, 1);
  assert.doesNotMatch(all + sql.rollback, /company_stack_link\b|insert into atlas\.company_stack_run|delete from atlas\.company_stack_run/);
  assert.match(all, /run c{64} is not stored/);
  assert.match(sql.verify, new RegExp(`disclosures_present ${records.length}, disclosures_missing 0`));
  assert.match(sql.rollback, /delete from atlas\.company_stack_enrollment_disclosure where first_run_hash = 'c{64}'\n  and record_hash in \(/);
  const ids = scopedEnrollmentIds([
    JSON.stringify({ link_type: 'facility_enrollment', to: 'cms_enrollment:O2' }),
    JSON.stringify({ link_type: 'disclosed_party', to: 'cms_associate:1' }),
    JSON.stringify({ link_type: 'facility_enrollment', to: 'cms_enrollment:O1' }), ''].join('\n'));
  assert.deepEqual(ids, ['O1', 'O2']);
});

test('disclosure-only writer refuses a link export that is not the stored run\'s link set', async () => {
  const { assertLinksAreStoredRun } = await import('../scripts/write-enrollment-disclosure-sql.mjs');
  const { linkSetHash } = await import('../src/stack/companyStack.js');
  const links = [{ link_hash: 'b'.repeat(64) }, { link_hash: 'a'.repeat(64) }];
  const text = links.map((l) => JSON.stringify(l)).join('\n') + '\n';
  const stored = { link_count: 2, link_set_hash: linkSetHash(links) };
  assert.doesNotThrow(() => assertLinksAreStoredRun(text, stored));
  const oneLink = JSON.stringify(links[0]) + '\n';
  assert.throws(() => assertLinksAreStoredRun(oneLink, stored), /links_are_not_the_run_link_set: 1 links/);
  assert.throws(() => assertLinksAreStoredRun(text, { ...stored, link_set_hash: 'f'.repeat(64) }), /links_are_not_the_run_link_set/);
});
