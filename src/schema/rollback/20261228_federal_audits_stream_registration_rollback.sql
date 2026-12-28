-- Undo the federal_audits stream registration. Refuses if any record
-- was already written to the stream (those are legitimate results).
begin;

do $$
begin
  if exists (select 1 from public.signal_events where stream_id = 'federal_audits' limit 1) then
    raise exception 'federal_audits holds records; not removing the stream';
  end if;
end $$;

delete from public.streams where stream_id = 'federal_audits' and governance_contract_id = 'atlas-federal-audits-v1';

commit;
