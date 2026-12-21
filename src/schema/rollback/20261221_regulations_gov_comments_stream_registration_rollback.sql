-- Undo the regulations_gov_comments stream registration. Refuses if any record
-- was already written to the stream (those are legitimate results).
begin;

do $$
begin
  if exists (select 1 from public.signal_events where stream_id = 'regulations_gov_comments' limit 1) then
    raise exception 'regulations_gov_comments holds records; not removing the stream';
  end if;
end $$;

delete from public.streams where stream_id = 'regulations_gov_comments' and governance_contract_id = 'atlas-regulations-gov-comments-v1';

commit;
