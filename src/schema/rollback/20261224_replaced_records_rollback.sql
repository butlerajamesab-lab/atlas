-- Undo 20261224_replaced_records.sql: puts the two readers back as they were on
-- 2026-12-24, then removes the marks. No stored record is involved.
-- Deploy the code without the marks first, or the signal search will fail on
-- the missing function.

begin;

create or replace function public.refresh_atlas_observation_type_summary_v1()
returns integer
language plpgsql
as $function$ DECLARE inserted integer; BEGIN DELETE FROM public.atlas_observation_type_summary_mat WHERE true; INSERT INTO public.atlas_observation_type_summary_mat (stream_id, observation_classification, module_hint, jurisdiction_id, observation_count, identity_bound_observation_count, first_observed_at, latest_observed_at, latest_ingested_at, refreshed_at) SELECT stream_id, signal_type, module_hint, jurisdiction_id, count(*), count(event_identity_hash), min("timestamp"), max("timestamp"), max(ingested_at), now() FROM public.signal_events GROUP BY stream_id, signal_type, module_hint, jurisdiction_id; GET DIAGNOSTICS inserted = ROW_COUNT; RETURN inserted; END; $function$;

create or replace function public.get_lighthouse_signal_events(p_stream_id text, p_offset bigint default 0, p_limit integer default 1000)
returns table(stream_id text, "offset" bigint, "timestamp" timestamp with time zone, signal_type text, spacetime jsonb, provenance jsonb, payload jsonb, source_id text, jurisdiction_id text, module_hint text, ingested_at timestamp with time zone)
language sql
stable security definer
set search_path to 'pg_catalog', 'public', 'private', 'atlas'
as $function$
select event.stream_id,event."offset",event."timestamp",event.signal_type,event.spacetime,event.provenance,event.payload,event.source_id,event.jurisdiction_id,event.module_hint,identity.last_seen_at as ingested_at
from atlas.signal_event_identity identity join public.signal_events event on event.stream_id=identity.stream_id and event."offset"=identity.canonical_offset join private.lighthouse_stream_export_allowlist allowlist on allowlist.stream_id=event.stream_id and allowlist.export_enabled
where event.stream_id=p_stream_id and event."offset">=greatest(coalesce(p_offset,0),0) order by event."offset" limit least(greatest(coalesce(p_limit,1000),1),1000)
$function$;

drop function if exists public.atlas_replaced_signal_events_v1();
drop function if exists public.atlas_mark_replaced_signal_events_v1(text);
drop table if exists atlas.signal_event_replaced;

commit;
