-- Undo the usaspending_stack_awards stream registration. Refuses if any record
-- was already written to the stream (those are legitimate results).
begin;

do $$
begin
  if exists (select 1 from public.signal_events where stream_id = 'usaspending_stack_awards' limit 1) then
    raise exception 'usaspending_stack_awards holds records; not removing the stream';
  end if;
end $$;

delete from public.streams where stream_id = 'usaspending_stack_awards' and governance_contract_id = 'atlas-usaspending-stack-awards-v1';

commit;
