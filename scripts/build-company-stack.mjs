#!/usr/bin/env node
// Build the company stack and complaint -> penalty linked pairs from
// downloaded public files, and write an evidence report. Dry run
// only: this script reads local files and writes one JSON report. It
// never connects to a database.
//
// node scripts/build-company-stack.mjs \
//   --enrollments SNF_Enrollments.csv --owners SNF_All_Owners.csv \
//   [--penalties NH_Penalties.csv --citations NH_HealthCitations.csv --as-of YYYY-MM-DD] \
//   [--gleif dir-of-gleif-json] --sources sources.json --out report.json
//
// sources.json gives, per input kind, { dataset, dataset_version, source_url }.
// Each file's sha256 is computed here and written on every link.

import { createReadStream, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseCsvRows, mapBulkRow, BULK_KINDS } from './loadCmsNationalBulk.mjs';
import {
  STACK_ENGINE, buildStackIndex, canonicalLinkSet, linkSetHash, stackFrom, upstreamStep, schemeOf,
} from '../src/stack/companyStack.js';
import { linksFromCmsFile, controllingLinkFilter } from '../src/stack/cmsOwnershipSource.js';
import { linksFromGleifDocument } from '../src/stack/gleifSource.js';
import { buildComplaintPenaltyPairs, LINKED_PAIR_DEFINITION } from '../src/stack/linkedPairs.js';

export function fileSha256(path) {
  return createHash('sha256').update(readFileSync(path)).digest('hex');
}

function countBy(items, key) {
  const out = {};
  for (const item of items) {
    const k = key(item);
    out[k] = (out[k] || 0) + 1;
  }
  return Object.fromEntries(Object.entries(out).sort(([a], [b]) => a.localeCompare(b)));
}

// Every event reference carries the sha256 of the file it came from
// (stream_id "file:<kind>:<sha256>"), so a pair's references point at
// one exact source artifact and can be re-opened by offset.
export async function readCmsSignals(kind, path) {
  const fileHash = fileSha256(path);
  const events = [];
  let headers = null;
  let offset = 0;
  for await (const values of parseCsvRows(createReadStream(path))) {
    if (!headers) { headers = values.map((h) => h.replace(/^﻿/, '').trim()); continue; }
    if (values.length === 1 && values[0] === '') continue;
    const signal = BULK_KINDS[kind].normalize(mapBulkRow(kind, headers, values));
    events.push({ stream_id: `file:${kind}:${fileHash}`, offset: offset++, event_identity_hash: null, signal_type: signal.signal_type, payload: signal.payload });
  }
  return events;
}

// For every facility, the upstream parties reached through declared
// links whose CMS role is ownership or control. Returns
// Map<partyNode, Set<facilityNode>>.
export function controllersByFacility(index, facilities) {
  const step = upstreamStep(controllingLinkFilter);
  const byParty = new Map();
  for (const facility of facilities) {
    for (const { node } of stackFrom(index, facility, { linkFilter: step })) {
      const scheme = schemeOf(node);
      if (scheme !== 'cms_associate' && scheme !== 'cms_affiliation' && scheme !== 'lei') continue;
      if (!byParty.has(node)) byParty.set(node, new Set());
      byParty.get(node).add(facility);
    }
  }
  return byParty;
}

export async function buildReport(args) {
  const sources = JSON.parse(readFileSync(args.sources, 'utf8'));
  const meta = (kind, path) => ({ ...sources[kind], file_sha256: fileSha256(path) });
  const enrollMeta = meta('enrollments', args.enrollments);
  const ownerMeta = meta('owners', args.owners);
  const enroll = await linksFromCmsFile('enrollments', parseCsvRows(createReadStream(args.enrollments)), enrollMeta);
  const owners = await linksFromCmsFile('owners', parseCsvRows(createReadStream(args.owners)), ownerMeta);
  const gleif = { links: [], facts: [], holds: [] };
  if (args.gleif) {
    for (const name of readdirSync(args.gleif).filter((n) => n.endsWith('.json')).sort()) {
      const doc = JSON.parse(readFileSync(join(args.gleif, name), 'utf8'));
      const sourceUrl = doc?.links?.first || `${sources.gleif?.source_url || 'https://api.gleif.org/api/v1'}#${name}`;
      const out = linksFromGleifDocument(doc, { source_url: sourceUrl, dataset_version: sources.gleif?.dataset_version });
      gleif.links.push(...out.links); gleif.facts.push(...out.facts); gleif.holds.push(...out.holds);
    }
  }
  const links = canonicalLinkSet([...enroll.links, ...owners.links, ...gleif.links]);
  const index = buildStackIndex(links);
  const facilityState = new Map();
  const facilityName = new Map();
  for (const link of links) {
    if (link.link_type === 'facility_enrollment') {
      facilityState.set(link.from, link.attributes.enrollment_state);
      facilityName.set(link.from, link.attributes.facility_name);
    }
  }
  // Names are display only (first non-empty name CMS lists for that
  // ID, in link-hash order); they never decide identity. CMS leaves
  // many organization owner names blank: those stay null.
  const partyName = new Map();
  const partyType = new Map();
  const setName = (node, name) => { if (name && !partyName.has(node)) partyName.set(node, name); };
  for (const link of links) {
    if (link.link_type === 'disclosed_party') {
      setName(link.from, link.attributes.owner_name);
      if (link.attributes.owner_type && !partyType.has(link.from)) partyType.set(link.from, link.attributes.owner_type);
    }
    if (link.link_type === 'enrollment_organization') { setName(link.to, link.attributes.organization_name); partyType.set(link.to, 'O'); }
    if (link.link_type === 'affiliated_with') setName(link.to, link.attributes.affiliation_entity_name);
  }
  const kindOf = (node) => {
    const scheme = schemeOf(node);
    if (scheme === 'cms_affiliation') return 'cms_chain';
    if (scheme === 'lei') return 'organization';
    return partyType.get(node) === 'I' ? 'individual' : 'organization';
  };
  const facilities = [...facilityState.keys()].sort();
  const byParty = controllersByFacility(index, facilities);

  let penaltiesByFacility = new Map();
  let pairsResult = null;
  const pairInputs = {};
  if (args.penalties && args.citations) {
    pairInputs.penalties = { ...(sources.penalties || {}), file_sha256: fileSha256(args.penalties), stream_id: `file:penalties:${fileSha256(args.penalties)}` };
    pairInputs.citations = { ...(sources.citations || {}), file_sha256: fileSha256(args.citations), stream_id: `file:health:${fileSha256(args.citations)}` };
    const penaltyEvents = await readCmsSignals('penalties', args.penalties);
    const citationEvents = await readCmsSignals('health', args.citations);
    for (const e of penaltyEvents) {
      const f = e.payload.canonical_entity_id;
      if (!penaltiesByFacility.has(f)) penaltiesByFacility.set(f, { count: 0, fine_total: 0 });
      const row = penaltiesByFacility.get(f);
      row.count += 1;
      row.fine_total += Number(e.payload.fine_amount) || 0;
    }
    pairsResult = buildComplaintPenaltyPairs([...citationEvents, ...penaltyEvents], { asOf: args.asOf });
  }

  const partyRows = [...byParty.entries()].map(([party, set]) => {
    const list = [...set];
    const states = [...new Set(list.map((f) => facilityState.get(f)))].sort();
    const penalized = list.filter((f) => penaltiesByFacility.has(f));
    const penalizedStates = [...new Set(penalized.map((f) => facilityState.get(f)))].sort();
    return {
      party,
      party_kind: kindOf(party),
      name_as_listed: partyName.get(party) || null,
      facilities: list.length,
      states,
      penalized_facilities: penalized.length,
      penalized_states: penalizedStates,
      penalties: penalized.reduce((n, f) => n + penaltiesByFacility.get(f).count, 0),
      fine_total: penalized.reduce((n, f) => n + penaltiesByFacility.get(f).fine_total, 0),
    };
  });
  const rank = (a, b) => b.facilities - a.facilities || a.party.localeCompare(b.party);
  const rankPenalized = (a, b) => b.penalized_states.length - a.penalized_states.length || b.penalties - a.penalties || a.party.localeCompare(b.party);
  const byKind = (rows, sort) => {
    const out = { count: rows.length, count_by_kind: countBy(rows, (r) => r.party_kind) };
    for (const kind of ['cms_chain', 'organization']) out[`top_${kind}`] = rows.filter((r) => r.party_kind === kind).sort(sort).slice(0, 25);
    out.individuals_note = 'Individuals (officers, directors, managing employees, owners) are counted, not ranked, in this report.';
    return out;
  };
  const multiState = byKind(partyRows.filter((r) => r.states.length > 1), rank);
  const penalizedMulti = byKind(partyRows.filter((r) => r.penalized_states.length > 1), rankPenalized);

  const addressParties = new Map();
  for (const link of links) {
    if (link.link_type !== 'listed_at_address') continue;
    if (!addressParties.has(link.to)) addressParties.set(link.to, new Set());
    addressParties.get(link.to).add(link.from);
  }
  const sharedAddresses = [...addressParties.entries()].filter(([, s]) => s.size > 1)
    .map(([address, s]) => ({ address, party_count: s.size, parties: [...s].sort().slice(0, 10).map((p) => ({ party: p, name_as_listed: partyName.get(p) || null })) }))
    .sort((a, b) => b.party_count - a.party_count || a.address.localeCompare(b.address));

  return {
    engine: STACK_ENGINE,
    run_kind: 'dry_run_local_files_no_database',
    inputs: { enrollments: enrollMeta, owners: ownerMeta, ...pairInputs, gleif_dir: args.gleif || null },
    stack: {
      link_set_hash: linkSetHash(links),
      links: links.length,
      links_by_type: countBy(links, (l) => l.link_type),
      links_by_basis: countBy(links, (l) => l.basis),
      disclosed_party_by_role_group: countBy(links.filter((l) => l.link_type === 'disclosed_party'), (l) => l.attributes.role_group),
      holds_by_reason: countBy([...enroll.holds, ...owners.holds, ...gleif.holds], (h) => h.reason),
      gleif_facts: gleif.facts,
      rows_read: { enrollments: enroll.row_count, owners: owners.row_count },
      facilities: facilities.length,
      walk: 'upstream from each facility through declared links; disclosed parties only in CMS ownership or control roles (Atlas grouping of CMS role codes)',
    },
    parties_over_more_than_one_state: multiState,
    parties_with_penalized_facilities_in_more_than_one_state: penalizedMulti,
    shared_listed_addresses: {
      note: 'Shared detail, not identity: these organization owners list the same address after normalization atlas.listed_address.v1.',
      count: sharedAddresses.length,
      top: sharedAddresses.slice(0, 25),
    },
    linked_pairs: pairsResult ? {
      definition: LINKED_PAIR_DEFINITION,
      as_of: pairsResult.as_of,
      counts: pairsResult.counts,
      output_hash: pairsResult.output_hash,
      facilities_with_pair: new Set(pairsResult.pairs.map((p) => p.entity)).size,
      holds_by_reason: countBy(pairsResult.holds, (h) => h.reason),
      sample: pairsResult.pairs.filter((p) => facilityState.get(p.entity) === 'WA').slice(0, 5)
        .map((p) => ({ ...p, facility_name_as_listed: facilityName.get(p.entity) || null })),
    } : null,
  };
}

export function parseArgs(argv) {
  const map = { '--enrollments': 'enrollments', '--owners': 'owners', '--penalties': 'penalties', '--citations': 'citations', '--gleif': 'gleif', '--sources': 'sources', '--out': 'out', '--as-of': 'asOf' };
  const args = {};
  for (let i = 0; i < argv.length; i += 2) {
    const key = map[argv[i]];
    if (!key || argv[i + 1] === undefined) throw new Error(`company_stack_bad_argument: ${argv[i]}`);
    args[key] = argv[i + 1];
  }
  for (const required of ['enrollments', 'owners', 'sources', 'out']) {
    if (!args[required]) throw new Error(`company_stack_missing_argument: --${required}`);
  }
  if ((args.penalties || args.citations) && !(args.penalties && args.citations && args.asOf)) {
    throw new Error('company_stack_pairs_need: --penalties, --citations and --as-of together');
  }
  return args;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const args = parseArgs(process.argv.slice(2));
  const report = await buildReport(args);
  writeFileSync(args.out, `${JSON.stringify(report, null, 2)}\n`);
  console.log(JSON.stringify({ out: args.out, links: report.stack.links, link_set_hash: report.stack.link_set_hash, pairs: report.linked_pairs?.counts ?? null }));
}
