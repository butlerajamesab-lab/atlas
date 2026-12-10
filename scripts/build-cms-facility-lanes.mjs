#!/usr/bin/env node
// Run the foundation gate and the CMS facility lanes over the CMS
// release files, nationwide, and grade Washington against the answer
// key. Dry run: reads local files, writes one JSON report, never
// connects to a database.
//
// node --max-old-space-size=8192 scripts/build-cms-facility-lanes.mjs \
//   --health NH_HealthCitations.csv --fire NH_FireSafetyCitations.csv \
//   --penalties NH_Penalties.csv --release 2026-11-01 --as-of 2026-12-10 \
//   --key docs/keys/wa-elder-care-cms-nov2026.key.json --out report.json \
//   [--enrollments SNF_Enrollments.csv --owners SNF_All_Owners.csv --sources sources.json]
//
// With the enrollment and owner files, facility facts are also rolled
// up to every party the company stack declares as owning or
// controlling the facility (declared links only, never names).
//
// File rows are shaped by the same normalizers the Atlas CMS adapter
// uses and given the national stream id the file feeds. Their offset
// is the row number in the file (0 = first data row), not an Atlas
// offset; the file's sha256 is written in the report.

import { createReadStream, readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { parseCsvRows, mapBulkRow, BULK_KINDS } from './loadCmsNationalBulk.mjs';
import { fileSha256, controllersByFacility } from './build-company-stack.mjs';
import { buildCmsFacilityLanes } from '../src/lanes/cmsFacilityLanes.js';
import { rollUpParties } from '../src/lanes/stackRollup.js';
import { buildStackIndex, canonicalLinkSet, linkSetHash, schemeOf } from '../src/stack/companyStack.js';
import { linksFromCmsFile } from '../src/stack/cmsOwnershipSource.js';

const STREAM_FOR_KIND = {
  health: 'cms_nh_health_deficiencies_national',
  fire: 'cms_nh_fire_safety_deficiencies_national',
  penalties: 'cms_nh_penalties_national',
};

// Only the fields the gate and the lanes read; the raw row stays in
// the file, addressed by offset.
const KEEP = [
  'canonical_entity_id', 'cms_certification_number_ccn', 'provider_name', 'state', 'processing_date',
  'survey_date', 'deficiency_prefix', 'deficiency_tag_number', 'deficiency_tag', 'scope_severity_code',
  'complaint_deficiency', 'standard_deficiency', 'inspection_cycle', 'deficiency_category', 'deficiency_corrected',
  'fine_id', 'penalty_type', 'penalty_date', 'fine_amount', 'payment_denial_start_date',
];

export async function readFileRecords(kind, path) {
  const records = [];
  let headers = null;
  let offset = 0;
  for await (const values of parseCsvRows(createReadStream(path))) {
    if (!headers) { headers = values.map((h) => h.replace(/^﻿/, '').trim()); continue; }
    if (values.length === 1 && values[0] === '') continue;
    const signal = BULK_KINDS[kind].normalize(mapBulkRow(kind, headers, values));
    const payload = {};
    for (const field of KEEP) if (signal.payload[field] !== undefined) payload[field] = signal.payload[field];
    records.push({ stream_id: STREAM_FOR_KIND[kind], offset: offset++, signal_type: signal.signal_type, payload });
  }
  return records;
}

export function grade(result, key) {
  const checks = [];
  const state = result.states[key.state] ?? {};
  const healthFacilities = result.facilities.filter((f) => f.state === key.state && f.health.health_citations > 0).length;
  const actualState = { ...state, facilities_with_health_citations: healthFacilities };
  for (const [field, expected] of Object.entries(key.expected_state_totals)) {
    const actual = actualState[field];
    checks.push({ check: `${key.state}.${field}`, expected, actual: actual ?? null, pass: actual === expected });
  }
  const byCcn = new Map(result.facilities.map((f) => [f.ccn, f]));
  for (const [ccn, expect] of Object.entries(key.expected_facilities)) {
    const f = byCcn.get(ccn);
    for (const [field, expected] of Object.entries(expect)) {
      if (field === 'name') continue;
      const actual = f ? (f.health[field] ?? null) : null;
      checks.push({ check: `${ccn}.${field}`, expected, actual, pass: actual === expected });
    }
  }
  // must-not-appear: the two known traps
  const kg = byCcn.get('505442');
  checks.push({ check: 'must_not_appear.505442_70_citations', expected: 'not 70', actual: kg?.health.health_citations ?? null, pass: kg?.health.health_citations !== 70 });
  checks.push({ check: 'must_not_appear.wa_9949', expected: 'not 9949', actual: state.health_citations ?? null, pass: state.health_citations !== 9949 });
  // the open conflict, reported not graded
  const exact2 = result.facilities
    .filter((f) => f.state === key.state && f.health.tags_at_3_or_more_survey_dates === 0 && f.health.tags_at_exactly_2_survey_dates > 0)
    .sort((a, b) => b.health.tags_at_exactly_2_survey_dates - a.health.tags_at_exactly_2_survey_dates || a.ccn.localeCompare(b.ccn))
    .slice(0, 3)
    .map((f) => ({ ccn: f.ccn, name_as_listed: f.name_as_listed, tags_at_exactly_2_survey_dates: f.health.tags_at_exactly_2_survey_dates }));
  return {
    key_id: key.key_id,
    key_version: key.key_version,
    passed: checks.filter((c) => c.pass).length,
    failed: checks.filter((c) => !c.pass).length,
    checks,
    open_conflict: { note: key.open_conflict_not_graded, spec_criteria_top_three: exact2 },
  };
}

// Declared links -> controlling parties per facility -> rollup.
export async function stackRollup(args, facilities) {
  const sources = JSON.parse(readFileSync(args.sources, 'utf8'));
  const meta = (kind, path) => ({ ...sources[kind], file_sha256: fileSha256(path) });
  const enroll = await linksFromCmsFile('enrollments', parseCsvRows(createReadStream(args.enrollments)), meta('enrollments', args.enrollments));
  const owners = await linksFromCmsFile('owners', parseCsvRows(createReadStream(args.owners)), meta('owners', args.owners));
  const links = canonicalLinkSet([...enroll.links, ...owners.links]);
  const index = buildStackIndex(links);
  const names = new Map();
  const types = new Map();
  for (const link of links) {
    if (link.link_type === 'disclosed_party') {
      if (link.attributes.owner_name && !names.has(link.from)) names.set(link.from, link.attributes.owner_name);
      if (link.attributes.owner_type && !types.has(link.from)) types.set(link.from, link.attributes.owner_type);
    }
    if (link.link_type === 'enrollment_organization') { if (link.attributes.organization_name && !names.has(link.to)) names.set(link.to, link.attributes.organization_name); types.set(link.to, 'O'); }
    if (link.link_type === 'affiliated_with' && link.attributes.affiliation_entity_name && !names.has(link.to)) names.set(link.to, link.attributes.affiliation_entity_name);
  }
  const kindOf = (node) => (schemeOf(node) === 'cms_affiliation' ? 'cms_chain' : types.get(node) === 'I' ? 'individual' : 'organization');
  const facilityNodes = facilities.map((f) => `cms_provider:${f.ccn}`);
  const controllers = controllersByFacility(index, facilityNodes);
  const rollup = rollUpParties(facilities, controllers, (node) => ({ party_kind: kindOf(node), name_as_listed: names.get(node) ?? null }));
  const underAParty = new Set();
  for (const set of controllers.values()) for (const node of set) underAParty.add(node);
  const nonIndividual = rollup.parties.filter((p) => p.party_kind !== 'individual');
  const harmMultiState = nonIndividual
    .filter((p) => p.states_with_harm_or_worse.length > 1)
    .sort((a, b) => b.states_with_harm_or_worse.length - a.states_with_harm_or_worse.length || b.facilities_with_harm_or_worse - a.facilities_with_harm_or_worse || a.party.localeCompare(b.party));
  const strip = ({ facility_ccns, ...rest }) => ({ ...rest, facility_ccn_count: facility_ccns.length });
  return {
    engine: rollup.engine,
    link_set_hash: linkSetHash(links),
    links: links.length,
    walk: 'upstream from each facility through declared links; disclosed parties only in CMS ownership or control roles',
    summary: {
      facilities_with_records: facilities.length,
      facilities_under_a_declared_party: facilities.filter((f) => underAParty.has(`cms_provider:${f.ccn}`)).length,
      parties: rollup.parties.length,
      parties_by_kind: rollup.parties.reduce((o, p) => ({ ...o, [p.party_kind]: (o[p.party_kind] ?? 0) + 1 }), {}),
      organizations_and_chains_with_harm_or_worse_in_more_than_one_state: harmMultiState.length,
    },
    ordering_note: 'Lists below are ordered by counts (number of states, then facilities), then party ID. Ordering is not a score or a judgment. Individuals are counted, not listed.',
    organizations_and_chains_with_harm_or_worse_in_more_than_one_state_top_25: harmMultiState.slice(0, 25).map(strip),
    rollup_hash: rollup.rollup_hash,
    parties_full: rollup.parties,
  };
}

async function main(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 2) args[argv[i].replace(/^--/, '')] = argv[i + 1];
  for (const need of ['health', 'fire', 'penalties', 'release', 'as-of', 'key', 'out']) {
    if (!args[need]) throw new Error(`missing --${need}`);
  }
  const inputs = {};
  const records = [];
  for (const kind of ['health', 'fire', 'penalties']) {
    const rows = await readFileRecords(kind, args[kind]);
    inputs[kind] = { path_basename: args[kind].split('/').pop(), file_sha256: fileSha256(args[kind]), rows: rows.length, stream_id: STREAM_FOR_KIND[kind] };
    for (const row of rows) records.push(row);
  }
  const releases = { cms_health_deficiency: args.release, cms_fire_safety_deficiency: args.release, cms_penalty: args.release };
  const result = buildCmsFacilityLanes(records, { as_of: args['as-of'], releases });
  const key = JSON.parse(readFileSync(args.key, 'utf8'));
  for (const [name, sha] of Object.entries(key.frozen_inputs_sha256 ?? {})) {
    const match = Object.values(inputs).find((i) => i.path_basename === name);
    if (match && match.file_sha256 !== sha) throw new Error(`key input ${name} hash differs: ${match.file_sha256}`);
  }
  const graded = grade(result, key);
  let stack = null;
  if (args.enrollments && args.owners && args.sources) stack = await stackRollup(args, result.facilities);
  const multiLane = result.facilities.filter((f) => f.lanes_present.length > 1).length;
  const report = {
    run_kind: 'dry_run_local_files_no_database',
    inputs,
    offsets_note: 'offset = data row number in the named file (0 = first data row), not an Atlas offset',
    ...result,
    facilities_meeting_in_two_or_more_lanes: multiLane,
    grade: graded,
    stack,
  };
  writeFileSync(args.out, JSON.stringify(report, null, 2));
  const { facilities, ...head } = report;
  console.log(JSON.stringify({ gate: head.gate.lanes, nation: head.nation, multiLane, grade: { passed: graded.passed, failed: graded.failed }, stack: stack && stack.summary }, null, 2));
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  main(process.argv.slice(2)).catch((error) => { console.error(error); process.exit(1); });
}
