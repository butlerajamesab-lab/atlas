#!/usr/bin/env node
// Write enrollment disclosure records for a company stack run that is already
// stored (for example the national nursing home run 343846ee), as SQL files.
// Never connects to a database. The run's links are not touched: this only adds
// one atlas.company_stack_enrollment_disclosure record per enrollment record of
// that run (src/stack/enrollmentDisclosure.js), with first_run_hash = the run.
//
// The two CMS files must be the run's own inputs: their sha256 is checked against
// the run's run.json before anything is written.
//
// node scripts/write-enrollment-disclosure-sql.mjs --run run.json --links links.jsonl[.gz] \
//   --enrollments SNF_Enrollments.csv --owners SNF_All_Owners.csv --out dir
//   <out>/part-NN.sql   inserts, each part one transaction, safe to re-run
//   <out>/verify.sql    read-only check
//   <out>/rollback.sql  undo: removes exactly these records (needs Alexander's word)
//   <out>/disclosures.jsonl, <out>/summary.json

import { createReadStream, existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { gunzipSync } from 'node:zlib';
import { parseCsvRows } from './loadCmsNationalBulk.mjs';
import { fileSha256 } from './build-company-stack.mjs';
import { sqlText, disclosureRow, chunkRows } from './write-company-stack-sql.mjs';
import { enrollmentDisclosures, disclosureCounts } from '../src/stack/enrollmentDisclosure.js';
import { sha256 } from '../src/substrate/canonical.js';
import { linkSetHash } from '../src/stack/companyStack.js';

// The link export must be the stored run's own link set: same link count and
// same link set hash. Another scoped export made from the same CMS files would
// pass the file checks and silently change which enrollments get records.
export function assertLinksAreStoredRun(linksText, stored) {
  const links = linksText.split('\n').filter(Boolean).map((line) => JSON.parse(line));
  const hash = linkSetHash(links);
  if (links.length !== stored.link_count || hash !== stored.link_set_hash) {
    throw new Error(`enrollment_disclosure_sql_links_are_not_the_run_link_set: ${links.length} links, set ${hash}; run has ${stored.link_count}, set ${stored.link_set_hash}`);
  }
}

export function scopedEnrollmentIds(linksText) {
  const ids = new Set();
  for (const line of linksText.split('\n')) {
    if (!line) continue;
    const link = JSON.parse(line);
    if (link.link_type === 'facility_enrollment') ids.add(link.to.slice('cms_enrollment:'.length));
  }
  return [...ids].sort();
}

export function disclosureOnlySql(runHash, disclosures) {
  const parts = chunkRows(disclosures.map((r) => disclosureRow(r, runHash)));
  const files = parts.map((rows, i) => `-- Atlas enrollment disclosure records for stored run ${runHash}
-- Part ${i + 1} of ${parts.length}. One transaction; re-running it is safe (records already there are skipped).
begin;
set local lock_timeout = '5s';
do $$ begin
  if to_regclass('atlas.company_stack_enrollment_disclosure') is null then raise exception 'atlas.company_stack_enrollment_disclosure missing'; end if;
  if not exists (select 1 from atlas.company_stack_run where run_hash = ${sqlText(runHash)}) then raise exception 'run ${runHash} is not stored'; end if;
end $$;
insert into atlas.company_stack_enrollment_disclosure (record_hash, first_run_hash, enrollment_id, ccn, organization_associate_id, disclosure, owner_file_rows, ownership_role_rows, rows_listing_itself, record, engine_version)
values
${rows.join(',\n')}
on conflict (record_hash) do nothing;
commit;
`);
  const verify = `-- Read-only. Expect disclosures_present ${disclosures.length}, disclosures_missing 0.
with expected_disclosure(record_hash) as (values
${disclosures.map((r) => `(${sqlText(r.record_hash)})`).join(',\n')}
)
select
  (select count(*) from expected_disclosure e join atlas.company_stack_enrollment_disclosure d using (record_hash)) as disclosures_present,
  (select count(*) from expected_disclosure e left join atlas.company_stack_enrollment_disclosure d using (record_hash) where d.record_hash is null) as disclosures_missing,
  (select json_object_agg(disclosure, n) from (select d.disclosure, count(*) n from expected_disclosure e join atlas.company_stack_enrollment_disclosure d using (record_hash) group by d.disclosure) t) as disclosures_by_kind;
`;
  const rollback = `-- UNDO the enrollment disclosure records written for run ${runHash}. Run only on Alexander's word.
-- Removes only disclosure records whose first_run_hash is this run; the run and its links stay.
begin;
alter table atlas.company_stack_enrollment_disclosure disable trigger company_stack_enrollment_disclosure_immutable;
delete from atlas.company_stack_enrollment_disclosure where first_run_hash = ${sqlText(runHash)}
  and record_hash in (
${disclosures.map((r) => `    ${sqlText(r.record_hash)}`).join(',\n')}
  );
alter table atlas.company_stack_enrollment_disclosure enable trigger company_stack_enrollment_disclosure_immutable;
commit;
`;
  return { parts: files, verify, rollback };
}

function parseArgs(argv) {
  const map = { '--run': 'run', '--links': 'links', '--enrollments': 'enrollments', '--owners': 'owners', '--out': 'out' };
  const args = {};
  for (let i = 0; i < argv.length; i += 2) {
    const key = map[argv[i]];
    if (!key || argv[i + 1] === undefined) throw new Error(`enrollment_disclosure_sql_bad_argument: ${argv[i]}`);
    args[key] = argv[i + 1];
  }
  for (const k of Object.values(map)) if (!args[k]) throw new Error(`enrollment_disclosure_sql_missing_argument: ${k}`);
  return args;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const args = parseArgs(process.argv.slice(2));
  const stored = JSON.parse(readFileSync(args.run, 'utf8')).run;
  const enrollmentMeta = { ...stored.inputs.enrollments, file_sha256: fileSha256(args.enrollments) };
  const ownerMeta = { ...stored.inputs.owners, file_sha256: fileSha256(args.owners) };
  if (enrollmentMeta.file_sha256 !== stored.inputs.enrollments.file_sha256) throw new Error('enrollment_disclosure_sql_enrollment_file_is_not_the_run_input');
  if (ownerMeta.file_sha256 !== stored.inputs.owners.file_sha256) throw new Error('enrollment_disclosure_sql_owner_file_is_not_the_run_input');
  const raw = readFileSync(args.links);
  const linksText = (args.links.endsWith('.gz') ? gunzipSync(raw) : raw).toString('utf8');
  assertLinksAreStoredRun(linksText, stored);
  const ids = scopedEnrollmentIds(linksText);
  const { records, organization_owner_rows_without_address_link: noAddress } = await enrollmentDisclosures(
    parseCsvRows(createReadStream(args.enrollments)), parseCsvRows(createReadStream(args.owners)),
    { enrollmentMeta, ownerMeta, enrollmentIds: ids },
  );
  if (records.length !== ids.length) throw new Error(`enrollment_disclosure_sql_count: ${records.length} records for ${ids.length} enrollments`);
  const sql = disclosureOnlySql(stored.run_hash, records);
  if (existsSync(args.out) && readdirSync(args.out).length) throw new Error(`enrollment_disclosure_sql_out_not_empty: ${args.out}`);
  mkdirSync(args.out, { recursive: true });
  const width = Math.max(2, String(sql.parts.length).length);
  sql.parts.forEach((text, i) => writeFileSync(join(args.out, `part-${String(i + 1).padStart(width, '0')}.sql`), text));
  writeFileSync(join(args.out, 'verify.sql'), sql.verify);
  writeFileSync(join(args.out, 'rollback.sql'), sql.rollback);
  writeFileSync(join(args.out, 'disclosures.jsonl'), records.map((r) => JSON.stringify(r)).join('\n') + '\n');
  const summary = {
    run_hash: stored.run_hash,
    engine: 'atlas.enrollment_disclosure 1.0.0',
    enrollment_records: records.length,
    record_set_hash: sha256(records.map((r) => r.record_hash).sort()),
    by_disclosure: disclosureCounts(records),
    rows_listing_itself: records.reduce((n, r) => n + r.rows_listing_itself.length, 0),
    organization_owner_rows_without_address_link: noAddress,
    inputs: { enrollments: enrollmentMeta, owners: ownerMeta },
    parts: sql.parts.length,
  };
  writeFileSync(join(args.out, 'summary.json'), `${JSON.stringify(summary, null, 2)}\n`);
  console.log(JSON.stringify(summary.by_disclosure), records.length, summary.record_set_hash, `${sql.parts.length} parts`);
}
