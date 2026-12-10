// Atlas company stack (engine atlas.company_stack 1.0.0).
//
// A company stack is the set of companies and people tied together by
// links that public filings themselves declare: who owns, controls or
// consolidates whom. Alexander's ruling (2026-12-09): "same entity"
// means the whole stack (parents, subsidiaries, shells and the people
// who control them, across states and countries).
//
// Two kinds of link, never mixed:
//   declared      - the filing itself states the relationship, between
//                   two typed IDs the filing carries. Joins the stack.
//   shared_detail - two filings carry the same exact detail (for
//                   example the same normalized address, modelled as
//                   both parties linked to one listed_address node,
//                   which is a place and not an entity). Recorded as
//                   that fact, with both filings attached. It is never
//                   treated as identity and never joins a stack unless
//                   a caller explicitly asks to see shared details.
//
// Rules: deterministic, no scores, no fuzzy matching, no name matching.
// Every link carries its source (dataset, version, URL, record key) and
// a content hash, so any link can be opened, checked and retired.

import { sha256 } from '../substrate/canonical.js';

export const STACK_ENGINE = Object.freeze({
  engine_id: 'atlas.company_stack',
  engine_version: '1.0.0',
});

// Typed identifier schemes a node may carry. A node is always
// "<scheme>:<value>" exactly as the issuing body publishes the value.
export const NODE_SCHEMES = Object.freeze({
  cms_provider: 'CMS Certification Number (CCN) of a Medicare/Medicaid facility',
  cms_enrollment: 'CMS PECOS enrollment ID',
  cms_associate: 'CMS PECOS associate ID (PAC ID) of an organization or individual',
  cms_affiliation: 'CMS affiliation entity ID (chain) published in the SNF enrollment file',
  lei: 'ISO 17442 Legal Entity Identifier (GLEIF)',
  listed_address: 'An address as a filing lists it, after the declared normalization. A place, never an entity',
});

export const LINK_TYPES = Object.freeze({
  facility_enrollment: { basis: 'declared', meaning: 'the facility (CCN) is enrolled under this enrollment' },
  enrollment_organization: { basis: 'declared', meaning: 'the enrollment belongs to this organization (associate ID)' },
  affiliated_with: { basis: 'declared', meaning: 'CMS lists the organization under this affiliation entity (chain)' },
  disclosed_party: { basis: 'declared', meaning: 'CMS lists this party in a declared role for the organization (role code and text kept verbatim)' },
  consolidated_by_direct: { basis: 'declared', meaning: 'GLEIF: start entity is directly consolidated by end entity' },
  consolidated_by_ultimate: { basis: 'declared', meaning: 'GLEIF: start entity is ultimately consolidated by end entity' },
  listed_at_address: { basis: 'shared_detail', meaning: 'the filing lists this party at this address; two parties at one address share a detail, which is not identity' },
});

const REQUIRED_SOURCE_FIELDS = ['dataset', 'dataset_version', 'source_url', 'record_key'];

export function nodeId(scheme, value) {
  if (!Object.hasOwn(NODE_SCHEMES, scheme)) {
    throw new Error(`company_stack_unknown_scheme: ${scheme}`);
  }
  const text = value === null || value === undefined ? '' : String(value).trim();
  if (!text) return null;
  return `${scheme}:${text}`;
}

export function schemeOf(node) {
  const index = node.indexOf(':');
  return index > 0 ? node.slice(0, index) : null;
}

// Build one link. Throws on anything that would make it unprovable:
// unknown type, missing node, missing source field, a link to itself.
export function makeLink({ from, to, link_type: linkType, attributes = {}, source }) {
  const type = LINK_TYPES[linkType];
  if (!type) throw new Error(`company_stack_unknown_link_type: ${linkType}`);
  if (!from || !to) throw new Error(`company_stack_link_missing_node: ${linkType}`);
  if (from === to) throw new Error(`company_stack_self_link: ${from}`);
  for (const node of [from, to]) {
    if (!Object.hasOwn(NODE_SCHEMES, schemeOf(node) || '')) {
      throw new Error(`company_stack_node_unknown_scheme: ${node}`);
    }
  }
  for (const field of REQUIRED_SOURCE_FIELDS) {
    if (!source || source[field] === undefined || source[field] === null || source[field] === '') {
      throw new Error(`company_stack_link_missing_source_${field}: ${linkType} ${from} -> ${to}`);
    }
  }
  const body = {
    from,
    to,
    link_type: linkType,
    basis: type.basis,
    attributes,
    source,
    engine_id: STACK_ENGINE.engine_id,
    engine_version: STACK_ENGINE.engine_version,
  };
  return Object.freeze({ ...body, link_hash: sha256(body) });
}

// De-duplicate by hash and sort, so identical input always gives an
// identical, ordered link set.
export function canonicalLinkSet(links) {
  const byHash = new Map();
  for (const link of links) byHash.set(link.link_hash, link);
  return [...byHash.values()].sort((a, b) => a.link_hash.localeCompare(b.link_hash));
}

export function linkSetHash(links) {
  return sha256(canonicalLinkSet(links).map((link) => link.link_hash));
}

export function buildStackIndex(links) {
  const adjacency = new Map();
  const add = (node, step) => {
    if (!adjacency.has(node)) adjacency.set(node, []);
    adjacency.get(node).push(step);
  };
  for (const link of canonicalLinkSet(links)) {
    add(link.from, { link, direction: 'out', other: link.to });
    add(link.to, { link, direction: 'in', other: link.from });
  }
  for (const steps of adjacency.values()) {
    steps.sort((a, b) => a.other.localeCompare(b.other) || a.link.link_hash.localeCompare(b.link.link_hash));
  }
  return { adjacency };
}

// Walk the stack from one node. Returns every reachable node with the
// first (shortest, then lexicographically smallest) path of links that
// reaches it. Shared-detail links are only walked when asked for.
export function stackFrom(index, start, {
  includeSharedDetail = false,
  linkFilter = () => true,
  maxDepth = 12,
} = {}) {
  const reached = new Map([[start, []]]);
  let frontier = [start];
  for (let depth = 0; depth < maxDepth && frontier.length; depth += 1) {
    const next = [];
    for (const node of frontier) {
      for (const step of index.adjacency.get(node) || []) {
        if (!includeSharedDetail && step.link.basis !== 'declared') continue;
        if (!linkFilter(step.link, step.direction)) continue;
        if (reached.has(step.other)) continue;
        reached.set(step.other, [...reached.get(node), {
          link_hash: step.link.link_hash,
          link_type: step.link.link_type,
          basis: step.link.basis,
          direction: step.direction,
          from: step.link.from,
          to: step.link.to,
        }]);
        next.push(step.other);
      }
    }
    frontier = next.sort();
  }
  return [...reached.entries()]
    .map(([node, path]) => ({ node, path }))
    .sort((a, b) => a.path.length - b.path.length || a.node.localeCompare(b.node));
}

// Upstream walk: from a facility toward whoever enrolls, owns,
// controls or consolidates it, never back down to sibling facilities.
// A step is upstream when it follows a structural link forward
// (facility -> enrollment -> organization -> chain / parent LEI) or a
// disclosed_party link backward (organization -> disclosed party).
// partyFilter decides which disclosed parties count (for example only
// CMS ownership and control roles).
export function upstreamStep(partyFilter = () => true) {
  return (link, direction) => {
    if (link.link_type === 'disclosed_party') return direction === 'in' && partyFilter(link);
    return direction === 'out';
  };
}
