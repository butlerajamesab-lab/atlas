-- Undo the irs_eo_bmf stream registration. Refuses if any record
-- was already written to the stream (those are legitimate results).
begin;

do $$
begin
  if exists (select 1 from public.signal_events where stream_id = 'irs_eo_bmf' limit 1) then
    raise exception 'irs_eo_bmf holds records; not removing the stream';
  end if;
end $$;

delete from public.streams where stream_id = 'irs_eo_bmf' and governance_contract_id = 'atlas-irs-eo-bmf-v1';

commit;
