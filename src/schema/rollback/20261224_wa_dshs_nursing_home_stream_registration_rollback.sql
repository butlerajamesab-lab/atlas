-- Undo the two Washington nursing home stream registrations. Refuses if any
-- record was already written to either (those are legitimate results).
begin;

do $$
begin
  if exists (select 1 from public.signal_events where stream_id in ('wa_dshs_nh_directory', 'wa_dshs_nh_reports') limit 1) then
    raise exception 'a Washington nursing home stream holds records; not removing it';
  end if;
end $$;

delete from public.streams
where (stream_id, governance_contract_id) in (
  ('wa_dshs_nh_directory', 'atlas-wa-dshs-nh-directory-v1'),
  ('wa_dshs_nh_reports', 'atlas-wa-dshs-nh-reports-v1')
);

commit;
