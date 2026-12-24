-- 20261224_replaced_records.sql
-- Marks the older copies of a record that Atlas has read again since, so a
-- count sees each official record once.
--
-- Why: Atlas recognizes a record by its contents. When a source changes a
-- record, or Atlas corrects how it stores one, the next read is stored as a
-- new row beside the old one. Washington's consumer complaints hold 38,805
-- rows for 18,318 complaints this way.
--
-- What this adds:
--   1. atlas.signal_event_replaced: one row per older copy, naming the row
--      that replaced it. No stored record is changed, moved or removed.
--   2. public.atlas_mark_replaced_signal_events_v1(stream): works the marks out
--      again for one stream. The current copy is the one the source gave most
--      recently (last_seen_at). If the source goes back to an earlier version,
--      or this change is undone, the mark moves back at the next read.
--   3. public.atlas_replaced_signal_events_v1(): every mark, for the signal search.
--   4. The two readers that count or hand out records skip marked rows: the
--      observation summary, and the copy function Lighthouse reads.
--
-- A row is only marked when it carries the source's own record number. Rows
-- without one are left alone, because nothing says which of them are the same
-- record. That covers 25 different federal rules read on May 10, 2026 and
-- stored under one blank key, and any row where Atlas had to make up an ID from
-- other fields, such as a complaint that arrives without its number.
--
-- Only streams where one number is one official record are listed. Streams that
-- keep each release on purpose, such as the monthly nursing home files, are
-- left out: there an older row is history, not a replaced copy.
--
-- After applying, mark what is already stored, once per listed stream, one
-- call at a time (none took over 10 seconds when read on Dec 24, 2026):
--   select public.atlas_mark_replaced_signal_events_v1('wa_ag_consumer_complaints');
-- Afterwards each pull marks its own stream when it finishes.
--
-- Undo: rollback/20261224_replaced_records_rollback.sql

begin;

create table if not exists atlas.signal_event_replaced (
  stream_id text not null,
  "offset" bigint not null,
  replaced_by_offset bigint not null,
  signal_type text not null,
  module_hint text not null,
  jurisdiction_id text not null,
  marked_at timestamptz not null default now(),
  primary key (stream_id, "offset"),
  check ("offset" <> replaced_by_offset)
);
comment on table atlas.signal_event_replaced is
  'Older stored copies of a record that was read again since. replaced_by_offset is the current copy. The rows in public.signal_events are untouched.';
alter table atlas.signal_event_replaced enable row level security;
revoke all on atlas.signal_event_replaced from public, anon, authenticated;
grant select on atlas.signal_event_replaced to service_role;

create or replace function public.atlas_mark_replaced_signal_events_v1(p_stream_id text)
returns jsonb
language plpgsql
security definer
set search_path to 'pg_catalog', 'public', 'atlas'
as $function$
declare
  -- What the source's own record number looks like in each listed stream.
  v_own_number constant text := case p_stream_id
    when 'atlas_integrity_observations' then '^whd_decl_findings_end_[0-9]+$'
    when 'cfpb_complaints' then '^cfpb_[0-9]+$'
    when 'court_listener' then '^[0-9]+$'
    when 'dol_whd_violations' then '^whd_[0-9]+$'
    when 'fara_foreign_agents' then '^fara_[0-9]+$'
    when 'open_secrets' then '^lda_[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$'
    when 'or_doj_consumer_complaints' then '^or_doj_FF[0-9]+-[0-9]+$'
    when 'osha_inspections' then '^osha_[0-9]+$'
    when 'regulations_gov' then '^regsgov_[A-Z][A-Z0-9_]*(-[A-Z0-9_]+)*-[0-9]+$'
    when 'wa_ag_consumer_complaints' then '^wa_ag_[0-9]+$'
  end;
  -- The record key is the ID plus the source link. These three streams store
  -- the same link on every row, or none, so the key is enough and is much
  -- faster to group by. Elsewhere a link can change while the record stays the
  -- same: three court opinions moved to another case page.
  v_by_key constant boolean := p_stream_id in ('atlas_integrity_observations', 'dol_whd_violations', 'wa_ag_consumer_complaints');
  v_removed integer;
  v_marked integer;
  v_total bigint;
begin
  if v_own_number is null then
    raise exception 'replaced_records_stream_not_listed: %', p_stream_id;
  end if;

  -- Two runs over one stream take turns.
  perform pg_advisory_xact_lock(hashtextextended('atlas.signal_event_replaced:' || p_stream_id, 0));

  -- The delete and the insert never touch the same row: one takes marks that
  -- no longer hold, the other takes the ones that do.
  --
  -- Rows stored without a record ID all share one key, so a shared key alone
  -- doesn't mean the same record. The ID is part of the key, so reading one
  -- row of each shared key is enough to check it.
  with shared_key as (
    -- Only the key, so this reads the index and not every row.
    select identity.source_record_key
    from atlas.signal_event_identity identity
    where v_by_key and identity.stream_id = p_stream_id
    group by identity.source_record_key
    having count(*) > 1
  ), own_key as (
    select shared_key.source_record_key
    from shared_key
    cross join lateral (
      select identity.canonical_offset
      from atlas.signal_event_identity identity
      where identity.stream_id = p_stream_id and identity.source_record_key = shared_key.source_record_key
      limit 1
    ) one_row
    join public.signal_events event on event.stream_id = p_stream_id and event."offset" = one_row.canonical_offset
    where event.payload->>'external_id' ~ v_own_number
  ), copies as (
    select own_key.source_record_key as record,
      identity.canonical_offset, identity.signal_type, identity.module_hint, identity.jurisdiction_id, identity.last_seen_at
    from own_key
    join atlas.signal_event_identity identity
      on identity.stream_id = p_stream_id and identity.source_record_key = own_key.source_record_key
    union all
    select event.payload->>'external_id',
      identity.canonical_offset, identity.signal_type, identity.module_hint, identity.jurisdiction_id, identity.last_seen_at
    from public.signal_events event
    join atlas.signal_event_identity identity
      on identity.stream_id = p_stream_id and identity.canonical_offset = event."offset"
    where not v_by_key and event.stream_id = p_stream_id and event.payload->>'external_id' ~ v_own_number
  ), ranked as (
    select copies.*,
      first_value(copies.canonical_offset) over (
        partition by copies.record
        order by copies.last_seen_at desc, copies.canonical_offset desc
      ) as current_offset
    from copies
  ), replaced_now as (
    select * from ranked where canonical_offset <> current_offset
  ), unmarked as (
    delete from atlas.signal_event_replaced marked
    where marked.stream_id = p_stream_id
      and not exists (select 1 from replaced_now where replaced_now.canonical_offset = marked."offset")
    returning 1
  ), marked_now as (
    insert into atlas.signal_event_replaced as marked
      (stream_id, "offset", replaced_by_offset, signal_type, module_hint, jurisdiction_id)
    select p_stream_id, canonical_offset, current_offset, signal_type, module_hint, jurisdiction_id
    from replaced_now
    on conflict (stream_id, "offset") do update
      set replaced_by_offset = excluded.replaced_by_offset, marked_at = now()
      where marked.replaced_by_offset <> excluded.replaced_by_offset
    returning 1
  )
  select (select count(*) from unmarked), (select count(*) from marked_now) into v_removed, v_marked;

  select count(*) into v_total from atlas.signal_event_replaced where stream_id = p_stream_id;
  return jsonb_build_object('stream_id', p_stream_id, 'replaced', v_total, 'marked_or_moved', v_marked, 'unmarked', v_removed);
end
$function$;
revoke all on function public.atlas_mark_replaced_signal_events_v1(text) from public, anon, authenticated;
grant execute on function public.atlas_mark_replaced_signal_events_v1(text) to service_role;

create or replace function public.atlas_replaced_signal_events_v1()
returns jsonb
language sql
stable
security definer
set search_path to 'pg_catalog', 'public', 'atlas'
as $function$
  select coalesce(jsonb_object_agg(stream_id, offsets), '{}'::jsonb)
  from (
    select stream_id, jsonb_agg("offset" order by "offset") as offsets
    from atlas.signal_event_replaced
    group by stream_id
  ) marks
$function$;
revoke all on function public.atlas_replaced_signal_events_v1() from public, anon, authenticated;
grant execute on function public.atlas_replaced_signal_events_v1() to service_role;

-- The summary behind every stream count. The whole-table count still reads
-- only the covering index; the marks, a small table, are subtracted from it.
-- First and latest dates still come from every stored row.
create or replace function public.refresh_atlas_observation_type_summary_v1()
returns integer
language plpgsql
as $function$
declare
  inserted integer;
begin
  -- "where true" is needed: Supabase refuses a DELETE without a WHERE clause.
  delete from public.atlas_observation_type_summary_mat where true;
  insert into public.atlas_observation_type_summary_mat (
    stream_id, observation_classification, module_hint, jurisdiction_id,
    observation_count, identity_bound_observation_count,
    first_observed_at, latest_observed_at, latest_ingested_at, refreshed_at
  )
  select
    stored.stream_id, stored.signal_type, stored.module_hint, stored.jurisdiction_id,
    stored.row_count - coalesce(replaced.row_count, 0),
    stored.identity_count - coalesce(replaced.row_count, 0),
    stored.first_observed_at, stored.latest_observed_at, stored.latest_ingested_at, now()
  from (
    select stream_id, signal_type, module_hint, jurisdiction_id,
      count(*) as row_count, count(event_identity_hash) as identity_count,
      min("timestamp") as first_observed_at, max("timestamp") as latest_observed_at, max(ingested_at) as latest_ingested_at
    from public.signal_events
    group by stream_id, signal_type, module_hint, jurisdiction_id
  ) stored
  left join (
    select stream_id, signal_type, module_hint, jurisdiction_id, count(*) as row_count
    from atlas.signal_event_replaced
    group by stream_id, signal_type, module_hint, jurisdiction_id
  ) replaced using (stream_id, signal_type, module_hint, jurisdiction_id)
  where stored.row_count > coalesce(replaced.row_count, 0);
  get diagnostics inserted = row_count;
  return inserted;
end
$function$;

-- The copy function Lighthouse reads: the live definition of 2026-12-24 plus
-- the last condition. Its permissions are kept as they are.
create or replace function public.get_lighthouse_signal_events(p_stream_id text, p_offset bigint default 0, p_limit integer default 1000)
returns table(stream_id text, "offset" bigint, "timestamp" timestamp with time zone, signal_type text, spacetime jsonb, provenance jsonb, payload jsonb, source_id text, jurisdiction_id text, module_hint text, ingested_at timestamp with time zone)
language sql
stable security definer
set search_path to 'pg_catalog', 'public', 'private', 'atlas'
as $function$
select event.stream_id,event."offset",event."timestamp",event.signal_type,event.spacetime,event.provenance,event.payload,event.source_id,event.jurisdiction_id,event.module_hint,identity.last_seen_at as ingested_at
from atlas.signal_event_identity identity join public.signal_events event on event.stream_id=identity.stream_id and event."offset"=identity.canonical_offset join private.lighthouse_stream_export_allowlist allowlist on allowlist.stream_id=event.stream_id and allowlist.export_enabled
where event.stream_id=p_stream_id and event."offset">=greatest(coalesce(p_offset,0),0)
and not exists (select 1 from atlas.signal_event_replaced marked where marked.stream_id=event.stream_id and marked."offset"=event."offset")
order by event."offset" limit least(greatest(coalesce(p_limit,1000),1),1000)
$function$;

commit;
