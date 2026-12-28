-- Undo the sam_entities stream registration. Refuses if any record
-- was already written to the stream (those are legitimate results).
begin;

do $$
begin
  if exists (select 1 from public.signal_events where stream_id = 'sam_entities' limit 1) then
    raise exception 'sam_entities holds records; not removing the stream';
  end if;
end $$;

delete from public.streams where stream_id = 'sam_entities' and governance_contract_id = 'atlas-sam-entities-v1';

commit;
