-- Undo the osha_violations stream registration. Refuses if any record
-- was already written to the stream (those are legitimate results).
begin;

do $$
begin
  if exists (select 1 from public.signal_events where stream_id = 'osha_violations' limit 1) then
    raise exception 'osha_violations holds records; not removing the stream';
  end if;
end $$;

delete from public.streams where stream_id = 'osha_violations' and governance_contract_id = 'atlas-osha-violations-v1';

commit;
