-- Atlas company stack: one disclosure record per enrollment record.
-- NOT APPLIED. Written for review (2026-12-24). Applying it to the hosted
-- Atlas database needs Alexander's explicit yes (it goes with the national
-- hospital ownership load).
-- Undo: src/schema/rollback/20261224_company_stack_enrollment_disclosure.sql
--
-- Why: the stack stores links between two different parties only. CMS rows
-- that list an organization as its own party are held back from the links,
-- and before this table the holds were kept only as a total. An enrollment
-- whose only ownership row names itself, or that has no ownership row at
-- all, then showed a blank, which reads as "no owner". Each enrollment in a
-- run now gets a record saying which of the three it is, with the rows that
-- list the organization itself kept as filed (src/stack/enrollmentDisclosure.js).
--
-- Rules carried into the schema, as for the other stack tables:
--   * Rows are never updated or deleted.
--   * No score, confidence or severity column.
--   * Every record carries its source files and a sha256 hash.
--   * Writes only through service_role; nothing is exposed to anon or
--     authenticated users.

begin;
set local lock_timeout = '5s';

create table if not exists atlas.company_stack_enrollment_disclosure (
  record_hash text primary key check (record_hash ~ '^[a-f0-9]{64}$'),
  first_run_hash text not null references atlas.company_stack_run(run_hash),
  enrollment_id text not null check (length(btrim(enrollment_id)) > 0),
  ccn text not null,
  organization_associate_id text not null,
  disclosure text not null check (disclosure in (
    'outside_party_in_ownership_role', 'only_itself_in_ownership_role', 'no_one_in_ownership_role')),
  owner_file_rows integer not null check (owner_file_rows >= 0),
  ownership_role_rows integer not null check (ownership_role_rows >= 0),
  rows_listing_itself jsonb not null check (jsonb_typeof(rows_listing_itself) = 'array'),
  record jsonb not null check (record ? 'source' and record ? 'engine_id'),
  engine_version text not null,
  persisted_at timestamptz not null default now(),
  check ((disclosure = 'no_one_in_ownership_role') = (ownership_role_rows = 0))
);
create index if not exists company_stack_enrollment_disclosure_enrollment_idx on atlas.company_stack_enrollment_disclosure (enrollment_id);
create index if not exists company_stack_enrollment_disclosure_ccn_idx on atlas.company_stack_enrollment_disclosure (ccn);

drop trigger if exists company_stack_enrollment_disclosure_immutable on atlas.company_stack_enrollment_disclosure;
create trigger company_stack_enrollment_disclosure_immutable before update or delete on atlas.company_stack_enrollment_disclosure
  for each row execute function atlas.prevent_company_stack_mutation();

alter table atlas.company_stack_enrollment_disclosure enable row level security;
alter table atlas.company_stack_enrollment_disclosure force row level security;
revoke all privileges on table atlas.company_stack_enrollment_disclosure from public, anon, authenticated;
grant select, insert on table atlas.company_stack_enrollment_disclosure to service_role;
drop policy if exists company_stack_enrollment_disclosure_service on atlas.company_stack_enrollment_disclosure;
create policy company_stack_enrollment_disclosure_service on atlas.company_stack_enrollment_disclosure for all to service_role using (true) with check (true);

commit;
