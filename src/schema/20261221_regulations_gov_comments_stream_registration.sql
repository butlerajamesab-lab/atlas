-- Regulations.gov docket comments filed under an organization name, as their
-- own Atlas stream. The adapter (ingestRegulationsDocketComments) posts with
-- source_id 'regulations_gov_comments', which resolves to this stream by
-- stream_id. Profile follows the existing regulations_gov stream, which keeps
-- its stored rule documents. Undo: rollback/20261221_regulations_gov_comments_stream_registration_rollback.sql
begin;

insert into public.streams (
  stream_id, source_id, jurisdiction_id, module_hint,
  throughput_profile, safety_profile, governance_contract_id, status
) values (
  'regulations_gov_comments',
  'regulations_gov',
  'us_federal',
  'rulemaking',
  'medium',
  'default',
  'atlas-regulations-gov-comments-v1',
  'active'
)
on conflict (stream_id) do nothing;

commit;
