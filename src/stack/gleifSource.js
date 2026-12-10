// GLEIF Level 2 ("who owns whom") -> company stack links.
//
// GLEIF publishes, per LEI, the accounting-consolidation parent the
// entity itself reported (direct and ultimate), checked by its LEI
// issuer, or a reporting exception saying why no parent is given.
// Source: https://api.gleif.org/api/v1 (free, no key).
//
// A relationship record becomes one declared link between two LEIs.
// A reporting exception is NOT a link: it is kept as a stated fact
// (for example NO_KNOWN_PERSON) so a page can say "the company told
// GLEIF it has no known parent" instead of showing nothing.
//
// Limits stated, not hidden: GLEIF covers only entities that have an
// LEI and only accounting-consolidation parents (not every owner);
// CMS publishes no LEI, so CMS and GLEIF nodes never join by identity.

import { makeLink, nodeId } from './companyStack.js';

const GLEIF_TYPES = Object.freeze({
  IS_DIRECTLY_CONSOLIDATED_BY: 'consolidated_by_direct',
  IS_ULTIMATELY_CONSOLIDATED_BY: 'consolidated_by_ultimate',
});

function asArray(data) {
  if (data === null || data === undefined) return [];
  return Array.isArray(data) ? data : [data];
}

// document: a parsed GLEIF API response (relationship-records or
// reporting-exceptions, single or list). meta: { source_url, dataset_version }.
export function linksFromGleifDocument(document, meta) {
  const links = [];
  const facts = [];
  const holds = [];
  const publish = document?.meta?.goldenCopy?.publishDate || meta.dataset_version;
  for (const record of asArray(document?.data)) {
    const attributes = record?.attributes || {};
    if (record?.type === 'reporting-exceptions') {
      facts.push({
        fact_type: 'gleif_reporting_exception',
        lei: attributes.lei,
        category: attributes.category,
        reason: attributes.reason,
        reference: attributes.reference ?? null,
        source: { dataset: 'gleif_level2', dataset_version: publish, source_url: meta.source_url, record_key: record.id },
      });
      continue;
    }
    if (record?.type !== 'relationship-records') {
      holds.push({ reason: 'gleif_unknown_record_type', record_key: record?.id ?? null, record_type: record?.type ?? null });
      continue;
    }
    const relationship = attributes.relationship || {};
    const linkType = GLEIF_TYPES[relationship.type];
    if (!linkType) {
      holds.push({ reason: 'gleif_relationship_type_not_mapped', record_key: record.id, relationship_type: relationship.type ?? null });
      continue;
    }
    if (relationship.startNode?.type !== 'LEI' || relationship.endNode?.type !== 'LEI') {
      holds.push({ reason: 'gleif_relationship_node_not_lei', record_key: record.id });
      continue;
    }
    links.push(makeLink({
      from: nodeId('lei', relationship.startNode.id),
      to: nodeId('lei', relationship.endNode.id),
      link_type: linkType,
      attributes: {
        relationship_status: relationship.status ?? null,
        periods: relationship.periods ?? [],
        registration_status: attributes.registration?.status ?? null,
        corroboration_level: attributes.registration?.corroborationLevel ?? null,
        corroboration_documents: attributes.registration?.corroborationDocuments ?? null,
        last_update_date: attributes.registration?.lastUpdateDate ?? null,
        valid_from: attributes.validFrom ?? null,
        valid_to: attributes.validTo ?? null,
      },
      source: { dataset: 'gleif_level2', dataset_version: publish, source_url: meta.source_url, record_key: record.id },
    }));
  }
  return { links, facts, holds };
}
