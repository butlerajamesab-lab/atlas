#!/usr/bin/env node
// Write the company stack for one state's enrollment records as SQL files for
// the hosted Atlas database (atlas.company_stack_run + company_stack_link +
// company_stack_enrollment_disclosure).
// This script never connects to a database: it reads the two CMS
// ownership files, builds the same link set build-company-stack.mjs
// builds, keeps the links in scope, and writes:
//   <out>/part-NN.sql      inserts, each part one transaction, safe to re-run
//                          (a link already present is skipped)
//   <out>/verify.sql       read-only check of what landed against this run
//   <out>/rollback.sql     undo: removes exactly this run's rows (needs Alexander's word)
//   <out>/run.json         run record, scope, counts, file hashes
//   <out>/links.jsonl      every link written, one per line, for the export lane
//   <out>/disclosures.jsonl one record per enrollment in scope: what CMS's owner file
//                          lists in an ownership role (src/stack/enrollmentDisclosure.js),
//                          so a held "lists itself" row or an empty ownership list is
//                          stored with its reason instead of reading as a blank
//
// Scope (state S, or ALL for every facility in the file): every link on an upstream walk from each facility whose
// CMS enrollment state is S (facility -> enrollment -> organization -> chain,
// and every party CMS discloses for those organizations, in every role),
// plus the listed_at_address links from those same filing rows.
// Links are written exactly as the stack engine makes them, hashes included.
//
// node scripts/write-company-stack-sql.mjs --enrollments SNF_Enrollments.csv \
//   --owners SNF_All_Owners.csv --sources sources.json --state WA --out dir [--ccns ccns.txt]
// The same writer takes CMS's hospital enrollment and owner files; --ccns limits the walk
// to listed facilities (one CCN per line).

import { createReadStream, existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseCsvRows } from './loadCmsNationalBulk.mjs';
import { fileSha256 } from './build-company-stack.mjs';
import {
  STACK_ENGINE, buildStackIndex, canonicalLinkSet, linkSetHash, stackFrom, upstreamStep,
} from '../src/stack/companyStack.js';
import { linksFromCmsFile } from '../src/stack/cmsOwnershipSource.js';
import { enrollmentDisclosures, disclosureCounts } from '../src/stack/enrollmentDisclosure.js';
import { sha256, canonicalJson } from '../src/substrate/canonical.js';

const PART_BYTES = 1_500_000;

export function sqlText(value) {
  return `'${String(value).replace(/'/g, "''")}'`;
}

// --state ALL: the same walk from every facility in the file (national run).
export const NATIONAL = 'ALL';

// ccns (optional): a list of CMS certification numbers. When given, only those
// facilities start a walk (for example the psychiatric hospitals in a state, out of
// a hospital file that lists every hospital type). The state filter still applies.
export function scopeLinks(links, state, ccns = null) {
  const index = buildStackIndex(links);
  const only = ccns ? new Set(ccns.map((c) => `cms_provider:${String(c).trim()}`)) : null;
  const facilities = links
    .filter((l) => l.link_type === 'facility_enrollment' && (state === NATIONAL || l.attributes.enrollment_state === state))
    .filter((l) => !only || only.has(l.from))
    .map((l) => l.from);
  const start = [...new Set(facilities)].sort();
  const keep = new Set();
  const reached = new Set();
  for (const facility of start) {
    for (const { node, path } of stackFrom(index, facility, { linkFilter: upstreamStep() })) {
      reached.add(node);
      for (const step of path) keep.add(step.link_hash);
    }
  }
  // A walk records only the first path to each node; add every declared
  // link whose two ends were both reached by the walk from an in-scope
  // facility (for example a second disclosed role of the same party).
  for (const link of links) {
    if (link.basis === 'declared' && reached.has(link.from) && reached.has(link.to)) keep.add(link.link_hash);
  }
  // An address link is kept only from the same filing row as a kept
  // disclosed-party link (the party's address as listed for an in-scope
  // organization), not from the party's rows for other states' homes.
  const rows = new Set(links.filter((l) => keep.has(l.link_hash) && l.link_type === 'disclosed_party').map((l) => l.source.record_key));
  for (const link of links) {
    if (link.link_type === 'listed_at_address' && rows.has(link.source.record_key)) keep.add(link.link_hash);
  }
  return { facilities: start, links: links.filter((l) => keep.has(l.link_hash)) };
}

function linkRow(link, runHash) {
  return `(${[
    sqlText(link.link_hash), sqlText(runHash), sqlText(link.from), sqlText(link.to),
    sqlText(link.link_type), sqlText(link.basis),
    `${sqlText(canonicalJson(link.attributes))}::jsonb`, `${sqlText(canonicalJson(link.source))}::jsonb`,
    sqlText(link.engine_version),
  ].join(', ')})`;
}

export function disclosureRow(record, runHash) {
  return `(${[
    sqlText(record.record_hash), sqlText(runHash), sqlText(record.enrollment_id), sqlText(record.ccn),
    sqlText(record.organization_associate_id), sqlText(record.disclosure),
    record.owner_file_rows, record.ownership_role_rows,
    `${sqlText(canonicalJson(record.rows_listing_itself))}::jsonb`, `${sqlText(canonicalJson(record))}::jsonb`,
    sqlText(record.engine_version),
  ].join(', ')})`;
}

export function chunkRows(rows) {
  const parts = [];
  let current = [];
  let size = 0;
  for (const row of rows) {
    if (current.length && size + row.length > PART_BYTES) { parts.push(current); current = []; size = 0; }
    current.push(row); size += row.length + 3;
  }
  if (current.length) parts.push(current);
  return parts;
}

export function buildSql({ run, links, disclosures = [] }) {
  const runInsert = `insert into atlas.company_stack_run (run_hash, engine_id, engine_version, link_set_hash, link_count, inputs, holds_by_reason)
values (${[sqlText(run.run_hash), sqlText(run.engine_id), sqlText(run.engine_version), sqlText(run.link_set_hash), run.link_count,
    `${sqlText(canonicalJson(run.inputs))}::jsonb`, `${sqlText(canonicalJson(run.holds_by_reason))}::jsonb`].join(', ')})
on conflict (run_hash) do nothing;`;
  const head = (n, total) => `-- Atlas company stack write, run ${run.run_hash}
-- Part ${n} of ${total}. One transaction; re-running it is safe (rows already there are skipped).
begin;
set local lock_timeout = '5s';
do $$ begin
  if to_regclass('atlas.company_stack_link') is null then raise exception 'atlas.company_stack_link missing'; end if;
end $$;
`;
  const linkParts = chunkRows(links.map((link) => linkRow(link, run.run_hash)));
  const disclosureParts = chunkRows(disclosures.map((record) => disclosureRow(record, run.run_hash)));
  const total = linkParts.length + disclosureParts.length;
  const files = [
    ...linkParts.map((rows, i) => `${head(i + 1, total)}${runInsert}
insert into atlas.company_stack_link (link_hash, first_run_hash, from_node, to_node, link_type, basis, attributes, source, engine_version)
values
${rows.join(',\n')}
on conflict (link_hash) do nothing;
commit;
`),
    ...disclosureParts.map((rows, i) => `${head(linkParts.length + i + 1, total)}${runInsert}
do $$ begin
  if to_regclass('atlas.company_stack_enrollment_disclosure') is null then raise exception 'atlas.company_stack_enrollment_disclosure missing'; end if;
end $$;
insert into atlas.company_stack_enrollment_disclosure (record_hash, first_run_hash, enrollment_id, ccn, organization_associate_id, disclosure, owner_file_rows, ownership_role_rows, rows_listing_itself, record, engine_version)
values
${rows.join(',\n')}
on conflict (record_hash) do nothing;
commit;
`),
  ];
  // Checks every link of this run by hash, whichever run first inserted
  // it (a link an earlier run already stored is kept with that run's
  // first_run_hash, by on conflict do nothing).
  const hashes = links.map((l) => `(${sqlText(l.link_hash)})`).join(',\n');
  const disclosureHashes = disclosures.map((r) => `(${sqlText(r.record_hash)})`).join(',\n');
  const disclosureCheck = disclosures.length ? `,
  (select count(*) from expected_disclosure e join atlas.company_stack_enrollment_disclosure d using (record_hash)) as disclosures_present,
  (select count(*) from expected_disclosure e left join atlas.company_stack_enrollment_disclosure d using (record_hash) where d.record_hash is null) as disclosures_missing,
  (select json_object_agg(disclosure, n) from (select d.disclosure, count(*) n from expected_disclosure e join atlas.company_stack_enrollment_disclosure d using (record_hash) group by d.disclosure) t) as disclosures_by_kind` : '';
  const verify = `-- Read-only. Expect run_rows 1, links_present ${run.link_count}, links_missing 0${disclosures.length ? `, disclosures_present ${disclosures.length}, disclosures_missing 0` : ''}.
with expected(link_hash) as (values
${hashes}
)${disclosures.length ? `, expected_disclosure(record_hash) as (values
${disclosureHashes}
)` : ''}
select
  (select count(*) from atlas.company_stack_run where run_hash = ${sqlText(run.run_hash)}) as run_rows,
  (select count(*) from expected e join atlas.company_stack_link l using (link_hash)) as links_present,
  (select count(*) from expected e left join atlas.company_stack_link l using (link_hash) where l.link_hash is null) as links_missing,
  (select count(*) from atlas.company_stack_link where first_run_hash = ${sqlText(run.run_hash)}) as links_first_written_by_this_run,
  (select json_object_agg(link_type, n) from (select l.link_type, count(*) n from expected e join atlas.company_stack_link l using (link_hash) group by l.link_type) t) as links_by_type${disclosureCheck};
`;
  const rollback = `-- UNDO for run ${run.run_hash}. Run only on Alexander's word.
-- Removes this run's ${disclosures.length ? 'enrollment disclosure records, ' : ''}links and run row, nothing else. The tables block
-- deletes by design, so the guard triggers are switched off inside this
-- one transaction and back on before it commits.
begin;
alter table atlas.company_stack_link disable trigger company_stack_link_immutable;
alter table atlas.company_stack_run disable trigger company_stack_run_immutable;
${disclosures.length ? `alter table atlas.company_stack_enrollment_disclosure disable trigger company_stack_enrollment_disclosure_immutable;
delete from atlas.company_stack_enrollment_disclosure where first_run_hash = ${sqlText(run.run_hash)};
alter table atlas.company_stack_enrollment_disclosure enable trigger company_stack_enrollment_disclosure_immutable;
` : ''}delete from atlas.company_stack_link where first_run_hash = ${sqlText(run.run_hash)}
  and link_hash not in (select link_hash from atlas.company_stack_link_retirement);
delete from atlas.company_stack_run where run_hash = ${sqlText(run.run_hash)}
  and not exists (select 1 from atlas.company_stack_link where first_run_hash = ${sqlText(run.run_hash)})${disclosures.length ? `
  and not exists (select 1 from atlas.company_stack_enrollment_disclosure where first_run_hash = ${sqlText(run.run_hash)})` : ''};
alter table atlas.company_stack_link enable trigger company_stack_link_immutable;
alter table atlas.company_stack_run enable trigger company_stack_run_immutable;
commit;
`;
  return { parts: files, verify, rollback };
}

export async function buildRun(args) {
  const sources = JSON.parse(readFileSync(args.sources, 'utf8'));
  const meta = (kind, path) => ({ ...sources[kind], file_sha256: fileSha256(path) });
  const enrollMeta = meta('enrollments', args.enrollments);
  const ownerMeta = meta('owners', args.owners);
  const enroll = await linksFromCmsFile('enrollments', parseCsvRows(createReadStream(args.enrollments)), enrollMeta);
  const owners = await linksFromCmsFile('owners', parseCsvRows(createReadStream(args.owners)), ownerMeta);
  const all = canonicalLinkSet([...enroll.links, ...owners.links]);
  const ccns = args.ccns ? readFileSync(args.ccns, 'utf8').split(/\r?\n/).map((c) => c.trim()).filter(Boolean).sort() : null;
  const scoped = scopeLinks(all, args.state, ccns);
  const links = canonicalLinkSet(scoped.links);
  const holds = {};
  for (const h of [...enroll.holds, ...owners.holds]) holds[h.reason] = (holds[h.reason] || 0) + 1;
  // Enrollment records in scope: the enrollments of the in-scope facility_enrollment links.
  const scopedEnrollments = [...new Set(links.filter((l) => l.link_type === 'facility_enrollment').map((l) => l.to.slice('cms_enrollment:'.length)))].sort();
  const disclosed = await enrollmentDisclosures(
    parseCsvRows(createReadStream(args.enrollments)), parseCsvRows(createReadStream(args.owners)),
    { enrollmentMeta: enrollMeta, ownerMeta, enrollmentIds: scopedEnrollments },
  );
  const disclosures = disclosed.records;
  if (disclosures.length !== scopedEnrollments.length) throw new Error(`company_stack_sql_disclosure_count: ${disclosures.length} records for ${scopedEnrollments.length} enrollments`);
  const body = {
    engine_id: STACK_ENGINE.engine_id,
    engine_version: STACK_ENGINE.engine_version,
    link_set_hash: linkSetHash(links),
    link_count: links.length,
    inputs: {
      enrollments: enrollMeta,
      owners: ownerMeta,
      scope: ccns
        ? { kind: 'ccn_list_upstream_walk', state: args.state, ccns, ccns_listed: ccns.length, enrollment_records: scopedEnrollments.length, ccns_walked: scoped.facilities.length, writer: 'scripts/write-company-stack-sql.mjs' }
        : { kind: args.state === NATIONAL ? 'national_upstream_walk' : 'state_upstream_walk', state: args.state, enrollment_records: scopedEnrollments.length, ccns_walked: scoped.facilities.length, writer: 'scripts/write-company-stack-sql.mjs' },
      full_link_set: { links: all.length, link_set_hash: linkSetHash(all) },
      // The disclosure record set made from the same two files; kept in inputs so the
      // stored run row carries everything its run hash covers.
      enrollment_disclosures: {
        engine: 'atlas.enrollment_disclosure 1.0.0',
        records: disclosures.length,
        record_set_hash: sha256(disclosures.map((r) => r.record_hash).sort()),
        by_disclosure: disclosureCounts(disclosures),
        rows_listing_itself: disclosures.reduce((n, r) => n + r.rows_listing_itself.length, 0),
        organization_owner_rows_without_address_link: disclosed.organization_owner_rows_without_address_link,
      },
    },
    holds_by_reason: Object.fromEntries(Object.entries(holds).sort()),
  };
  const run = { ...body, run_hash: sha256(body) };
  return { run, links, facilities: scoped.facilities, disclosures };
}

export function parseArgs(argv) {
  const map = { '--enrollments': 'enrollments', '--owners': 'owners', '--sources': 'sources', '--state': 'state', '--out': 'out' };
  const optional = { '--ccns': 'ccns' };
  const args = {};
  for (let i = 0; i < argv.length; i += 2) {
    const key = map[argv[i]] || optional[argv[i]];
    if (!key || argv[i + 1] === undefined) throw new Error(`company_stack_sql_bad_argument: ${argv[i]}`);
    args[key] = argv[i + 1];
  }
  for (const k of Object.values(map)) if (!args[k]) throw new Error(`company_stack_sql_missing_argument: ${k}`);
  return args;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const args = parseArgs(process.argv.slice(2));
  const { run, links, facilities, disclosures } = await buildRun(args);
  const sql = buildSql({ run, links, disclosures });
  // Never write into a folder that already holds files: a smaller run
  // would leave an older run's higher-numbered parts beside the new ones.
  if (existsSync(args.out) && readdirSync(args.out).length) throw new Error(`company_stack_sql_out_not_empty: ${args.out}`);
  mkdirSync(args.out, { recursive: true });
  // Zero-pad part numbers so the files sort in apply order (at least 2 digits, as the WA run had).
  const width = Math.max(2, String(sql.parts.length).length);
  sql.parts.forEach((text, i) => writeFileSync(join(args.out, `part-${String(i + 1).padStart(width, '0')}.sql`), text));
  writeFileSync(join(args.out, 'verify.sql'), sql.verify);
  writeFileSync(join(args.out, 'rollback.sql'), sql.rollback);
  writeFileSync(join(args.out, 'links.jsonl'), links.map((l) => JSON.stringify(l)).join('\n') + '\n');
  writeFileSync(join(args.out, 'disclosures.jsonl'), disclosures.map((r) => JSON.stringify(r)).join('\n') + '\n');
  const byType = {};
  for (const l of links) byType[l.link_type] = (byType[l.link_type] || 0) + 1;
  writeFileSync(join(args.out, 'run.json'), `${JSON.stringify({ run, enrollment_records: disclosures.length, ccns_walked: facilities.length, links_by_type: byType, parts: sql.parts.length }, null, 2)}\n`);
  console.log(`run ${run.run_hash}: ${links.length} links, ${disclosures.length} enrollment records (${facilities.length} CCNs walked), ${disclosures.length} disclosure records, ${sql.parts.length} parts`);
}
