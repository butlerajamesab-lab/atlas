// CMS ownership filings -> company stack links.
//
// Sources (data.cms.gov, monthly):
//   Skilled Nursing Facility Enrollments  (one row per enrollment; carries CCN)
//   Skilled Nursing Facility All Owners   (one row per disclosed party per enrollment)
//
// What each row declares, and the link it becomes:
//   enrollment row: CCN -> enrollment ID            facility_enrollment
//                   enrollment ID -> associate ID   enrollment_organization
//                   associate ID -> affiliation ID  affiliated_with (only when CMS lists one)
//   owners row:     owner associate ID -> organization associate ID
//                                                    disclosed_party, with the
//                   CMS role code, role text, association date, percentage,
//                   owner type and every CMS type flag kept verbatim.
//
// Shared detail (never identity): an ORGANIZATION owner's listed
// address becomes a listed_address node. Two owners at one address
// then share a detail; the stack walk ignores it unless asked.
// Individuals' home addresses are not turned into nodes.
//
// The role grouping below is Atlas's grouping of CMS role codes, not a
// CMS category. The code and text CMS published stay on every link,
// so the grouping can be checked or changed without losing anything.

import { makeLink, nodeId } from './companyStack.js';

export const CMS_ROLE_GROUPS = Object.freeze({
  ownership: ['34', '35', '38', '39', '85', '86'],
  control: ['25', '40', '41', '42', '43', '63', '71'],
  creditor: ['36', '37'],
  additional_disclosable_party: ['72'],
  other: ['44'],
});

const ROLE_GROUP_BY_CODE = new Map(
  Object.entries(CMS_ROLE_GROUPS).flatMap(([group, codes]) => codes.map((code) => [code, group])),
);

export function cmsRoleGroup(code) {
  return ROLE_GROUP_BY_CODE.get(String(code).trim()) || 'unlisted_role_code';
}

// Default walk for "who owns or controls this": declared structural
// links plus disclosed parties whose CMS role is ownership or control.
// Creditors, additional disclosable parties (e.g. accounting firms) and
// "other" are kept as links but are not walked by default.
export function controllingLinkFilter(link) {
  if (link.link_type !== 'disclosed_party') return true;
  const group = link.attributes?.role_group;
  return group === 'ownership' || group === 'control';
}

const OWNER_FLAG_HEADERS = [
  'CREATED FOR ACQUISITION', 'CORPORATION', 'LLC', 'MEDICAL PROVIDER SUPPLIER',
  'MANAGEMENT SERVICES COMPANY', 'MEDICAL STAFFING COMPANY', 'HOLDING COMPANY',
  'INVESTMENT FIRM', 'FINANCIAL INSTITUTION', 'CONSULTING FIRM', 'FOR PROFIT',
  'NON PROFIT', 'PRIVATE EQUITY COMPANY', 'REIT', 'CHAIN HOME OFFICE',
  'TRUST OR TRUSTEE', 'OTHER TYPE', 'OTHER TYPE TEXT', 'PARENT COMPANY',
  'OWNED BY ANOTHER ORG OR IND',
];

// AFFILIATION ENTITY ID / NAME are read when present (SNF files carry them) and are not
// required: CMS's hospital enrollment file has no affiliation columns. An affiliated_with
// link is made only when CMS lists an affiliation, so a file without the columns makes none.
const ENROLLMENT_REQUIRED = ['ENROLLMENT ID', 'CCN', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'ENROLLMENT STATE'];
const OWNER_REQUIRED = ['ENROLLMENT ID', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'ASSOCIATE ID - OWNER', 'TYPE - OWNER', 'ROLE CODE - OWNER', 'ROLE TEXT - OWNER', 'ASSOCIATION DATE - OWNER', 'PERCENTAGE OWNERSHIP', 'ADDRESS LINE 1 - OWNER', 'CITY - OWNER', 'STATE - OWNER', 'ZIP CODE - OWNER'];

export function headerIndex(headers, required, label) {
  const index = new Map(headers.map((header, i) => [header.replace(/^﻿/, '').trim(), i]));
  const missing = required.filter((name) => !index.has(name));
  if (missing.length) throw new Error(`cms_ownership_missing_headers ${label}: ${missing.join(', ')}`);
  return (row, name) => {
    const i = index.get(name);
    return i === undefined ? '' : String(row[i] ?? '').trim();
  };
}

// Declared address normalization (Atlas's rule, stated so it can be
// checked): upper case; '.', ',' and '#' removed; whitespace collapsed;
// ZIP cut to its first five digits. Line 1, line 2, city, state and ZIP
// joined with '|'. Nothing else (no abbreviation expansion, no
// guessing). Returns null when line 1, city, state or ZIP is empty.
export function normalizeListedAddress({ line1, line2, city, state, zip }) {
  const clean = (value) => String(value ?? '').toUpperCase().replace(/[.,#]/g, ' ').replace(/\s+/g, ' ').trim();
  const zip5 = String(zip ?? '').replace(/\D/g, '').slice(0, 5);
  const parts = [clean(line1), clean(line2), clean(city), clean(state), zip5];
  if (!parts[0] || !parts[2] || !parts[3] || zip5.length !== 5) return null;
  return parts.join('|');
}

function source(meta, recordKey) {
  return {
    dataset: meta.dataset,
    dataset_version: meta.dataset_version,
    source_url: meta.source_url,
    file_sha256: meta.file_sha256 || null,
    record_key: recordKey,
  };
}

export function linksFromEnrollmentRow(get, row, meta) {
  const enrollment = get(row, 'ENROLLMENT ID');
  const ccn = get(row, 'CCN');
  const associate = get(row, 'ASSOCIATE ID');
  const affiliation = get(row, 'AFFILIATION ENTITY ID');
  const src = source(meta, `enrollment:${enrollment}`);
  const links = [];
  const holds = [];
  const enrollmentNode = nodeId('cms_enrollment', enrollment);
  if (!enrollmentNode) {
    holds.push({ reason: 'enrollment_row_without_enrollment_id', record: { ccn, associate } });
    return { links, holds };
  }
  const facility = nodeId('cms_provider', ccn);
  if (facility) {
    links.push(makeLink({
      from: facility,
      to: enrollmentNode,
      link_type: 'facility_enrollment',
      attributes: {
        enrollment_state: get(row, 'ENROLLMENT STATE'),
        facility_name: get(row, 'NURSING HOME PROVIDER NAME') || get(row, 'ORGANIZATION NAME'),
      },
      source: src,
    }));
  } else {
    holds.push({ reason: 'enrollment_without_ccn', record: { enrollment } });
  }
  const organization = nodeId('cms_associate', associate);
  if (organization) {
    links.push(makeLink({
      from: enrollmentNode,
      to: organization,
      link_type: 'enrollment_organization',
      attributes: {
        organization_name: get(row, 'ORGANIZATION NAME'),
        doing_business_as: get(row, 'DOING BUSINESS AS NAME'),
        incorporation_state: get(row, 'INCORPORATION STATE'),
        incorporation_date: get(row, 'INCORPORATION DATE'),
        organization_type_structure: get(row, 'ORGANIZATION TYPE STRUCTURE'),
        proprietary_nonprofit: get(row, 'PROPRIETARY NONPROFIT'),
      },
      source: src,
    }));
    const chain = nodeId('cms_affiliation', affiliation);
    if (chain) {
      links.push(makeLink({
        from: organization,
        to: chain,
        link_type: 'affiliated_with',
        attributes: { affiliation_entity_name: get(row, 'AFFILIATION ENTITY NAME') },
        source: src,
      }));
    }
  } else {
    holds.push({ reason: 'enrollment_without_associate_id', record: { enrollment } });
  }
  return { links, holds };
}

export function linksFromOwnerRow(get, row, meta) {
  const enrollment = get(row, 'ENROLLMENT ID');
  const organization = nodeId('cms_associate', get(row, 'ASSOCIATE ID'));
  const ownerId = get(row, 'ASSOCIATE ID - OWNER');
  const owner = nodeId('cms_associate', ownerId);
  const roleCode = get(row, 'ROLE CODE - OWNER');
  const ownerType = get(row, 'TYPE - OWNER');
  const recordKey = `owner:${enrollment}:${ownerId}:${roleCode}:${get(row, 'ASSOCIATION DATE - OWNER')}`;
  const src = source(meta, recordKey);
  if (!organization || !owner) {
    return { links: [], holds: [{ reason: 'owner_row_missing_associate_id', record: { enrollment, owner: ownerId, role_code: roleCode } }] };
  }
  if (organization === owner) {
    return { links: [], holds: [{ reason: 'owner_row_names_organization_as_its_own_party', record: { enrollment, owner: ownerId, role_code: roleCode } }] };
  }
  const flags = {};
  for (const name of OWNER_FLAG_HEADERS) {
    const value = get(row, `${name} - OWNER`);
    if (value) flags[name] = value;
  }
  const ownerName = ownerType === 'O'
    ? get(row, 'ORGANIZATION NAME - OWNER')
    : [get(row, 'FIRST NAME - OWNER'), get(row, 'MIDDLE NAME - OWNER'), get(row, 'LAST NAME - OWNER')].filter(Boolean).join(' ');
  const links = [makeLink({
    from: owner,
    to: organization,
    link_type: 'disclosed_party',
    attributes: {
      enrollment_id: enrollment,
      role_code: roleCode,
      role_text: get(row, 'ROLE TEXT - OWNER'),
      role_group: cmsRoleGroup(roleCode),
      role_grouping_note: 'role_group is Atlas grouping of the CMS role code, not a CMS category',
      association_date: get(row, 'ASSOCIATION DATE - OWNER'),
      percentage_ownership: get(row, 'PERCENTAGE OWNERSHIP'),
      owner_type: ownerType,
      owner_name: ownerName,
      owner_doing_business_as: get(row, 'DOING BUSINESS AS NAME - OWNER'),
      owner_state: get(row, 'STATE - OWNER'),
      organization_name: get(row, 'ORGANIZATION NAME'),
      owner_type_flags: flags,
    },
    source: src,
  })];
  if (ownerType === 'O') {
    const address = normalizeListedAddress({
      line1: get(row, 'ADDRESS LINE 1 - OWNER'),
      line2: get(row, 'ADDRESS LINE 2 - OWNER'),
      city: get(row, 'CITY - OWNER'),
      state: get(row, 'STATE - OWNER'),
      zip: get(row, 'ZIP CODE - OWNER'),
    });
    if (address) {
      links.push(makeLink({
        from: owner,
        to: nodeId('listed_address', address),
        link_type: 'listed_at_address',
        attributes: { normalization: 'atlas.listed_address.v1', owner_name: ownerName },
        source: src,
      }));
    }
  }
  return { links, holds: [] };
}

// rows: async or sync iterable of string arrays, header row first.
export async function linksFromCmsFile(kind, rows, meta) {
  const required = kind === 'enrollments' ? ENROLLMENT_REQUIRED : kind === 'owners' ? OWNER_REQUIRED : null;
  if (!required) throw new Error(`cms_ownership_unknown_kind: ${kind}`);
  const build = kind === 'enrollments' ? linksFromEnrollmentRow : linksFromOwnerRow;
  let get = null;
  const links = [];
  const holds = [];
  let rowCount = 0;
  for await (const row of rows) {
    if (!get) { get = headerIndex(row, required, kind); continue; }
    if (row.length === 1 && row[0] === '') continue;
    rowCount += 1;
    const result = build(get, row, meta);
    links.push(...result.links);
    holds.push(...result.holds);
  }
  if (!get) throw new Error(`cms_ownership_empty_file: ${kind}`);
  return { links, holds, row_count: rowCount };
}
