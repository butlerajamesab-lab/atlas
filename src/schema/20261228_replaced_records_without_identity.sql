-- 20261228_replaced_records_without_identity.sql
-- Counts each grant once, and stops counting HUD's mislabeled studio rents.
-- See 20261224_replaced_records.sql for how the marks work.
--
-- Why: until July 31, 2026 the same 50 grants were stored again at every read.
-- Only one row of each identical set has an identity record, and the marking
-- function only looked at rows that have one. So 4,042 older copies still count:
-- 4,868 grants shown for 826.
--
-- What changes:
--   1. public.atlas_mark_replaced_signal_events_v1 also looks at rows without an
--      identity record. Of the listed streams, only grants_gov holds any.
--   2. The same function takes the 39 HUD rows of Nov 1, 2026 as older copies of
--      the 2027 rows. They were labeled 2024, but HUD's own list for each year
--      shows all 39 studio rents are 2027's, and none is 2024's.
--   3. public.refresh_atlas_observation_type_summary_v1 takes a marked row off the
--      identity count only when that row was in it. Without this, the identity
--      count for grants would fall below zero.
--
-- The marks are worked out by the function, not put in by hand, because each
-- pull runs it again and it takes away any mark it can't work out itself.
--
-- Not marked: 15 HUD rows of May 10, 2026 for metro areas such as Los Angeles.
-- They have no source ID and nothing newer replaces them.
--
-- No stored record is changed. After applying, one call at a time:
--   select public.atlas_mark_replaced_signal_events_v1('grants_gov');   -- 4,070 marks in all, 4,042 of them new
--   select public.atlas_mark_replaced_signal_events_v1('hud_housing');  -- 39 marks, all new
-- (counts of 2026-12-28; a later read can add to them)
--
-- Undo: rollback/20261228_replaced_records_without_identity_rollback.sql

begin;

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
    when 'bls_employment' then '^bls_[A-Z]{5}[0-9]+_[0-9]{4}_[0-9]{2}$'
    when 'census_acs' then '^census_acs_[0-9]{4}_[0-9]{5}$'
    when 'cfpb_complaints' then '^cfpb_[0-9]+$'
    when 'court_listener' then '^[0-9]+$'
    when 'dol_whd_violations' then '^whd_[0-9]+$'
    when 'fara_foreign_agents' then '^fara_[0-9]+$'
    when 'fec_schedule_a_receipts' then '^fec_sa_[0-9]+$'
    when 'federal_audits' then '^[0-9]{4}-[0-9]{2}-[A-Z]+-[0-9]{10}$'
    when 'grants_gov' then '^[0-9]+$'
    when 'hud_housing' then '^hud_fmr_(fy[0-9]{4}|2024)_[0-9]{10}$'
    when 'open_secrets' then '^lda_[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$'
    when 'or_doj_consumer_complaints' then '^or_doj_FF[0-9]+-[0-9]+$'
    when 'osha_inspections' then '^osha_[0-9]+$'
    when 'regulations_gov' then '^(fr_[A-Z]?[0-9]+(-[0-9]+)+|regsgov_[A-Z][A-Z0-9_]*(-[A-Z0-9_]+)*-[0-9]+)$'
    when 'sam_entities' then '^sam_[A-Z0-9]{12}(_[A-Z0-9]+)?$'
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
    select own_key.source_record_key as own_id, null::text as other_id,
      identity.canonical_offset, identity.signal_type, identity.module_hint, identity.jurisdiction_id, identity.last_seen_at, true as has_identity
    from own_key
    join atlas.signal_event_identity identity
      on identity.stream_id = p_stream_id and identity.source_record_key = own_key.source_record_key
    union all
    select event.payload->>'external_id',
      case
        when p_stream_id = 'regulations_gov' then 'regsgov_' || nullif(event.payload->>'regulations_gov_document_id', '')
        -- The HUD rows stored on Nov 1, 2026 say 2024 but hold HUD's 2027
        -- studio rent, in all 39 counties. They are copies of the 2027 rows.
        when p_stream_id = 'hud_housing' and event.payload->>'external_id' like 'hud\_fmr\_2024\_%'
          then replace(event.payload->>'external_id', 'hud_fmr_2024_', 'hud_fmr_fy2027_')
      end,
      event."offset", event.signal_type, event.module_hint, event.jurisdiction_id,
      coalesce(identity.last_seen_at, event.ingested_at), identity.canonical_offset is not null
    from public.signal_events event
    -- Left join: until July 31, 2026 the same grant was stored again at every
    -- read, and only the first of those rows has an identity record.
    left join atlas.signal_event_identity identity
      on identity.stream_id = p_stream_id and identity.canonical_offset = event."offset"
    where not v_by_key and event.stream_id = p_stream_id and event.payload->>'external_id' ~ v_own_number
  ), one_record as (
    -- A federal rule read from the Federal Register names its Regulations.gov
    -- number, sometimes only at a later read. Every copy of that rule, and the
    -- older Regulations.gov row, is then one record under that number.
    select copies.*, coalesce(max(copies.other_id) over (partition by copies.own_id), copies.own_id) as record
    from copies
  ), ranked as (
    select one_record.*,
      first_value(one_record.canonical_offset) over (
        partition by one_record.record
        -- Between two rows seen at the same moment, the one with an identity
        -- record stays: the copy function Lighthouse reads hands out only those.
        order by one_record.last_seen_at desc, one_record.has_identity desc, one_record.canonical_offset desc
      ) as current_offset
    from one_record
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
    stored.identity_count - coalesce(replaced.identity_count, 0),
    stored.first_observed_at, stored.latest_observed_at, stored.latest_ingested_at, now()
  from (
    select stream_id, signal_type, module_hint, jurisdiction_id,
      count(*) as row_count, count(event_identity_hash) as identity_count,
      min("timestamp") as first_observed_at, max("timestamp") as latest_observed_at, max(ingested_at) as latest_ingested_at
    from public.signal_events
    group by stream_id, signal_type, module_hint, jurisdiction_id
  ) stored
  left join (
    select marked.stream_id, marked.signal_type, marked.module_hint, marked.jurisdiction_id,
      count(*) as row_count, count(identity.canonical_offset) as identity_count
    from atlas.signal_event_replaced marked
    left join atlas.signal_event_identity identity
      on identity.stream_id = marked.stream_id and identity.canonical_offset = marked."offset"
    group by marked.stream_id, marked.signal_type, marked.module_hint, marked.jurisdiction_id
  ) replaced using (stream_id, signal_type, module_hint, jurisdiction_id)
  where stored.row_count > coalesce(replaced.row_count, 0);
  get diagnostics inserted = row_count;
  return inserted;
end
$function$;

commit;
