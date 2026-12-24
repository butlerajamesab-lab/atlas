// What CMS's ownership file says about each enrollment record, one record per enrollment.
//
// The company stack only stores links between two different parties. When CMS lists
// an organization as its own party, the stack holds that row back
// (owner_row_names_organization_as_its_own_party). Before this module the stack kept
// those holds only as a total, so an enrollment whose one ownership row names itself
// showed no owner and no reason. A blank must never read as "no owner", so every
// enrollment record in scope gets an explicit disclosure record:
//
//   outside_party_in_ownership_role  CMS lists at least one party other than the
//                                    organization in an ownership role
//   only_itself_in_ownership_role    the only party CMS lists in an ownership role is
//                                    the organization itself (rows kept as filed)
//   no_one_in_ownership_role         CMS lists nobody in an ownership role for this
//                                    enrollment (it may list officers, directors or
//                                    managing parties; those stay as disclosed_party links)
//
// Ownership roles are the CMS role codes Atlas groups as ownership (CMS_ROLE_GROUPS);
// the grouping is Atlas's, not a CMS category. Every row that names the organization
// as its own party, in any role, is carried here as filed.
//
// Reading rules that go with the stack (from the independent recount, Dec 24 2026):
//   * disclosed_party ends at the organization (associate ID), which can hold several
//     enrollments. To list the parties CMS discloses for one enrollment, filter on
//     attributes.enrollment_id; a plain walk through the organization reaches parties
//     CMS listed for its other enrollments.
//   * percentage_ownership is copied as filed. A percentage on a row whose role is not
//     in the ownership group (for example a director with 100) is never shown as
//     ownership.
//   * An organization owner row without a complete listed address (line 1, city, state
//     and a 5-digit ZIP) gets no listed_at_address link; those rows, for the enrollments
//     in scope, are counted in the run (organization_owner_rows_without_address_link),
//     not in the holds.
//   * The owner file's title column is not carried.
//   * An outside_party_in_ownership_role record can still show no name: CMS sometimes
//     prints no name for any of the outside owners (30 nursing home enrollments in the
//     2026-11-12 files). Show it as "CMS lists an owner but prints no name".

import { CMS_ROLE_GROUPS, headerIndex, normalizeListedAddress } from './cmsOwnershipSource.js';
import { sha256 } from '../substrate/canonical.js';

export const DISCLOSURE_ENGINE = Object.freeze({ engine_id: 'atlas.enrollment_disclosure', engine_version: '1.0.0' });
export const DISCLOSURES = Object.freeze(['outside_party_in_ownership_role', 'only_itself_in_ownership_role', 'no_one_in_ownership_role']);

const OWNERSHIP = new Set(CMS_ROLE_GROUPS.ownership);
const ENROLLMENT_HEADERS = ['ENROLLMENT ID', 'CCN', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'ENROLLMENT STATE'];
const OWNER_HEADERS = ['ENROLLMENT ID', 'ASSOCIATE ID', 'ASSOCIATE ID - OWNER', 'TYPE - OWNER', 'ROLE CODE - OWNER', 'ROLE TEXT - OWNER', 'ASSOCIATION DATE - OWNER', 'PERCENTAGE OWNERSHIP', 'ADDRESS LINE 1 - OWNER', 'CITY - OWNER', 'STATE - OWNER', 'ZIP CODE - OWNER'];

function fileSource(meta) {
  return { dataset: meta.dataset, dataset_version: meta.dataset_version, source_url: meta.source_url, file_sha256: meta.file_sha256 || null };
}

async function readRows(rows, required, label, onRow) {
  let get = null;
  for await (const row of rows) {
    if (!get) { get = headerIndex(row, required, label); continue; }
    if (row.length === 1 && row[0] === '') continue;
    onRow(get, row);
  }
  if (!get) throw new Error(`enrollment_disclosure_empty_file: ${label}`);
}

// enrollmentRows / ownerRows: parsed CSV rows (header first), as parseCsvRows yields them.
// enrollmentIds (optional): only these enrollments get a record (the run's scope).
export async function enrollmentDisclosures(enrollmentRows, ownerRows, { enrollmentMeta, ownerMeta, enrollmentIds = null }) {
  const enrollments = new Map();
  await readRows(enrollmentRows, ENROLLMENT_HEADERS, 'enrollments', (get, row) => {
    const id = get(row, 'ENROLLMENT ID');
    if (!id) return;
    if (enrollments.has(id)) throw new Error(`enrollment_disclosure_duplicate_enrollment: ${id}`);
    enrollments.set(id, {
      ccn: get(row, 'CCN'),
      organization_associate_id: get(row, 'ASSOCIATE ID'),
      organization_name: get(row, 'ORGANIZATION NAME'),
      enrollment_state: get(row, 'ENROLLMENT STATE'),
    });
  });
  const wanted = enrollmentIds ? new Set(enrollmentIds) : null;
  const owners = new Map();
  let addressRowsWithoutLink = 0;
  await readRows(ownerRows, OWNER_HEADERS, 'owners', (get, row) => {
    const id = get(row, 'ENROLLMENT ID');
    if (!owners.has(id)) owners.set(id, []);
    const ownerType = get(row, 'TYPE - OWNER');
    const linkable = ownerType === 'O' && get(row, 'ASSOCIATE ID') && get(row, 'ASSOCIATE ID - OWNER') && get(row, 'ASSOCIATE ID') !== get(row, 'ASSOCIATE ID - OWNER');
    // Counted only for the enrollments in scope, so a state or CCN run does not carry
    // the rest of the national file's omissions.
    if (linkable && (!wanted || wanted.has(id)) && !normalizeListedAddress({
      line1: get(row, 'ADDRESS LINE 1 - OWNER'), line2: get(row, 'ADDRESS LINE 2 - OWNER'),
      city: get(row, 'CITY - OWNER'), state: get(row, 'STATE - OWNER'), zip: get(row, 'ZIP CODE - OWNER'),
    })) addressRowsWithoutLink += 1;
    owners.get(id).push({
      organization_associate_id: get(row, 'ASSOCIATE ID'),
      owner_associate_id: get(row, 'ASSOCIATE ID - OWNER'),
      owner_type: ownerType,
      role_code: get(row, 'ROLE CODE - OWNER'),
      role_text: get(row, 'ROLE TEXT - OWNER'),
      association_date: get(row, 'ASSOCIATION DATE - OWNER'),
      percentage_ownership: get(row, 'PERCENTAGE OWNERSHIP'),
      name_as_printed: ownerType === 'O'
        ? get(row, 'ORGANIZATION NAME - OWNER')
        : [get(row, 'FIRST NAME - OWNER'), get(row, 'MIDDLE NAME - OWNER'), get(row, 'LAST NAME - OWNER')].filter(Boolean).join(' '),
      doing_business_as: get(row, 'DOING BUSINESS AS NAME - OWNER'),
    });
  });
  const unknown = [...owners.keys()].filter((id) => !enrollments.has(id));
  const source = { enrollments: fileSource(enrollmentMeta), owners: fileSource(ownerMeta) };
  const records = [];
  for (const [id, e] of [...enrollments].sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0))) {
    if (wanted && !wanted.has(id)) continue;
    const rows = owners.get(id) || [];
    const ownership = rows.filter((r) => OWNERSHIP.has(r.role_code));
    const self = rows.filter((r) => r.owner_associate_id && r.owner_associate_id === e.organization_associate_id);
    const disclosure = ownership.some((r) => r.owner_associate_id !== e.organization_associate_id)
      ? 'outside_party_in_ownership_role'
      : ownership.length ? 'only_itself_in_ownership_role' : 'no_one_in_ownership_role';
    const body = {
      enrollment_id: id,
      ccn: e.ccn,
      organization_associate_id: e.organization_associate_id,
      organization_name: e.organization_name,
      enrollment_state: e.enrollment_state,
      disclosure,
      owner_file_rows: rows.length,
      ownership_role_rows: ownership.length,
      rows_listing_itself: self
        .map((r) => ({
          role_code: r.role_code,
          role_text: r.role_text,
          role_in_ownership_group: OWNERSHIP.has(r.role_code),
          association_date: r.association_date,
          percentage_ownership: r.percentage_ownership,
          owner_type: r.owner_type,
          name_as_printed: r.name_as_printed,
          doing_business_as: r.doing_business_as,
          record_key: `owner:${id}:${r.owner_associate_id}:${r.role_code}:${r.association_date}`,
          held_from_links_because: 'owner_row_names_organization_as_its_own_party',
        }))
        .sort((a, b) => (a.record_key < b.record_key ? -1 : a.record_key > b.record_key ? 1 : 0)),
      source,
      engine_id: DISCLOSURE_ENGINE.engine_id,
      engine_version: DISCLOSURE_ENGINE.engine_version,
    };
    records.push(Object.freeze({ ...body, record_hash: sha256(body) }));
  }
  return { records, owner_rows_for_unknown_enrollments: unknown.length, organization_owner_rows_without_address_link: addressRowsWithoutLink };
}

export function disclosureCounts(records) {
  const counts = Object.fromEntries(DISCLOSURES.map((d) => [d, 0]));
  for (const r of records) counts[r.disclosure] += 1;
  return counts;
}
