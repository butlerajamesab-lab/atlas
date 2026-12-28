-- 20261228_replaced_records_more_streams.sql
-- Lets the pulls corrected on Dec 28, 2026 mark their own older copies, so each
-- record they read again counts once. See 20261224_replaced_records.sql for how
-- the marks work.
--
-- What changes, in public.atlas_mark_replaced_signal_events_v1 only:
--   1. Seven more streams are listed: campaign receipts, federal audits, grants,
--      HUD rents, Labor Statistics, Census and SAM.gov. In each, one number is
--      one official record.
--   2. Federal rules now come from the Federal Register. A rule and its older
--      Regulations.gov row are one record, tied by the Regulations.gov document
--      number the Federal Register prints, never by title.
--
-- Everything else in the function is as it was. No stored record is changed.
-- The nursing home streams stay out: there each release is kept on purpose, and
-- their marks (20261228_replaced_records_nursing_homes.sql) are not touched.
--
-- Applying this marks nothing by itself. Each pull marks its own stream when it
-- finishes.
--
-- Undo: rollback/20261228_replaced_records_more_streams_rollback.sql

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
    when 'hud_housing' then '^hud_fmr_fy[0-9]{4}_[0-9]{10}$'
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
    select own_key.source_record_key as own_id, null::text as regulations_gov_id,
      identity.canonical_offset, identity.signal_type, identity.module_hint, identity.jurisdiction_id, identity.last_seen_at
    from own_key
    join atlas.signal_event_identity identity
      on identity.stream_id = p_stream_id and identity.source_record_key = own_key.source_record_key
    union all
    select event.payload->>'external_id',
      case when p_stream_id = 'regulations_gov' then 'regsgov_' || nullif(event.payload->>'regulations_gov_document_id', '') end,
      identity.canonical_offset, identity.signal_type, identity.module_hint, identity.jurisdiction_id, identity.last_seen_at
    from public.signal_events event
    join atlas.signal_event_identity identity
      on identity.stream_id = p_stream_id and identity.canonical_offset = event."offset"
    where not v_by_key and event.stream_id = p_stream_id and event.payload->>'external_id' ~ v_own_number
  ), one_record as (
    -- A federal rule read from the Federal Register names its Regulations.gov
    -- number, sometimes only at a later read. Every copy of that rule, and the
    -- older Regulations.gov row, is then one record under that number.
    select copies.*, coalesce(max(copies.regulations_gov_id) over (partition by copies.own_id), copies.own_id) as record
    from copies
  ), ranked as (
    select one_record.*,
      first_value(one_record.canonical_offset) over (
        partition by one_record.record
        order by one_record.last_seen_at desc, one_record.canonical_offset desc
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

commit;
