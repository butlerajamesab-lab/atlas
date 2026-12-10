-- Atlas company stack and linked pairs: storage only.
-- NOT APPLIED. Written for review (2026-12-10). Applying it to the
-- hosted Atlas database needs Alexander's explicit yes.
-- Undo: src/schema/rollback/20261210_company_stack_and_linked_pairs.sql
--
-- Rules carried into the schema:
--   * Rows are never updated or deleted. A wrong link is retired by a
--     row in company_stack_link_retirement that says why and by whom;
--     the link itself stays readable.
--   * No score, confidence or severity column anywhere.
--   * basis is 'declared' or 'shared_detail'; shared_detail never
--     means identity.
--   * Every link and pair carries its source and a sha256 hash.
--   * Writes only through service_role; nothing is exposed to anon or
--     authenticated users.

begin;
set local lock_timeout = '5s';

create schema if not exists atlas;

create table if not exists atlas.company_stack_run (
  run_hash text primary key check (run_hash ~ '^[a-f0-9]{64}$'),
  engine_id text not null check (engine_id = 'atlas.company_stack'),
  engine_version text not null,
  link_set_hash text not null check (link_set_hash ~ '^[a-f0-9]{64}$'),
  link_count integer not null check (link_count >= 0),
  inputs jsonb not null,
  holds_by_reason jsonb not null,
  persisted_at timestamptz not null default now()
);

create table if not exists atlas.company_stack_link (
  link_hash text primary key check (link_hash ~ '^[a-f0-9]{64}$'),
  first_run_hash text not null references atlas.company_stack_run(run_hash),
  from_node text not null check (from_node ~ '^(cms_provider|cms_enrollment|cms_associate|cms_affiliation|lei|listed_address):.+'),
  to_node text not null check (to_node ~ '^(cms_provider|cms_enrollment|cms_associate|cms_affiliation|lei|listed_address):.+'),
  link_type text not null check (link_type in (
    'facility_enrollment', 'enrollment_organization', 'affiliated_with', 'disclosed_party',
    'consolidated_by_direct', 'consolidated_by_ultimate', 'listed_at_address')),
  basis text not null check (basis in ('declared', 'shared_detail')),
  attributes jsonb not null,
  source jsonb not null check (source ? 'dataset' and source ? 'dataset_version' and source ? 'source_url' and source ? 'record_key'),
  engine_version text not null,
  persisted_at timestamptz not null default now(),
  check (from_node <> to_node),
  check ((link_type = 'listed_at_address') = (basis = 'shared_detail'))
);
create index if not exists company_stack_link_from_idx on atlas.company_stack_link (from_node);
create index if not exists company_stack_link_to_idx on atlas.company_stack_link (to_node);

create table if not exists atlas.company_stack_link_retirement (
  link_hash text primary key references atlas.company_stack_link(link_hash),
  reason text not null check (length(btrim(reason)) > 0),
  evidence jsonb not null,
  retired_by text not null,
  retired_at timestamptz not null default now()
);

create table if not exists atlas.linked_pair (
  pair_hash text primary key check (pair_hash ~ '^[a-f0-9]{64}$'),
  rule_id text not null,
  rule_version text not null,
  proof_rung smallint not null check (proof_rung = 3),
  entity text not null,
  as_of date not null,
  penalty jsonb not null,
  complaint_survey jsonb not null,
  days_between integer not null check (days_between >= 0),
  window_days integer not null check (window_days > 0),
  window_basis text not null,
  wording text not null check (wording = 'following'),
  not_established jsonb not null check (jsonb_typeof(not_established) = 'array' and jsonb_array_length(not_established) > 0),
  persisted_at timestamptz not null default now()
);
create index if not exists linked_pair_entity_idx on atlas.linked_pair (entity);

create table if not exists atlas.linked_pair_hold (
  hold_hash text primary key check (hold_hash ~ '^[a-f0-9]{64}$'),
  rule_id text not null,
  rule_version text not null,
  as_of date not null,
  reason text not null check (length(btrim(reason)) > 0),
  ref jsonb not null,
  detail jsonb not null default '{}'::jsonb,
  persisted_at timestamptz not null default now()
);

create or replace function atlas.prevent_company_stack_mutation()
returns trigger
language plpgsql
set search_path = pg_catalog, atlas
as $$
begin
  raise exception 'Atlas company stack and linked pair rows are immutable; retire a link with a retirement row instead';
end;
$$;

drop trigger if exists company_stack_run_immutable on atlas.company_stack_run;
create trigger company_stack_run_immutable before update or delete on atlas.company_stack_run
  for each row execute function atlas.prevent_company_stack_mutation();
drop trigger if exists company_stack_link_immutable on atlas.company_stack_link;
create trigger company_stack_link_immutable before update or delete on atlas.company_stack_link
  for each row execute function atlas.prevent_company_stack_mutation();
drop trigger if exists company_stack_link_retirement_immutable on atlas.company_stack_link_retirement;
create trigger company_stack_link_retirement_immutable before update or delete on atlas.company_stack_link_retirement
  for each row execute function atlas.prevent_company_stack_mutation();
drop trigger if exists linked_pair_immutable on atlas.linked_pair;
create trigger linked_pair_immutable before update or delete on atlas.linked_pair
  for each row execute function atlas.prevent_company_stack_mutation();
drop trigger if exists linked_pair_hold_immutable on atlas.linked_pair_hold;
create trigger linked_pair_hold_immutable before update or delete on atlas.linked_pair_hold
  for each row execute function atlas.prevent_company_stack_mutation();

alter table atlas.company_stack_run enable row level security;
alter table atlas.company_stack_run force row level security;
alter table atlas.company_stack_link enable row level security;
alter table atlas.company_stack_link force row level security;
alter table atlas.company_stack_link_retirement enable row level security;
alter table atlas.company_stack_link_retirement force row level security;
alter table atlas.linked_pair enable row level security;
alter table atlas.linked_pair force row level security;
alter table atlas.linked_pair_hold enable row level security;
alter table atlas.linked_pair_hold force row level security;

revoke all privileges on table atlas.company_stack_run from public, anon, authenticated;
revoke all privileges on table atlas.company_stack_link from public, anon, authenticated;
revoke all privileges on table atlas.company_stack_link_retirement from public, anon, authenticated;
revoke all privileges on table atlas.linked_pair from public, anon, authenticated;
revoke all privileges on table atlas.linked_pair_hold from public, anon, authenticated;

grant select, insert on table atlas.company_stack_run to service_role;
grant select, insert on table atlas.company_stack_link to service_role;
grant select, insert on table atlas.company_stack_link_retirement to service_role;
grant select, insert on table atlas.linked_pair to service_role;
grant select, insert on table atlas.linked_pair_hold to service_role;

drop policy if exists company_stack_run_service on atlas.company_stack_run;
create policy company_stack_run_service on atlas.company_stack_run for all to service_role using (true) with check (true);
drop policy if exists company_stack_link_service on atlas.company_stack_link;
create policy company_stack_link_service on atlas.company_stack_link for all to service_role using (true) with check (true);
drop policy if exists company_stack_link_retirement_service on atlas.company_stack_link_retirement;
create policy company_stack_link_retirement_service on atlas.company_stack_link_retirement for all to service_role using (true) with check (true);
drop policy if exists linked_pair_service on atlas.linked_pair;
create policy linked_pair_service on atlas.linked_pair for all to service_role using (true) with check (true);
drop policy if exists linked_pair_hold_service on atlas.linked_pair_hold;
create policy linked_pair_hold_service on atlas.linked_pair_hold for all to service_role using (true) with check (true);

commit;
