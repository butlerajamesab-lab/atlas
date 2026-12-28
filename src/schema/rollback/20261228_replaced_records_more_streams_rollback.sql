-- Undo 20261228_replaced_records_more_streams.sql: puts the function back as it
-- was on 2026-12-24, takes away the marks of the seven streams it added, and
-- works federal rules out again the earlier way. No stored record is involved.
-- Deploy the code without these streams first.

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

delete from atlas.signal_event_replaced where stream_id in ('bls_employment', 'census_acs', 'fec_schedule_a_receipts', 'federal_audits', 'grants_gov', 'hud_housing', 'sam_entities');
select public.atlas_mark_replaced_signal_events_v1('regulations_gov');

commit;
