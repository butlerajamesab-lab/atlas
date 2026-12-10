// Company stack tests on real public records only.
// Fixtures (test/fixtures/company-stack/README.md lists sources and hashes):
//   CMS SNF Enrollments 2026-11-12 and SNF All Owners 2026-11-12, the
//   Washington enrollments and every owner row of those enrollments;
//   GLEIF Level 2 records fetched 2026-12-10.
import assert from 'node:assert/strict';
import test from 'node:test';
import { createReadStream, readFileSync } from 'node:fs';
import { parseCsvRows } from '../scripts/loadCmsNationalBulk.mjs';
import {
  makeLink, nodeId, canonicalLinkSet, linkSetHash, buildStackIndex, stackFrom, upstreamStep,
} from '../src/stack/companyStack.js';
import {
  linksFromCmsFile, controllingLinkFilter, cmsRoleGroup, normalizeListedAddress,
} from '../src/stack/cmsOwnershipSource.js';
import { linksFromGleifDocument } from '../src/stack/gleifSource.js';

const fixture = (name) => new URL(`./fixtures/company-stack/${name}`, import.meta.url);
const META = {
  enrollments: { dataset: 'cms_snf_enrollments', dataset_version: '2026-11-12', source_url: 'https://data.cms.gov/sites/default/files/2026-11/f7ae8d2f-bd31-4729-b735-f47190393f15/SNF_Enrollments_2026.11.12.csv' },
  owners: { dataset: 'cms_snf_all_owners', dataset_version: '2026-11-12', source_url: 'https://data.cms.gov/sites/default/files/2026-11/474b2361-b502-4ef9-8817-fff94d642bb3/SNF_All_Owners_2026.11.12.csv' },
};

async function loadWashington() {
  const enroll = await linksFromCmsFile('enrollments', parseCsvRows(createReadStream(fixture('cms/wa_snf_enrollments_2026-11-12.csv'))), META.enrollments);
  const owners = await linksFromCmsFile('owners', parseCsvRows(createReadStream(fixture('cms/wa_snf_all_owners_2026-11-12.csv'))), META.owners);
  return { enroll, owners, links: canonicalLinkSet([...enroll.links, ...owners.links]) };
}

const loaded = loadWashington();

test('every Washington enrollment row becomes declared links with its source', async () => {
  const { enroll } = await loaded;
  assert.equal(enroll.row_count, 190);
  assert.equal(enroll.holds.length, 0);
  const byType = (t) => enroll.links.filter((l) => l.link_type === t).length;
  assert.equal(byType('facility_enrollment'), 190);
  assert.equal(byType('enrollment_organization'), 190);
  assert.equal(byType('affiliated_with'), 139);
  for (const link of enroll.links) {
    assert.equal(link.basis, 'declared');
    assert.equal(link.source.source_url, META.enrollments.source_url);
    assert.match(link.link_hash, /^[a-f0-9]{64}$/);
  }
});

test('owner rows keep the CMS role code and text verbatim; self-listings are held, not dropped silently', async () => {
  const { owners } = await loaded;
  assert.equal(owners.row_count, 4601);
  assert.equal(owners.holds.length, 71);
  assert.ok(owners.holds.every((h) => h.reason === 'owner_row_names_organization_as_its_own_party'));
  const disclosed = owners.links.filter((l) => l.link_type === 'disclosed_party');
  assert.equal(disclosed.length, 4601 - 71);
  for (const link of disclosed) {
    assert.ok(link.attributes.role_code);
    assert.ok(link.attributes.role_text);
    assert.equal(link.attributes.role_group, cmsRoleGroup(link.attributes.role_code));
  }
});

test('Welltower OP LLC is reached upstream from its Washington facility only through the declared CMS role', async () => {
  const { links } = await loaded;
  const index = buildStackIndex(links);
  const enrollment = nodeId('cms_enrollment', 'O20090323000254');
  const facilityLink = links.find((l) => l.link_type === 'facility_enrollment' && l.to === enrollment);
  assert.ok(facilityLink, 'the enrollment names a CCN');
  const reached = stackFrom(index, facilityLink.from, { linkFilter: upstreamStep(controllingLinkFilter) });
  const welltower = reached.find((r) => r.node === 'cms_associate:7517340771');
  assert.ok(welltower, 'WELLTOWER OP LLC is an upstream controller');
  const last = welltower.path.at(-1);
  assert.equal(last.link_type, 'disclosed_party');
  const link = links.find((l) => l.link_hash === last.link_hash);
  assert.equal(link.attributes.role_code, '35');
  assert.equal(link.attributes.role_text, '5% OR GREATER INDIRECT OWNERSHIP INTEREST');
});

test('the upstream walk never comes back down to sibling facilities', async () => {
  const { links } = await loaded;
  const index = buildStackIndex(links);
  const facilities = links.filter((l) => l.link_type === 'facility_enrollment').map((l) => l.from);
  for (const facility of facilities.slice(0, 40)) {
    const reached = stackFrom(index, facility, { linkFilter: upstreamStep(controllingLinkFilter) });
    const otherFacilities = reached.filter((r) => r.node.startsWith('cms_provider:') && r.node !== facility);
    assert.deepEqual(otherFacilities, []);
  }
});

test('additional disclosable parties and creditors are kept but not walked as controllers', async () => {
  const { links } = await loaded;
  const index = buildStackIndex(links);
  const disclosed = links.filter((l) => l.link_type === 'disclosed_party');
  const rolesOf = (party) => new Set(disclosed.filter((l) => l.from === party).map((l) => l.attributes.role_code));
  const adp = disclosed.find((l) => l.attributes.role_code === '72' && [...rolesOf(l.from)].every((c) => c === '72'));
  assert.ok(adp, 'Washington data contains a party listed only as an ADP');
  const facility = links.find((l) => l.link_type === 'facility_enrollment' && l.to === nodeId('cms_enrollment', adp.attributes.enrollment_id)).from;
  const controlling = stackFrom(index, facility, { linkFilter: upstreamStep(controllingLinkFilter) }).map((r) => r.node);
  const everyone = stackFrom(index, facility, { linkFilter: upstreamStep() }).map((r) => r.node);
  assert.ok(everyone.includes(adp.from));
  assert.ok(!controlling.includes(adp.from));
});

test('shared addresses are shared detail: never walked unless asked', async () => {
  const { links } = await loaded;
  const index = buildStackIndex(links);
  const addressLink = links.find((l) => l.link_type === 'listed_at_address');
  assert.equal(addressLink.basis, 'shared_detail');
  const without = stackFrom(index, addressLink.from).map((r) => r.node);
  assert.ok(!without.includes(addressLink.to));
  const withShared = stackFrom(index, addressLink.from, { includeSharedDetail: true }).map((r) => r.node);
  assert.ok(withShared.includes(addressLink.to));
});

test('same input gives the same link set hash, whatever the order', async () => {
  const { links } = await loaded;
  assert.equal(linkSetHash(links), linkSetHash([...links].reverse()));
});

test('address normalization is the declared rule and refuses incomplete addresses', () => {
  assert.equal(
    normalizeListedAddress({ line1: '7080 S.W. Fir Loop', line2: 'Ste #100', city: 'Portland', state: 'or', zip: '97223-1234' }),
    '7080 S W FIR LOOP|STE 100|PORTLAND|OR|97223',
  );
  assert.equal(normalizeListedAddress({ line1: '', city: 'Portland', state: 'OR', zip: '97223' }), null);
  assert.equal(normalizeListedAddress({ line1: '1 Main', city: 'Portland', state: 'OR', zip: '972' }), null);
});

test('GLEIF parent records become declared LEI links; reporting exceptions stay facts', () => {
  const direct = JSON.parse(readFileSync(fixture('gleif/T6IZ0MBEG5ACZDTR7D06_direct-parent-relationship.json'), 'utf8'));
  const out = linksFromGleifDocument(direct, { source_url: 'https://api.gleif.org/api/v1/lei-records/T6IZ0MBEG5ACZDTR7D06/direct-parent-relationship' });
  assert.equal(out.links.length, 1);
  assert.equal(out.links[0].from, 'lei:T6IZ0MBEG5ACZDTR7D06');
  assert.equal(out.links[0].to, 'lei:254900F33BIAR82QTA19');
  assert.equal(out.links[0].link_type, 'consolidated_by_direct');
  assert.equal(out.links[0].attributes.corroboration_level, 'FULLY_CORROBORATED');
  const exception = JSON.parse(readFileSync(fixture('gleif/549300OJ7ENK42CZ8E73_direct-parent-reporting-exception.json'), 'utf8'));
  const ex = linksFromGleifDocument(exception, { source_url: 'https://api.gleif.org/api/v1/lei-records/549300OJ7ENK42CZ8E73/direct-parent-reporting-exception' });
  assert.equal(ex.links.length, 0);
  assert.equal(ex.facts[0].reason, 'NO_KNOWN_PERSON');
});

test('CMS and GLEIF nodes never join by name: the LEI is not reachable from a CMS facility', async () => {
  const { links } = await loaded;
  const gleif = linksFromGleifDocument(
    JSON.parse(readFileSync(fixture('gleif/T6IZ0MBEG5ACZDTR7D06_direct-parent-relationship.json'), 'utf8')),
    { source_url: 'https://api.gleif.org/api/v1' },
  );
  const index = buildStackIndex([...links, ...gleif.links]);
  const facility = links.find((l) => l.link_type === 'facility_enrollment' && l.to === nodeId('cms_enrollment', 'O20090323000254')).from;
  const reached = stackFrom(index, facility, { linkFilter: upstreamStep() }).map((r) => r.node);
  assert.ok(!reached.some((n) => n.startsWith('lei:')));
});

test('a link without a full source is refused', () => {
  assert.throws(() => makeLink({ from: 'cms_provider:505004', to: 'cms_enrollment:X', link_type: 'facility_enrollment', source: { dataset: 'x', dataset_version: 'y', source_url: 'z' } }), /missing_source_record_key/);
  assert.throws(() => makeLink({ from: 'cms_provider:1', to: 'cms_provider:1', link_type: 'facility_enrollment', source: {} }), /self_link/);
  assert.throws(() => nodeId('name', 'WELLTOWER'), /unknown_scheme/);
});
