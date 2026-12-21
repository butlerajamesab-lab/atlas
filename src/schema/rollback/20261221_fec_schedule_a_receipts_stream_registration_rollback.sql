-- Undo the fec_schedule_a_receipts stream registration. Refuses if any record
-- was already written to the stream (those are legitimate results).
begin;

do $$
begin
  if exists (select 1 from public.signal_events where stream_id = 'fec_schedule_a_receipts' limit 1) then
    raise exception 'fec_schedule_a_receipts holds records; not removing the stream';
  end if;
end $$;

delete from public.streams where stream_id = 'fec_schedule_a_receipts' and governance_contract_id = 'atlas-fec-schedule-a-receipts-v1';

commit;
