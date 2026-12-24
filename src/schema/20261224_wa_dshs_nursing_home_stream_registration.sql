-- Washington DSHS nursing homes, as two Atlas streams: the state's list of
-- homes (contacts) and the reports it posts for each one (evidence). The
-- adapter posts with source_id 'wa_dshs_rcs' and one module hint per stream,
-- the same way the adult family home and assisted living lists do.
-- Undo: rollback/20261224_wa_dshs_nursing_home_stream_registration_rollback.sql
begin;

insert into public.streams (
  stream_id, source_id, jurisdiction_id, module_hint,
  throughput_profile, safety_profile, governance_contract_id, status
) values
  ('wa_dshs_nh_directory', 'wa_dshs_rcs', 'us_state_WA', 'nursing_home_directory',
   'low', 'default', 'atlas-wa-dshs-nh-directory-v1', 'active'),
  ('wa_dshs_nh_reports', 'wa_dshs_rcs', 'us_state_WA', 'nursing_home_state_report',
   'low', 'default', 'atlas-wa-dshs-nh-reports-v1', 'active')
on conflict (stream_id) do nothing;

commit;
