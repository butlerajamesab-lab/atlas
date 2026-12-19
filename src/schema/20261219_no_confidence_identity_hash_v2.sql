begin;
create or replace function atlas.signal_event_identity_hash_v2(p_stream_id text, p_timestamp timestamp with time zone, p_signal_type text, p_spacetime jsonb, p_provenance jsonb, p_payload jsonb, p_source_id text, p_jurisdiction_id text, p_module_hint text)
 returns text
 language sql
 immutable
 set search_path to 'pg_catalog', 'extensions'
as $function$
  select atlas.signal_event_identity_hash_v1(p_stream_id, p_timestamp, p_signal_type, p_spacetime,
    case
      when coalesce(p_provenance, '{}'::jsonb) ? 'confidence' then p_provenance
      when p_provenance->>'channel' = 'civic_genome_external_snapshot'
        then coalesce(p_provenance, '{}'::jsonb) || '{"confidence":1,"confidence_basis":"immutable_snapshot_integrity_only"}'::jsonb
      else coalesce(p_provenance, '{}'::jsonb) || '{"confidence":1}'::jsonb
    end,
    p_payload, p_source_id, p_jurisdiction_id, p_module_hint);
$function$;
revoke all on function atlas.signal_event_identity_hash_v2(text, timestamp with time zone, text, jsonb, jsonb, jsonb, text, text, text) from public;
grant execute on function atlas.signal_event_identity_hash_v2(text, timestamp with time zone, text, jsonb, jsonb, jsonb, text, text, text) to service_role;
comment on function atlas.signal_event_identity_hash_v2(text, timestamp with time zone, text, jsonb, jsonb, jsonb, text, text, text) is 'Same identity as v1. Records no longer carry a confidence value; for them the hash input adds the constant the old records were stored with, so a re-fetched record keeps its identity and is not stored twice. The constant is never stored or shown.';
commit;

begin;
CREATE OR REPLACE FUNCTION public.persist_signal_event_batch_v2(p_events jsonb)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog', 'public', 'atlas', 'extensions'
AS $function$
declare
  v_run_id uuid := gen_random_uuid();
  v_event jsonb;
  v_stream_id text;
  v_identity_hash text;
  v_source_record_key text;
  v_existing_offset bigint;
  v_next_offset bigint;
  v_inserted integer := 0;
  v_replayed integer := 0;
  v_seen integer := 0;
  v_failed integer := 0;
  v_cursor_before bigint;
  v_cursor_after bigint;
  v_stream_count integer;
  v_receipts jsonb := '[]'::jsonb;
  v_error text := null;
  v_status text;
begin
  if jsonb_typeof(p_events) <> 'array' then raise exception 'p_events must be a JSON array'; end if;
  select count(distinct value->>'stream_id') into v_stream_count from jsonb_array_elements(p_events);
  if v_stream_count > 1 then raise exception 'one ingest batch may contain only one stream_id'; end if;
  select nullif(value->>'stream_id', '') into v_stream_id from jsonb_array_elements(p_events) limit 1;
  select max("offset") into v_cursor_before from public.signal_events where stream_id = v_stream_id;
  insert into atlas.signal_event_ingest_run(run_id,stream_id,status,records_seen,cursor_before) values(v_run_id,v_stream_id,'running',jsonb_array_length(p_events),v_cursor_before);
  perform pg_advisory_xact_lock(hashtextextended(coalesce(v_stream_id, ''), 0));
  for v_event in select value from jsonb_array_elements(p_events) loop
    v_seen := v_seen + 1;
    v_existing_offset := null;
    begin
      if coalesce(v_event->>'stream_id','')='' or coalesce(v_event->>'timestamp','')='' or coalesce(v_event->>'signal_type','')='' or coalesce(v_event->>'source_id','')='' or coalesce(v_event->>'jurisdiction_id','')='' or coalesce(v_event->>'module_hint','')='' then raise exception 'event % is missing canonical identity fields',v_seen; end if;
      if jsonb_typeof(v_event->'spacetime')<>'object' or jsonb_typeof(v_event->'provenance')<>'object' or jsonb_typeof(v_event->'payload')<>'object' then raise exception 'event % has invalid spacetime, provenance, or payload',v_seen; end if;
      v_identity_hash:=atlas.signal_event_identity_hash_v2(v_event->>'stream_id',(v_event->>'timestamp')::timestamptz,v_event->>'signal_type',v_event->'spacetime',v_event->'provenance',v_event->'payload',v_event->>'source_id',v_event->>'jurisdiction_id',v_event->>'module_hint');
      v_source_record_key:=atlas.signal_event_source_record_key_v1(v_event->'payload',v_event->'provenance');
      select canonical_offset into v_existing_offset from atlas.signal_event_identity where stream_id=v_event->>'stream_id' and event_identity_hash=v_identity_hash;
      if v_existing_offset is not null then
        update atlas.signal_event_identity set replay_count=replay_count+1,last_seen_at=clock_timestamp(),updated_at=clock_timestamp() where stream_id=v_event->>'stream_id' and event_identity_hash=v_identity_hash;
        v_replayed:=v_replayed+1;
        if jsonb_array_length(v_receipts)<50 then v_receipts:=v_receipts||jsonb_build_array(jsonb_build_object('event_identity_hash',v_identity_hash,'canonical_offset',v_existing_offset,'inserted',false,'replay_suppressed',true)); end if;
      else
        select coalesce(max("offset")+1,0) into v_next_offset from public.signal_events where stream_id=v_event->>'stream_id';
        insert into public.signal_events(stream_id,"offset",timestamp,signal_type,spacetime,provenance,payload,source_id,jurisdiction_id,module_hint,ingested_at,event_identity_hash)
        values(v_event->>'stream_id',v_next_offset,(v_event->>'timestamp')::timestamptz,v_event->>'signal_type',v_event->'spacetime',v_event->'provenance',v_event->'payload',v_event->>'source_id',v_event->>'jurisdiction_id',v_event->>'module_hint',clock_timestamp(),v_identity_hash);
        insert into atlas.signal_event_identity(stream_id,event_identity_hash,canonical_offset,latest_historical_offset,historical_event_count,replay_count,source_record_key,first_seen_at,last_seen_at,source_timestamp,signal_type,source_id,jurisdiction_id,module_hint)
        values(v_event->>'stream_id',v_identity_hash,v_next_offset,v_next_offset,1,0,v_source_record_key,clock_timestamp(),clock_timestamp(),(v_event->>'timestamp')::timestamptz,v_event->>'signal_type',v_event->>'source_id',v_event->>'jurisdiction_id',v_event->>'module_hint');
        v_inserted:=v_inserted+1;
        if jsonb_array_length(v_receipts)<50 then v_receipts:=v_receipts||jsonb_build_array(jsonb_build_object('event_identity_hash',v_identity_hash,'canonical_offset',v_next_offset,'inserted',true,'replay_suppressed',false)); end if;
      end if;
    exception when others then
      get stacked diagnostics v_error=message_text;
      v_failed:=v_failed+1;
      if jsonb_array_length(v_receipts)<50 then v_receipts:=v_receipts||jsonb_build_array(jsonb_build_object('event_index',v_seen,'inserted',false,'replay_suppressed',false,'error',left(v_error,1000))); end if;
      exit;
    end;
  end loop;
  select max("offset") into v_cursor_after from public.signal_events where stream_id=v_stream_id;
  v_status:=case when v_failed=0 then 'completed' when v_inserted>0 or v_replayed>0 then 'partial' else 'failed' end;
  update atlas.signal_event_ingest_run set status=v_status,records_seen=v_seen,events_inserted=v_inserted,replays_suppressed=v_replayed,cursor_after=v_cursor_after,partial_completion=v_status='partial',error_message=case when v_failed>0 then left(v_error,2000) else null end,completed_at=clock_timestamp() where run_id=v_run_id;
  return jsonb_build_object('run_id',v_run_id,'stream_id',v_stream_id,'status',v_status,'records_seen',v_seen,'events_inserted',v_inserted,'replays_suppressed',v_replayed,'records_failed',v_failed,'cursor_before',v_cursor_before,'cursor_after',v_cursor_after,'partial_completion',v_status='partial','error_message',case when v_failed>0 then v_error else null end,'receipts',v_receipts);
end
$function$;
commit;

begin;
alter table public.signal_events drop constraint if exists signal_events_provenance_confidence;
commit;
