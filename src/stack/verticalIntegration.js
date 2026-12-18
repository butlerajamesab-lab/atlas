// Vertical integration: organizations CMS lists, by the same PECOS owner
// associate ID, as owning or controlling providers of more than one kind
// (nursing home, hospital, home health agency, hospice, FQHC, rural health
// clinic) in one state.
//
// Built on the company stack readers (cmsOwnershipSource.js): each kind's
// enrollment and owner files go through linksFromCmsFile unchanged, and the
// ownership/control walk is the stack's own controllingLinkFilter. Nothing
// here joins on names. Individuals (TYPE - OWNER other than O) are counted
// as held, never listed.
//
// What a row says: the CMS owner files list this organization in an
// ownership or control role on these enrollments. It is not a finding of
// shared control beyond the listed role, nor of money moving between them.

import { linksFromCmsFile, controllingLinkFilter, cmsRoleGroup } from './cmsOwnershipSource.js';

export const VI_PROVIDER_KINDS = Object.freeze(['SNF', 'HOSPITAL', 'HHA', 'HOSPICE', 'FQHC', 'RHC']);
export const VI_DEFINITION_VERSION = '1.0.0';

const stripPrefix = (node) => String(node).replace(/^cms_associate:/, '');

// inputs: { [kind]: { enrollments: rows, owners: rows, enrollmentsMeta, ownersMeta } }
// rows are what linksFromCmsFile takes (iterables of string arrays, header first).
export async function buildVerticalIntegration(inputs, { state, anchorKind = 'SNF' } = {}) {
  if (!state) throw new Error('vertical_integration_state_required');
  const unknown = Object.keys(inputs).filter((kind) => !VI_PROVIDER_KINDS.includes(kind));
  if (unknown.length) throw new Error(`vertical_integration_unknown_kind: ${unknown.join(', ')}`);
  if (!inputs[anchorKind]) throw new Error(`vertical_integration_anchor_missing: ${anchorKind}`);

  const enrollment = new Map(); // `${kind}|${enrollment id}` -> { state, ccn, organization }
  const held = { individual_owner_rows: 0, outside_role_groups: 0, enrollment_not_found: 0, stack_holds: 0 };
  let selfListed = 0;
  const rowCounts = {};
  const byOwner = new Map();

  for (const kind of VI_PROVIDER_KINDS) {
    const input = inputs[kind];
    if (!input) continue;
    const enroll = await linksFromCmsFile('enrollments', input.enrollments, input.enrollmentsMeta || {});
    const owners = await linksFromCmsFile('owners', input.owners, input.ownersMeta || {});
    rowCounts[kind] = { enrollments: enroll.row_count, owners: owners.row_count };
    // The stack sets aside an owner row that names the enrolled organization as its
    // own owner (a graph self-loop). For vertical integration that row still says
    // CMS lists this organization in an ownership/control role on this enrollment
    // (e.g. a public hospital district enrolled as its own nursing home and
    // hospital), so it is counted here and labeled basis = self_listed.
    const selfRows = owners.holds.filter((h) => h.reason === 'owner_row_names_organization_as_its_own_party');
    held.stack_holds += enroll.holds.length + owners.holds.length - selfRows.length;
    for (const link of enroll.links) {
      if (link.link_type !== 'facility_enrollment') continue;
      const id = String(link.to).replace(/^cms_enrollment:/, '');
      enrollment.set(`${kind}|${id}`, {
        state: link.attributes.enrollment_state,
        ccn: String(link.from).replace(/^cms_provider:/, ''),
        organization: link.attributes.facility_name,
      });
    }
    const listings = owners.links.filter((l) => l.link_type === 'disclosed_party').map((l) => ({ ...l.attributes, owner: stripPrefix(l.from), basis: 'owner_row', source: l.source, link: l }));
    for (const h of selfRows) {
      listings.push({ enrollment_id: h.record.enrollment, owner: h.record.owner, role_code: h.record.role_code, role_text: null, role_group: cmsRoleGroup(h.record.role_code), owner_type: 'O', owner_name: null, percentage_ownership: null, basis: 'self_listed', source: { record_key: `owner:${h.record.enrollment}:${h.record.owner}:${h.record.role_code}`, ...(input.ownersMeta || {}) } });
    }
    for (const a of listings) {
      if (a.owner_type !== 'O') { held.individual_owner_rows += 1; continue; }
      if (!controllingLinkFilter({ link_type: 'disclosed_party', attributes: { role_group: a.role_group } })) { held.outside_role_groups += 1; continue; }
      const enr = enrollment.get(`${kind}|${a.enrollment_id}`);
      if (!enr) { held.enrollment_not_found += 1; continue; }
      if (enr.state !== state) continue;
      const owner = a.owner;
      if (a.basis === 'self_listed') selfListed += 1;
      if (!byOwner.has(owner)) byOwner.set(owner, { names: new Set(), links: [] });
      const entry = byOwner.get(owner);
      entry.names.add(a.owner_name || enr.organization);
      entry.links.push({
        kind,
        enrollment_id: a.enrollment_id,
        ccn: enr.ccn,
        enrolled_organization: enr.organization,
        role_code: a.role_code,
        role_text: a.role_text,
        role_group: a.role_group,
        percentage_ownership: a.percentage_ownership,
        basis: a.basis,
        source: a.source,
      });
    }
  }

  const owners = [];
  for (const [owner, entry] of byOwner) {
    const kinds = [...new Set(entry.links.map((l) => l.kind))].sort();
    if (!kinds.includes(anchorKind) || kinds.length < 2) continue;
    const links = entry.links
      .sort((x, y) => x.kind.localeCompare(y.kind) || x.ccn.localeCompare(y.ccn) || x.role_code.localeCompare(y.role_code));
    owners.push({
      owner_associate_id: owner,
      owner_names_as_published: [...entry.names].sort(),
      kinds,
      anchor_ccns: [...new Set(links.filter((l) => l.kind === anchorKind).map((l) => l.ccn))].sort(),
      link_count: links.length,
      links,
    });
  }
  owners.sort((x, y) => y.kinds.length - x.kinds.length || x.owner_associate_id.localeCompare(y.owner_associate_id));
  return {
    definition_version: VI_DEFINITION_VERSION,
    state,
    anchor_kind: anchorKind,
    kinds_read: Object.keys(rowCounts),
    row_counts: rowCounts,
    held,
    self_listed_rows_counted_in_state: selfListed,
    owner_count: owners.length,
    owners,
    statement_limits: 'Listed ownership/control roles as CMS published them, joined by owner associate ID only. Not a finding of wrongdoing, shared control beyond the listed role, or money flow.',
  };
}

// Grades a result against a frozen key (docs/keys/wa-vertical-integration.key.json).
export function checkVerticalIntegrationKey(result, key) {
  const failures = [];
  const got = new Map(result.owners.map((o) => [o.owner_associate_id, o]));
  if (result.owner_count !== key.expected.owner_count) failures.push(`owner_count ${result.owner_count} != ${key.expected.owner_count}`);
  for (const want of key.expected.owners) {
    const o = got.get(want.owner_associate_id);
    if (!o) { failures.push(`missing ${want.owner_associate_id}`); continue; }
    if (o.kinds.join('+') !== want.kinds.join('+')) failures.push(`${want.owner_associate_id} kinds ${o.kinds.join('+')} != ${want.kinds.join('+')}`);
    if (o.anchor_ccns.join(',') !== want.wa_snf_ccns.join(',')) failures.push(`${want.owner_associate_id} snf ccns ${o.anchor_ccns} != ${want.wa_snf_ccns}`);
    if (o.link_count !== want.wa_links) failures.push(`${want.owner_associate_id} links ${o.link_count} != ${want.wa_links}`);
  }
  for (const c of key.cases_read_by_hand) {
    const o = got.get(c.owner_associate_id);
    if (!o) { failures.push(`case missing ${c.owner_associate_id}`); continue; }
    const have = new Set(o.links.map((l) => `${l.kind}|${l.enrollment_id}|${l.ccn}|${l.role_code}`));
    for (const l of c.links) if (!have.has(`${l.kind}|${l.enrollment_id}|${l.ccn}|${l.role_code}`)) failures.push(`case ${c.owner_associate_id} lacks ${l.kind} ${l.ccn}`);
  }
  for (const trap of key.must_not_appear) {
    if (trap.owner_associate_id && got.has(trap.owner_associate_id)) failures.push(`trap ${trap.owner_associate_id} appeared`);
    if (trap.pair && !trap.pair.every((id) => got.has(id))) failures.push(`trap pair ${trap.pair.join('/')} not kept as two owners`);
  }
  return { pass: failures.length === 0, failures };
}
